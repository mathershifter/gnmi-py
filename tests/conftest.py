import asyncio
import os
from collections.abc import Callable, Generator
from concurrent import futures
from typing import cast

import grpc
import pytest

from gnmi._env import env
from gnmi.models.path import Path
from gnmi.protos import gnmi_pb2 as pb
from gnmi.protos import gnmi_pb2_grpc
from gnmi.session import TLSConfig


# When no live gNMI device is provided, fall back to the in-process stub
# server below. Tests that fundamentally need a real device (state
# mutation, deadline-driven streaming) should gate on HAS_LIVE_TARGET.
def _has_live_target() -> bool:
    """Only opt in to integration tests when a target is explicitly configured."""
    return bool(os.getenv("GNMIP_TARGET"))


HAS_LIVE_TARGET: bool = _has_live_target()

requires_live_target = pytest.mark.skipif(
    not HAS_LIVE_TARGET,
    reason="requires a live gNMI target (set GNMIP_TARGET to enable)",
)


# ---------------------------------------------------------------------------
# In-process gNMI stub server
# ---------------------------------------------------------------------------


STUB_GNMI_VERSION = "0.10.0-stub"
STUB_HOSTNAME = "stub-target"


@pytest.fixture(scope="session", autouse=True)
def event_loop():
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    yield loop
    loop.close()


def _path_key(p: pb.Path) -> bytes:
    """Stable, hashable key for a proto Path."""
    return p.SerializeToString(deterministic=True)


class StubGNMIServicer(gnmi_pb2_grpc.gNMIServicer):
    def __init__(self):
        self.last_capability_request = None
        self.last_get_request = None
        self.last_set_request = None
        self.last_subscribe_requests: list[pb.SubscribeRequest] = []
        self.last_metadata: list[tuple[str, str]] = []

        # Backing store for default get/set behavior.
        self.store: dict[bytes, pb.TypedValue] = {}

        self.capabilities_handler = self._default_capabilities
        self.get_handler = self._default_get
        self.set_handler = self._default_set
        self.subscribe_handler = self._default_subscribe

    def seed(self, path: str, value: pb.TypedValue) -> None:
        """Add one exact path/value pair to this server's mock telemetry."""
        self.store[_path_key(Path.from_str(path).encode())] = value

    # --- defaults -----------------------------------------------------

    def _default_capabilities(self, request, context):
        return pb.CapabilityResponse(
            gNMI_version=STUB_GNMI_VERSION,
            supported_encodings=[pb.JSON, pb.JSON_IETF],
            supported_models=[
                pb.ModelData(
                    name="openconfig-system",
                    organization="OpenConfig",
                    version="1.0.0",
                )
            ],
        )

    def _default_get(self, request, context):
        notifications = []
        for path in request.path:
            val = self.store.get(
                _path_key(path),
                pb.TypedValue(string_val=STUB_HOSTNAME),
            )
            notifications.append(
                pb.Notification(
                    timestamp=1,
                    prefix=request.prefix if request.HasField("prefix") else None,
                    update=[pb.Update(path=path, val=val)],
                )
            )
        return pb.GetResponse(notification=notifications)

    def _default_set(self, request, context):
        results = []
        for d in request.delete:
            self.store.pop(_path_key(d), None)
            results.append(pb.UpdateResult(path=d, op=pb.UpdateResult.DELETE))
        for r in request.replace:
            self.store[_path_key(r.path)] = r.val
            results.append(pb.UpdateResult(path=r.path, op=pb.UpdateResult.REPLACE))
        for u in request.update:
            self.store[_path_key(u.path)] = u.val
            results.append(pb.UpdateResult(path=u.path, op=pb.UpdateResult.UPDATE))
        return pb.SetResponse(
            prefix=request.prefix if request.HasField("prefix") else None,
            response=results,
            timestamp=1,
        )

    def _default_subscribe(self, request_iterator, context):
        # Echo each subscribed path as a single update, then send sync.
        for req in request_iterator:
            self.last_subscribe_requests.append(req)
            if not req.HasField("subscribe"):
                continue
            sl = req.subscribe
            for sub in sl.subscription:
                val = self.store.get(
                    _path_key(sub.path),
                    pb.TypedValue(string_val=STUB_HOSTNAME),
                )
                yield pb.SubscribeResponse(
                    update=pb.Notification(
                        timestamp=1,
                        prefix=sl.prefix if sl.HasField("prefix") else None,
                        update=[pb.Update(path=sub.path, val=val)],
                    )
                )
            yield pb.SubscribeResponse(sync_response=True)

    # --- dispatch -----------------------------------------------------

    def Capabilities(self, request, context):
        self.last_capability_request = request
        self.last_metadata = list(context.invocation_metadata())
        return self.capabilities_handler(request, context)

    def Get(self, request, context):
        self.last_get_request = request
        self.last_metadata = list(context.invocation_metadata())
        return self.get_handler(request, context)

    def Set(self, request, context):
        self.last_set_request = request
        self.last_metadata = list(context.invocation_metadata())
        return self.set_handler(request, context)

    def Subscribe(self, request_iterator, context):
        self.last_metadata = list(context.invocation_metadata())
        yield from self.subscribe_handler(request_iterator, context)


