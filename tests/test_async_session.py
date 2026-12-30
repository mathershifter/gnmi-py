"""Coverage for gnmi.async_session.AsyncSession.

The grpc.aio client can talk to the same sync stub server used by
test_session_stub.py, so these tests reuse the `stub_server` fixture and
drive AsyncSession via `asyncio.run` — no pytest-asyncio dep needed.

Each xfail test names the AsyncSession bug it covers in its reason
string so the test surface doubles as a defect catalog.
"""

from __future__ import annotations

import asyncio
from unittest import mock

import grpc
import pytest

from gnmi import async_session as async_mod
from gnmi import tls as tls_mod
from gnmi.async_session import AsyncSession
from gnmi.async_session import TLSConfig as AsyncTLSConfig
from gnmi.models.encoding import Encoding
from gnmi.models.model_data import ModelData
from gnmi.protos import gnmi_ext_pb2 as ext_pb
from gnmi.protos import gnmi_pb2 as pb
from tests.conftest import STUB_GNMI_VERSION, STUB_HOSTNAME


def _run(coro):
    """Drive an async test function from a sync test."""
    return asyncio.run(coro)


# ---------------------------------------------------------------------------
# Happy paths
# ---------------------------------------------------------------------------


async def test_async_capabilities(stub_server):

    sess = AsyncSession(stub_server.target, insecure=True)
    try:
        resp = await sess.capabilities()
    finally:
        await sess._channel.close(None)

    assert resp.gnmi_version == STUB_GNMI_VERSION


async def test_async_get_echoes_paths(stub_server):
    sess = AsyncSession(stub_server.target, insecure=True)
    try:
        resp = await sess.get(["/system/config/hostname"])
    finally:
        await sess._channel.close(None)

    assert len(resp.notifications) == 1
    upd = resp.notifications[0].updates[0]
    assert str(upd.path) == "/system/config/hostname"
    assert upd.value.value == STUB_HOSTNAME


async def test_async_get_forwards_encoding_models_and_extensions(stub_server):
    sess = AsyncSession(stub_server.target, insecure=True)
    model = ModelData(
        name="openconfig-system", organization="OpenConfig", version="1.0.0"
    )
    extension = ext_pb.Extension(
        registered_ext=ext_pb.RegisteredExtension(
            id=ext_pb.EID_EXPERIMENTAL,
            msg=b"async-session-extension",
        )
    )
    try:
        await sess.get(
            ["/system/state/hostname"],
            encoding=Encoding.JSON_IETF,
            models=[model],
            extensions=[extension],
        )
    finally:
        await sess._channel.close(None)

    request = stub_server.servicer.last_get_request
    assert request.encoding == pb.JSON_IETF
    assert list(request.use_models) == [model.encode()]
    assert list(request.extension) == [extension]


async def test_async_set_round_trips_all_ops(stub_server):

    sess = AsyncSession(stub_server.target, insecure=True)
    try:
        resp = await sess.set(
            deletes=["/a/b"],
            replacements=[("/c/d", "v")],
            updates=[("/e/f", "v")],
        )
    finally:
        await sess._channel.close(None)

    assert [r.op.name for r in resp.responses] == ["DELETE", "REPLACE", "UPDATE"]


async def test_async_set_accepts_none_for_optional_ops(stub_server):
    sess = AsyncSession(stub_server.target, insecure=True)
    try:
        await sess.set(
            deletes=None,
            replacements=None,
            updates=None,
            union_replacements=None,
        )
    finally:
        await sess._channel.close(None)

    req = stub_server.servicer.last_set_request
    assert not req.delete
    assert not req.replace
    assert not req.update
    assert not req.union_replace


async def test_async_subscribe_streams_then_sync(stub_server):

    sess = AsyncSession(stub_server.target, insecure=True)
    try:
        seen = []
        saw_sync = False
        async for resp in sess.subscribe(["/a", "/b"], mode="once"):
            if resp.sync_response:
                saw_sync = True
                break
            assert resp.update is not None
            for upd in resp.update.updates:
                seen.append(str(upd.path))

    finally:
        await sess._channel.close(None)
    assert saw_sync
    assert set(seen) == {"/a", "/b"}


async def test_async_session_string_target_now_accepted(stub_server):
    """Regression for the prior API mismatch — AsyncSession now wraps a
    string target the way sync Session does."""

    sess = AsyncSession(stub_server.target, insecure=True)
    try:
        cap = await sess.capabilities()
    finally:
        await sess._channel.close(None)

    assert cap.gnmi_version == STUB_GNMI_VERSION


def test_async_session_requires_tls_or_insecure():
    """Neither flag set must raise (mirror sync Session)."""
    sess = AsyncSession.__new__(AsyncSession)
    sess._target = mock.MagicMock(address="r1.lab:6030")
    sess._tls = None
    sess._insecure = False
    sess._grpc_options = {}.items()
    with pytest.raises(ValueError):
        sess._new_channel()


