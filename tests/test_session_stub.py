"""
Offline coverage for Session.* and api.* using the in-process gNMI stub
server (AUDIT.md Testing #1). The existing tests in test_session.py /
test_api.py only run when GNMI_TARGET points at a live device — these run
unconditionally in CI.
"""

from __future__ import annotations

import grpc
import pytest

from gnmi import api
from gnmi.models import Update
from gnmi.models.encoding import Encoding
from gnmi.models.model_data import ModelData
from gnmi.protos import gnmi_ext_pb2 as ext_pb
from gnmi.protos import gnmi_pb2 as pb
from gnmi.session import Session
from tests.conftest import STUB_GNMI_VERSION, STUB_HOSTNAME

# ---------------------------------------------------------------------------
# Session
# ---------------------------------------------------------------------------


@pytest.fixture
def session(stub_target):
    return Session(
        stub_target, insecure=True, metadata={"username": "u", "password": "p"}
    )


def test_session_capabilities(session, stub_server):
    resp = session.capabilities()
    assert resp.gnmi_version == STUB_GNMI_VERSION
    assert len(resp.supported_encodings) == 2
    assert resp.supported_models[0].name == "openconfig-system"
    md = dict(stub_server.servicer.last_metadata)
    assert md.get("username") == "u"


def test_session_get_echoes_paths(session, stub_server):
    resp = session.get(["/system/config/hostname"])
    assert len(resp.notifications) == 1
    notif = resp.notifications[0]
    assert notif.timestamp == 1
    assert len(notif.updates) == 1
    upd = notif.updates[0]
    assert str(upd.path) == "/system/config/hostname"
    assert upd.value.value == STUB_HOSTNAME
    # Round-trip on the wire: server actually received the request.
    assert stub_server.servicer.last_get_request is not None
    assert len(stub_server.servicer.last_get_request.path) == 1


def test_session_get_forwards_prefix_paths_and_data_type(session, stub_server):
    session.get(
        ["/config/hostname", "/state/hostname"],
        prefix="/system",
        data_type="state",
    )

    req = stub_server.servicer.last_get_request
    assert [elem.name for elem in req.prefix.elem] == ["system"]
    assert [[elem.name for elem in path.elem] for path in req.path] == [
        ["config", "hostname"],
        ["state", "hostname"],
    ]
    assert req.type == pb.GetRequest.STATE


def test_session_get_forwards_encoding_models_and_extensions(session, stub_server):
    model = ModelData(
        name="openconfig-system", organization="OpenConfig", version="1.0.0"
    )
    extension = ext_pb.Extension(
        registered_ext=ext_pb.RegisteredExtension(
            id=ext_pb.EID_EXPERIMENTAL,
            msg=b"session-extension",
        )
    )

    session.get(
        ["/system/state/hostname"],
        encoding=Encoding.JSON_IETF,
        models=[model],
        extensions=[extension],
    )

    request = stub_server.servicer.last_get_request
    assert request.encoding == pb.JSON_IETF
    assert list(request.use_models) == [model.encode()]
    assert list(request.extension) == [extension]


def test_session_get_propagates_rpc_error(session, stub_server):
    def boom(request, context):
        context.set_code(grpc.StatusCode.PERMISSION_DENIED)
        context.set_details("not allowed")
        return pb.GetResponse()

    stub_server.servicer.get_handler = boom
    with pytest.raises(grpc.RpcError) as ei:
        session.get(["/x"])
    assert ei.value.code() == grpc.StatusCode.PERMISSION_DENIED


def test_session_set_round_trips_all_ops(session, stub_server):
    resp = session.set(
        deletes=["/a/b"],
        replacements=[("/c/d", "v")],
        updates=[("/e/f", "v")],
    )
    ops = [r.op.name for r in resp.responses]
    assert ops == ["DELETE", "REPLACE", "UPDATE"]
    req = stub_server.servicer.last_set_request
    assert len(req.delete) == 1
    assert len(req.replace) == 1
    assert len(req.update) == 1


def test_session_set_accepts_none_for_optional_ops(session, stub_server):
    session.set(deletes=None, replacements=None, updates=None, union_replacements=None)

    req = stub_server.servicer.last_set_request
    assert not req.delete
    assert not req.replace
    assert not req.update
    assert not req.union_replace


def test_session_set_decodes_nonzero_response_message(session, stub_server):
    stub_server.servicer.set_handler = lambda request, context: pb.SetResponse(
        message=pb.Error(code=7, message="one or more updates failed")
    )

    with pytest.warns(DeprecationWarning):
        resp = session.set(updates=[("/system/config/hostname", "router1")])

    assert resp.message is not None
    assert resp.message.code == 7
    assert resp.message.message == "one or more updates failed"


