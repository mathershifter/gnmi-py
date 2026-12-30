"""Click-based CLI coverage."""

import json

import pytest
from click.testing import CliRunner

from gnmi._env import env
from gnmi.cli import _build_tls_config, cli, format_version, load_rc
from gnmi.protos import gnmi_pb2 as pb

# ---------------------------------------------------------------------------
# format_version (used by --version)
# ---------------------------------------------------------------------------


def test_format_version_includes_grpc_and_protobuf():
    s = format_version()
    assert s.startswith("gnmip ")
    assert "protobuf" in s
    assert "grpcio" in s


def test_version_option_prints_format_version():
    result = CliRunner().invoke(cli, ["--version"])
    assert result.exit_code == 0
    assert "gnmip " in result.output


# ---------------------------------------------------------------------------
# Help text — exercises argument / option wiring
# ---------------------------------------------------------------------------


def test_top_level_help_lists_subcommands():
    result = CliRunner().invoke(cli, ["--help"])
    assert result.exit_code == 0
    for cmd in ("capabilities", "get", "subscribe"):
        assert cmd in result.output
    assert "--tls-trust-server" in result.output
    assert "--tls-get-target-certificate" not in result.output
    assert "--tls-no-verify" not in result.output


def test_tls_trust_server_config_enables_fetch_and_trust():
    tls = _build_tls_config("", "", "", trust_server=True)

    assert tls is not None
    assert tls.get_server_cert is True
    assert tls.no_verify is True


def test_subscribe_help_documents_streaming_options():
    result = CliRunner().invoke(cli, ["-t", "host:6030", "subscribe", "--help"])
    assert result.exit_code == 0
    for opt in ("--mode", "--submode", "--interval", "--heartbeat", "--qos"):
        assert opt in result.output


def test_target_is_required():
    result = CliRunner().invoke(cli, ["-t", "host:6030", "capabilities"])
    # Click rejects when target is missing — capabilities is treated as
    # the target and then "no such command" complains.
    assert result.exit_code != 0


# ---------------------------------------------------------------------------
# End-to-end: each subcommand against the in-process stub server
# ---------------------------------------------------------------------------


def test_cli_capabilities_against_stub(stub_server):
    result = CliRunner().invoke(
        cli, ["--insecure", "-t", stub_server.target, "capabilities"]
    )
    assert result.exit_code == 0, result.output
    assert "gNMI Version:" in result.output
    assert "openconfig-system" in result.output


def test_cli_get_against_stub(stub_server):
    result = CliRunner().invoke(
        cli,
        [
            "--json",
            "--insecure",
            "-t",
            stub_server.target,
            "get",
            "/system/config/hostname",
        ],
    )
    assert result.exit_code == 0, result.output
    print(f"Result output: {result.output}")
    payload = json.loads(result.output.strip().splitlines()[0])
    assert payload["updates"][0]["path"] == "/system/config/hostname"


def test_cli_subscribe_against_stub(stub_server):
    result = CliRunner().invoke(
        cli,
        [
            "--json",
            "--insecure",
            "-t",
            stub_server.target,
            "subscribe",
            "--mode",
            "once",
            "/a",
        ],
    )
    assert result.exit_code == 0, result.output
    print(f"Result output: {result.output}")
    payload = json.loads(result.output.strip().splitlines()[0])
    assert payload["updates"][0]["path"] == "/a"


def test_cli_subscribe_reports_inband_error(stub_server):
    def error_response(request_iterator, context):
        next(request_iterator)
        yield pb.SubscribeResponse(error=pb.Error(code=7, message="device rejected"))

    stub_server.servicer.subscribe_handler = error_response
    with pytest.warns(DeprecationWarning):
        result = CliRunner().invoke(
            cli,
            ["--json", "--insecure", "-t", stub_server.target, "subscribe", "/a"],
        )

    assert result.exit_code == 1
    assert "gNMI subscription error (7): device rejected" in result.output