async def test_async_session_dict_metadata_is_iterable_of_pairs(stub_server):
    """String-valued dict metadata must flow through to the server as
    (key, value) pairs."""

    sess = AsyncSession(
        stub_server.target,
        insecure=True,
        metadata={"username": "u", "password": "p"},
    )
    try:
        await sess.capabilities()
    finally:
        await sess._channel.close(None)

    md = dict(stub_server.servicer.last_metadata)
    assert md.get("username") == "u"
    assert md.get("password") == "p"


def test_async_session_get_server_cert_fetches_pem(stub_server):
    """When get_server_cert=True, AsyncSession must fetch the PEM-encoded
    cert (not the parsed-dict ssl.getpeercert() output) and forward it as
    `root_certificates`."""
    fetched_pem = b"-----BEGIN CERTIFICATE-----FETCHED-----END CERTIFICATE-----"
    tls = AsyncTLSConfig(
        ca_cert=b"user-ca",
        client_cert=None,
        client_key=None,
        get_server_cert=True,
    )

    captured: dict = {}

    def fake_creds(root_certificates, private_key, certificate_chain):
        captured["root"] = root_certificates
        return mock.sentinel.creds

    with (
        mock.patch.object(
            AsyncTLSConfig,
            "context",
            new_callable=mock.PropertyMock,
            return_value=mock.sentinel.ctx,
        ),
        mock.patch.object(
            tls_mod, "_get_server_certificate", return_value=fetched_pem
        ) as fake_fetch,
        mock.patch.object(tls_mod, "ssl_channel_credentials", side_effect=fake_creds),
        mock.patch.object(async_mod, "secure_channel", return_value=mock.MagicMock()),
    ):
        AsyncSession("r1.lab:6030", tls=tls)

    # Must request the PEM form so the bytes are usable as root_certificates.
    assert fake_fetch.call_args.kwargs.get("pem") is True
    assert captured["root"] == fetched_pem


def test_async_session_tls_branch_builds_secure_channel():
    tls = AsyncTLSConfig(ca_cert=b"ca", client_cert=b"crt", client_key=b"key")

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
        mock.patch.object(tls_mod, "ssl_channel_credentials", side_effect=fake_creds),
        mock.patch.object(async_mod, "secure_channel", side_effect=fake_secure_channel),
    ):
        AsyncSession("r1.lab:6030", tls=tls)

    assert captured["root"] == b"ca"
    assert captured["chain"] == b"crt"
    assert captured["key"] == b"key"
    assert captured["target"] == "r1.lab:6030"
    assert captured["creds"] is mock.sentinel.creds


# ---------------------------------------------------------------------------
# Open bugs
# ---------------------------------------------------------------------------


async def test_async_session_supports_async_context_manager(stub_server):
    async with AsyncSession(stub_server.target, insecure=True) as sess:
        cap = await sess.capabilities()

        assert cap.gnmi_version == STUB_GNMI_VERSION


async def test_async_context_manager_awaits_channel_close():
    sess = AsyncSession.__new__(AsyncSession)
    sess._channel = mock.Mock()
    sess._channel.close = mock.AsyncMock()

    async with sess:
        pass

    sess._channel.close.assert_awaited_once_with(None)


async def test_async_session_propagates_rpc_error(stub_server):
    """Native error propagation: AsyncSession surfaces grpc.aio.AioRpcError
    (a subclass of grpc.RpcError) so callers see the gRPC contract
    directly. Matches sync Session, which also propagates grpc.RpcError."""
    from gnmi.protos import gnmi_pb2 as pb

    def boom(request, context):
        context.set_code(grpc.StatusCode.PERMISSION_DENIED)
        context.set_details("nope")
        return pb.GetResponse()

    stub_server.servicer.get_handler = boom

    with pytest.raises(grpc.RpcError) as ei:
        sess = AsyncSession(stub_server.target, insecure=True)
        try:
            await sess.get(["/x"])
        finally:
            await sess._channel.close(None)
    assert ei.value.code() == grpc.StatusCode.PERMISSION_DENIED


async def test_async_subscribe_propagates_error_after_partial_response(stub_server):
    """An update received before a stream error stays observable, and the
    next iteration surfaces the gRPC status."""
    from gnmi.protos import gnmi_pb2 as pb

    def stream_then_fail(request_iterator, context):
        # Consume the request before sending a response, as a real server does.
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

    async with AsyncSession(stub_server.target, insecure=True) as sess:
        stream = sess.subscribe(["/partial"], mode="once")
        iterator = aiter(stream)
        first = await anext(iterator)
        assert first.update is not None
        first_update = first.update.updates[0]
        assert str(first_update.path) == "/partial"
        assert first_update.value.value == "first"

        with pytest.raises(grpc.RpcError) as ei:
            await anext(iterator)

    assert ei.value.code() == grpc.StatusCode.PERMISSION_DENIED


async def test_async_session_normalizes_non_string_metadata_values(stub_server):

    sess = AsyncSession(
        stub_server.target,
        insecure=True,
        metadata={"trace_id": 42},
    )
    try:
        await sess.capabilities()
    finally:
        await sess._channel.close(None)

    md = dict(stub_server.servicer.last_metadata)
    assert md.get("trace_id") == "42"
