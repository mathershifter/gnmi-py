# -*- coding: utf-8 -*-

"""Coverage for the async API-level wrapper functions in gnmi.api (T2)."""

from gnmi.api import acapabilities, aget, adelete, areplace, aupdate, asubscribe
from gnmi.protos import gnmi_pb2 as pb
from tests.conftest import STUB_GNMI_VERSION


async def test_acapabilities(stub_server):
    resp = await acapabilities(stub_server.target, insecure=True)
    assert resp.gnmi_version == STUB_GNMI_VERSION


async def test_aget(stub_server):
    notifs = []
    async for notif in aget(
        stub_server.target, ["/system/config/hostname"], insecure=True
    ):
        notifs.append(notif)
    assert len(notifs) >= 1
    assert str(notifs[0].updates[0].path) == "/system/config/hostname"


async def test_adelete(stub_server):
    resp = await adelete(stub_server.target, ["/a/b"], insecure=True)
    assert any(r.op.name == "DELETE" for r in resp.responses)


async def test_areplace(stub_server):
    resp = await areplace(stub_server.target, [("/c/d", "val")], insecure=True)
    assert any(r.op.name == "REPLACE" for r in resp.responses)


async def test_aupdate(stub_server):
    resp = await aupdate(stub_server.target, [("/e/f", "val")], insecure=True)
    assert any(r.op.name == "UPDATE" for r in resp.responses)


async def test_asubscribe(stub_server):
    notifs = []
    async for notif in asubscribe(
        stub_server.target,
        ["/system/config/hostname"],
        insecure=True,
        mode="once",
    ):
        notifs.append(notif)
    assert len(notifs) >= 1


async def test_asubscribe_forwards_subscription_options(stub_server):
    interval_ns = 2_000_000_000
    heartbeat_ns = 5_000_000_000

    notifs = []
    async for notif in asubscribe(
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
    ):
        notifs.append(notif)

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