def test_cli_username_metadata_propagates(stub_server):
    result = CliRunner().invoke(
        cli,
        [
            "--json",
            "--insecure",
            "-u",
            "admin",
            "-p",
            "pw",
            "-t",
            stub_server.target,
            "capabilities",
        ],
    )
    assert result.exit_code == 0, result.output
    md = dict(stub_server.servicer.last_metadata)
    assert md["username"] == "admin"
    assert md["password"] == "pw"


# ---------------------------------------------------------------------------
# ~/.gnmirc — auto-loaded TOML defaults (precedence: rc < --config < CLI)
# ---------------------------------------------------------------------------


def test_load_rc_returns_empty_when_no_file(monkeypatch, tmp_path):
    monkeypatch.setattr(env, "GNMIP_RC_PATH", [tmp_path / "nonexistent"])
    assert load_rc() == {}


def test_load_rc_reads_dot_gnmirc_toml(monkeypatch, tmp_path):
    (tmp_path / ".gnmirc").write_text('insecure = true\n\n[subscribe]\nmode = "once"\n')
    monkeypatch.setattr(env, "GNMIP_RC_PATH", [tmp_path / ".gnmirc"])
    assert load_rc() == {
        "insecure": True,
        "subscribe": {"mode": "once"},
    }


def test_rc_defaults_drive_cli_when_no_explicit_flag(stub_server):
    """`default_map` from the rc loader makes `--insecure` implicit."""
    result = CliRunner().invoke(
        cli,
        ["-t", stub_server.target, "subscribe", "/a"],
        default_map={"format": "json", "insecure": True, "subscribe": {"mode": "once"}},
    )
    assert result.exit_code == 0, result.output
    payload = json.loads(result.output.strip().splitlines()[0])
    assert payload["updates"][0]["path"] == "/a"


# ---------------------------------------------------------------------------
# --config FILE — explicit overrides for rc defaults; YAML or TOML
# ---------------------------------------------------------------------------


def test_config_file_toml_overrides_rc_defaults(stub_server, tmp_path):
    """rc says `mode = stream`; --config FILE flips to `once`."""
    cfg = tmp_path / "gnmip.toml"
    cfg.write_text('insecure = true\n\n[subscribe]\nmode = "once"\n')
    result = CliRunner().invoke(
        cli,
        ["--config", str(cfg), "-t", stub_server.target, "subscribe", "/a"],
        default_map={"format": "json", "subscribe": {"mode": "stream"}},
    )
    assert result.exit_code == 0, result.output
    payload = json.loads(result.output.strip().splitlines()[0])
    assert payload["updates"][0]["path"] == "/a"


def test_config_file_yaml_supported(stub_server, tmp_path):
    cfg = tmp_path / "gnmip.yaml"
    cfg.write_text("insecure: true\nsubscribe:\n  mode: once\n")
    result = CliRunner().invoke(
        cli,
        ["--json", "--config", str(cfg), "-t", stub_server.target, "subscribe", "/a"],
    )
    assert result.exit_code == 0, result.output
    payload = json.loads(result.output.strip().splitlines()[0])
    assert payload["updates"][0]["path"] == "/a"


# ---------------------------------------------------------------------------
# CLI flag coverage (T7)
# ---------------------------------------------------------------------------


def test_cli_format_json_long_form(stub_server):
    result = CliRunner().invoke(
        cli,
        ["--format", "json", "--insecure", "-t", stub_server.target, "capabilities"],
    )
    assert result.exit_code == 0, result.output
    payload = json.loads(result.output.strip())
    assert "gnmi_version" in payload


def test_cli_get_encoding_flag(stub_server):
    result = CliRunner().invoke(
        cli,
        [
            "--json",
            "--insecure",
            "-t",
            stub_server.target,
            "get",
            "--encoding",
            "proto",
            "/a",
        ],
    )
    assert result.exit_code == 0, result.output


def test_cli_get_prefix_flag(stub_server):
    result = CliRunner().invoke(
        cli,
        [
            "--json",
            "--insecure",
            "-t",
            stub_server.target,
            "get",
            "--prefix",
            "/system",
            "/config/hostname",
        ],
    )
    assert result.exit_code == 0, result.output