def test_session_subscribe_streams_then_sync(session):
    paths = ["/system/config/hostname", "/system/state/hostname"]
    seen_paths: list[str] = []
    saw_sync = False

    for resp in session.subscribe(paths, mode="once"):
        if resp.sync_response:
            saw_sync = True
            break
        for upd in resp.update.updates:
            if isinstance(upd, Update):
                seen_paths.append(str(upd.path))

    assert saw_sync
    assert set(seen_paths) == set(paths)


# ---------------------------------------------------------------------------
# High-level api.* wrappers
# ---------------------------------------------------------------------------


def test_api_capabilities(stub_target):
    resp = api.capabilities(stub_target, insecure=True)
    assert resp.gnmi_version == STUB_GNMI_VERSION


def test_api_get(stub_target):
    notifs = list(api.get(stub_target, ["/system/config/hostname"], insecure=True))
    assert len(notifs) == 1
    assert notifs[0].updates[0].value.value == STUB_HOSTNAME


def test_api_subscribe(stub_target):
    notifs = list(
        api.subscribe(
            stub_target, ["/system/config/hostname"], insecure=True, mode="once"
        )
    )
    # api.subscribe yields notifications only (sync responses are dropped).
    assert len(notifs) == 1


def test_api_subscribe_forwards_subscription_options(stub_server):
    interval_ns = 2_000_000_000
    heartbeat_ns = 5_000_000_000

    notifs = list(
        api.subscribe(
            stub_server.target,
            ["/interface[name=Ethernet1]"],
            insecure=True,
            prefix="/interfaces",
            encoding="json-ietf",
            mode="once",
            submode="sample",
            interval=interval_ns,
            heartbeat=heartbeat_ns,
            suppress=True,
            aggregate=True,
            qos=17,
        )
    )

    assert len(notifs) == 1
    req = stub_server.servicer.last_subscribe_requests[0]
    sublist = req.subscribe
    assert [elem.name for elem in sublist.prefix.elem] == ["interfaces"]
    assert sublist.encoding == pb.JSON_IETF
    assert sublist.mode == pb.SubscriptionList.ONCE
    assert sublist.allow_aggregation is True
    assert sublist.qos.marking == 17

    sub = sublist.subscription[0]
    assert sub.path.elem[0].name == "interface"
    assert sub.path.elem[0].key["name"] == "Ethernet1"
    assert sub.mode == pb.SubscriptionMode.SAMPLE
    assert sub.sample_interval == interval_ns
    assert sub.heartbeat_interval == heartbeat_ns
    assert sub.suppress_redundant is True


def test_api_delete_replace_update(stub_target, stub_server):
    api.delete(stub_target, ["/a"], insecure=True)
    assert stub_server.servicer.last_set_request.delete
    api.replace(stub_target, [("/b", "v")], insecure=True)
    assert stub_server.servicer.last_set_request.replace
    api.update(stub_target, [("/c", "v")], insecure=True)
    assert stub_server.servicer.last_set_request.update


# ---------------------------------------------------------------------------
# TLS branch in Session._new_channel (AUDIT.md Testing #9)
# ---------------------------------------------------------------------------


def test_session_tls_branch_builds_secure_channel():
    """Without `insecure=True` and with a TLSConfig, Session must build a
    secure gRPC channel using the user's CA + client cert/key."""
    from unittest import mock

    from gnmi import session as session_mod
    from gnmi.session import Session, TLSConfig

    tls = TLSConfig(ca_cert=b"ca", client_cert=b"crt", client_key=b"key")

    captured: dict = {}

    def fake_creds(root_certificates, private_key, certificate_chain):
        captured["root"] = root_certificates
        captured["key"] = private_key
        captured["chain"] = certificate_chain
        return mock.sentinel.creds

    def fake_secure_channel(target, creds, options):
        captured["target"] = target
        captured["creds"] = creds
        return mock.MagicMock()

    with (
        mock.patch.object(
            session_mod, "ssl_channel_credentials", side_effect=fake_creds
        ),
        mock.patch.object(
            session_mod, "secure_channel", side_effect=fake_secure_channel
        ),
    ):
        Session("r1.lab:6030", tls=tls)

    assert captured["root"] == b"ca"
    assert captured["chain"] == b"crt"
    assert captured["key"] == b"key"
    assert captured["target"] == "r1.lab:6030"
    assert captured["creds"] is mock.sentinel.creds