class _StubServer:
    def __init__(self, server: grpc.Server, servicer: StubGNMIServicer, port: int):
        self.server = server
        self.servicer = servicer
        self.port = port

    @property
    def target(self) -> str:
        return f"127.0.0.1:{self.port}"


@pytest.fixture
def stub_server_factory() -> Generator[Callable[[], _StubServer], None, None]:
    """Create isolated in-process servers and stop them after the test."""
    servers: list[_StubServer] = []

    def start_server() -> _StubServer:
        servicer = StubGNMIServicer()
        server = grpc.server(futures.ThreadPoolExecutor(max_workers=5))
        gnmi_pb2_grpc.add_gNMIServicer_to_server(servicer, server)
        port = server.add_insecure_port("127.0.0.1:0")
        server.start()
        instance = _StubServer(server, servicer, port)
        servers.append(instance)
        return instance

    yield start_server

    for instance in servers:
        instance.server.stop(grace=None)


@pytest.fixture
def stub_server(stub_server_factory: Callable[[], _StubServer]) -> _StubServer:
    return stub_server_factory()


@pytest.fixture
def mock_gnmi_server_factory(
    stub_server_factory: Callable[[], _StubServer],
) -> Callable[[], _StubServer]:
    """Return a factory for servers seeded with deterministic mock telemetry."""

    def start_seeded_server() -> _StubServer:
        instance = stub_server_factory()
        instance.servicer.seed(
            "/system/config/hostname", pb.TypedValue(string_val="mock-router")
        )
        instance.servicer.seed("/system/state/uptime", pb.TypedValue(uint_val=1234))
        return instance

    return start_seeded_server


@pytest.fixture
def mock_gnmi_server(
    mock_gnmi_server_factory: Callable[[], _StubServer],
) -> _StubServer:
    """A deterministic test server with a small seeded telemetry store."""
    return mock_gnmi_server_factory()


@pytest.fixture
def stub_target(stub_server: _StubServer) -> str:
    return stub_server.target


@pytest.fixture
def target(request: pytest.FixtureRequest) -> str:
    if HAS_LIVE_TARGET:
        return env.GNMIP_TARGET
    return cast(_StubServer, request.getfixturevalue("stub_server")).target


@pytest.fixture
def tlsconfig() -> TLSConfig | None:
    if not HAS_LIVE_TARGET:
        return None
    with open(env.GNMIP_TLS_CA, "r") as fh:
        root_cert = fh.read().encode()
    with open(env.GNMIP_TLS_CERT) as fh:
        client_cert = fh.read().encode()
    with open(env.GNMIP_TLS_KEY) as fh:
        client_key = fh.read().encode()

    return TLSConfig(
        ca_cert=root_cert,
        client_cert=client_cert,
        client_key=client_key,
    )


@pytest.fixture
def is_insecure() -> bool:
    if not HAS_LIVE_TARGET:
        return True
    return env.GNMIP_INSECURE