def test_cli_get_get_type_flag(stub_server):
    result = CliRunner().invoke(
        cli,
        [
            "--json",
            "--insecure",
            "-t",
            stub_server.target,
            "get",
            "--get-type",
            "config",
            "/a",
        ],
    )
    assert result.exit_code == 0, result.output


def test_cli_get_no_prefix_target_flag(stub_server):
    result = CliRunner().invoke(
        cli,
        [
            "--json",
            "--insecure",
            "-t",
            stub_server.target,
            "get",
            "--no-prefix-target",
            "/a",
        ],
    )
    assert result.exit_code == 0, result.output
    payload = json.loads(result.output.strip().splitlines()[0])
    assert payload["target"] == ""


def test_cli_subscribe_submode_flag(stub_server):
    result = CliRunner().invoke(
        cli,
        [
            "--json",
            "--insecure",
            "-t",
            stub_server.target,
            "subscribe",
            "--mode",
            "once",
            "--submode",
            "on-change",
            "/a",
        ],
    )
    assert result.exit_code == 0, result.output


def test_cli_subscribe_interval_flag(stub_server):
    result = CliRunner().invoke(
        cli,
        [
            "--json",
            "--insecure",
            "-t",
            stub_server.target,
            "subscribe",
            "--mode",
            "once",
            "--interval",
            "500ms",
            "/a",
        ],
    )
    assert result.exit_code == 0, result.output


def test_cli_subscribe_heartbeat_flag(stub_server):
    result = CliRunner().invoke(
        cli,
        [
            "--json",
            "--insecure",
            "-t",
            stub_server.target,
            "subscribe",
            "--mode",
            "once",
            "--heartbeat",
            "30s",
            "/a",
        ],
    )
    assert result.exit_code == 0, result.output


def test_cli_subscribe_aggregate_flag(stub_server):
    result = CliRunner().invoke(
        cli,
        [
            "--json",
            "--insecure",
            "-t",
            stub_server.target,
            "subscribe",
            "--mode",
            "once",
            "--aggregate",
            "/a",
        ],
    )
    assert result.exit_code == 0, result.output


def test_cli_subscribe_suppress_flag(stub_server):
    result = CliRunner().invoke(
        cli,
        [
            "--json",
            "--insecure",
            "-t",
            stub_server.target,
            "subscribe",
            "--mode",
            "once",
            "--suppress",
            "/a",
        ],
    )
    assert result.exit_code == 0, result.output


def test_cli_subscribe_qos_flag(stub_server):
    result = CliRunner().invoke(
        cli,
        [
            "--json",
            "--insecure",
            "-t",
            stub_server.target,
            "subscribe",
            "--mode",
            "once",
            "--qos",
            "10",
            "/a",
        ],
    )
    assert result.exit_code == 0, result.output


def test_cli_subscribe_detail_flag(stub_server):
    result = CliRunner().invoke(
        cli,
        [
            "--insecure",
            "-t",
            stub_server.target,
            "subscribe",
            "--mode",
            "once",
            "--detail",
            "/a",
        ],
    )
    assert result.exit_code == 0, result.output


def test_cli_debug_grpc_flag(stub_server):
    import os

    result = CliRunner().invoke(
        cli,
        ["--debug-grpc", "--insecure", "-t", stub_server.target, "capabilities"],
    )
    assert result.exit_code == 0, result.output
    assert os.environ.get("GRPC_TRACE") == "all"


# ---------------------------------------------------------------------------
# --config FILE — explicit overrides for rc defaults; YAML or TOML
# ---------------------------------------------------------------------------


def test_cli_flag_overrides_config_file_and_rc(stub_server, tmp_path):
    """Explicit --insecure on the command line wins, regardless of
    `insecure = false` in the rc / config layers."""
    cfg = tmp_path / "gnmip.toml"
    cfg.write_text("insecure = false\n")
    result = CliRunner().invoke(
        cli,
        ["--insecure", "--config", str(cfg), "-t", stub_server.target, "capabilities"],
        default_map={"insecure": False},
    )
    assert result.exit_code == 0, result.output
    assert "gNMI Version:" in result.output