def test_session_requires_tls_or_insecure():
    """Neither flag set: must raise rather than silently make an insecure
    channel."""
    from gnmi.session import Session

    with pytest.raises(ValueError):
        Session("r1.lab:6030")


# ---------------------------------------------------------------------------
# Stream-side error: server returns OK chunks then raises (AUDIT.md #6)
# ---------------------------------------------------------------------------


# ---------------------------------------------------------------------------
# TLS context branches (T9)
# ---------------------------------------------------------------------------


def test_tls_config_context_with_ca_cert():
    import ssl
    from unittest import mock

    from gnmi.tls import TLSConfig

    tls = TLSConfig(ca_cert=b"ca-data", client_cert=None, client_key=None)
    with mock.patch.object(ssl, "create_default_context") as mock_ctx:
        context = tls.context
        assert context is not None
    mock_ctx.assert_called_once_with(cadata=b"ca-data")


def test_tls_config_context_no_verify():
    from gnmi.tls import TLSConfig

    tls = TLSConfig(ca_cert=None, client_cert=None, client_key=None, no_verify=True)
    ctx = tls.context
    assert ctx.check_hostname is False


def test_tls_config_context_default():
    import ssl
    from unittest import mock

    from gnmi.tls import TLSConfig

    tls = TLSConfig(ca_cert=None, client_cert=None, client_key=None)
    with mock.patch.object(ssl, "create_default_context") as mock_ctx:
        context = tls.context
        assert context is not None
    mock_ctx.assert_called_once_with()


# ---------------------------------------------------------------------------
# Integration gaps (T10)
# ---------------------------------------------------------------------------


def test_set_then_get_round_trip(session, stub_server):
    session.set(updates=[("/x/y", "round-trip-val")])
    resp = session.get(["/x/y"])
    upd = resp.notifications[0].updates[0]
    assert upd.value.value == "round-trip-val"


def test_session_get_multi_path(session):
    resp = session.get(["/a", "/b", "/c"])
    paths = []
    for n in resp.notifications:
        for u in n.updates:
            paths.append(str(u.path))
    assert set(paths) == {"/a", "/b", "/c"}


def test_session_set_with_prefix(session, stub_server):
    session.set(prefix="/system", updates=[("/config/hostname", "new")])
    req = stub_server.servicer.last_set_request
    assert req.prefix.elem[0].name == "system"


def test_session_context_manager_closes_channel(stub_target):
    with Session(stub_target, insecure=True) as sess:
        sess.capabilities()
        channel = sess._channel
    # After exiting the context manager, the channel should be closed.
    # gRPC channels don't expose an is_closed property, but calling
    # an RPC on a closed channel raises.
    with pytest.raises(ValueError, match="closed channel"):
        list(channel.unary_unary("/gnmi.gNMI/Capabilities")(b""))


# ---------------------------------------------------------------------------
# Stream-side error (AUDIT.md #6)
# ---------------------------------------------------------------------------


def test_session_subscribe_propagates_stream_error(session, stub_server):
    """A non-OK status mid-stream must surface as grpc.RpcError on the
    next yield, not silently terminate."""

    def boom(request_iterator, context):
        # Consume the request, then fail with PERMISSION_DENIED.
        for _ in request_iterator:
            break
        context.set_code(grpc.StatusCode.PERMISSION_DENIED)
        context.set_details("nope")
        return
        yield  # pragma: no cover - keep generator type

    stub_server.servicer.subscribe_handler = boom

    with pytest.raises(grpc.RpcError) as ei:
        list(session.subscribe(["/a"], mode="once"))
    assert ei.value.code() == grpc.StatusCode.PERMISSION_DENIED


def test_session_subscribe_yields_partial_response_before_stream_error(
    session, stub_server
):
    def stream_then_fail(request_iterator, context):
        next(request_iterator)
        yield pb.SubscribeResponse(
            update=pb.Notification(
                timestamp=1,
                update=[
                    pb.Update(
                        path=pb.Path(elem=[pb.PathElem(name="partial")]),
                        val=pb.TypedValue(string_val="first"),
                    )
                ],
            )
        )
        context.abort(grpc.StatusCode.PERMISSION_DENIED, "subscribe denied")

    stub_server.servicer.subscribe_handler = stream_then_fail
    stream = iter(session.subscribe(["/partial"], mode="once"))

    first = next(stream)
    assert str(first.update.updates[0].path) == "/partial"
    assert first.update.updates[0].value.value == "first"
    with pytest.raises(grpc.RpcError) as ei:
        next(stream)

    assert ei.value.code() == grpc.StatusCode.PERMISSION_DENIED
