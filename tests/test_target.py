from typing import cast

from gnmi.models.target import (
    Target,
    TargetDescriptor,
    TargetLike,
    _split_addr_port,
    target_factory,
)
from gnmi.protos import target_pb2 as pb


def test_target_factory():
    tests: list[tuple[Target, pb.Target, bool]] = [
        # (
        #     Target([":6030", "127.0.0.2:6030"]),
        #     pb.Target(addresses=[
        #         "localhost:6030",
        #         "127.0.0.2:6030"
        #     ]),
        #     True
        # ),
        # (
        #     target_factory("unix:///var/run/gnmi.sock"),
        #     pb.Target(addresses=[
        #         "unix:///var/run/gnmi.sock"
        #     ]),
        #     True
        # ),
        # (
        #     Target("localhost"),
        #     pb.Target(addresses=[f"localhost:{IANA_GNMI_PORT}"]),
        #     True
        # ),
        (
            target_factory("localhost:6030"),
            pb.Target(addresses=["localhost:6030"]),
            True,
        ),
        (
            target_factory("cr-1.internal.corp.io:6030"),
            pb.Target(addresses=["cr-1.internal.corp.io:6030"]),
            True,
        ),
        (
            target_factory("127.0.0.1:6030"),
            pb.Target(addresses=["127.0.0.1:6030"]),
            True,
        ),
        (target_factory("[::1]:6030"), pb.Target(addresses=["[::1]:6030"]), True),
        (
            target_factory("[dead:beef::1]:6030"),
            pb.Target(addresses=["[dead:beef::1]:6030"]),
            True,
        ),
    ]

    for test in tests:
        have, want, ok = test
        if ok:
            assert have.encode() == want


def test_target_address_property():
    t = Target(hostaddr="r1", port=6030)
    assert t.address == "r1:6030"


def test_target_address_property_missing_port_raises():
    import pytest

    t = Target(hostaddr="r1", port=0)
    with pytest.raises(ValueError, match="missing port"):
        _ = t.address


def test_target_factory_invalid_type_raises():
    import pytest

    with pytest.raises(TypeError):
        target_factory(cast(TargetLike, 12345))


def test_split_addr_port():
    tests = [
        (
            ":6030",
            ("", 6030),
        ),
        (
            "cr-1.internal.corp.io",
            ("cr-1.internal.corp.io", 0),
        ),
        (
            "127.0.0.1:6030",
            ("127.0.0.1", 6030),
        ),
        (
            "[::1]:6030",
            ("::1", 6030),
        ),
        (
            "[dead:beef::1]:6030",
            ("dead:beef::1", 6030),
        ),
        (
            "[dead:beef::1]",
            ("dead:beef::1", 0),
        ),
    ]

    for test in tests:
        t, want = test
        got = _split_addr_port(t)
        assert got == want, f"split_addr_port({t!r}) == {got!r}, want {want!r}"


def test_target_descriptor_converts_inputs_and_returns_target():
    class HasTarget:
        target = TargetDescriptor()

        def __init__(self, target):
            self.target = target

    original = Target(hostaddr="router", port=6030)
    from_model = HasTarget(original)
    from_proto = HasTarget(pb.Target(addresses=["router:6031"]))
    from_tuple = HasTarget(("router", 6032))

    assert from_model.target is original
    assert from_proto.target == Target(hostaddr="router", port=6031)
    assert from_tuple.target == Target(hostaddr="router", port=6032)
