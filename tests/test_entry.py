import sys
from unittest import mock

import pytest


def test_entry_import_error_prints_message_and_exits(capsys):
    with mock.patch.dict(sys.modules, {"gnmi.cli": None}):
        import importlib

        import gnmi.entry as entry_mod

        importlib.reload(entry_mod)

        with pytest.raises(SystemExit) as exc_info:
            entry_mod.main()

        assert exc_info.value.code == 1
        assert "gnmi-py[cli]" in capsys.readouterr().out


def test_entrypoint_dispatches_to_click_command(monkeypatch):
    import runpy

    import gnmi.cli as cli_module
    import gnmi.entry as entry_module

    captured = {}
    monkeypatch.setattr(cli_module, "cli", lambda **kwargs: captured.update(kwargs))
    monkeypatch.setattr(cli_module, "load_rc", lambda: {"target": "router"})

    runpy.run_path(entry_module.__file__, run_name="__main__")

    assert captured == {"default_map": {"target": "router"}, "prog_name": "gnmip"}
