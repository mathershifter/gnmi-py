import pytest

from gnmi.models.subscribe import Poll, SubscribeRequest, SubscribeResponse
from gnmi.models.subscription import Subscription
from gnmi.models.subscription_list import SubscriptionList, SubscriptionListMode
from gnmi.protos import gnmi_ext_pb2 as ext_pb
from gnmi.protos import gnmi_pb2 as pb


def test_subscribe_request_subscribe_round_trip():
    orig = SubscribeRequest(
        subscribe=SubscriptionList(
            subscriptions=[
                Subscription(path="/interfaces/interface[name=Ethernet1]"),
                Subscription(path="/system"),
            ],
            mode=SubscriptionListMode.ONCE,
        )
    )
    decoded = SubscribeRequest.decode(orig.encode())
    assert decoded.subscribe is not None
    assert len(list(decoded.subscribe.subscriptions)) == 2
    assert decoded.subscribe.mode == SubscriptionListMode.ONCE


def test_subscribe_request_poll_round_trip():
    orig = SubscribeRequest(poll=Poll())
    decoded = SubscribeRequest.decode(orig.encode())
    assert decoded.poll is not None


# @pytest.mark.xfail(
#     strict=True,
#     reason="SubscribeRequest.decode reads v.subscribe and v.poll unconditionally; "
#     "protobuf returns default-constructed sub-messages for unset oneof fields, "
#     "so the unset side ends up populated. Should use v.HasField()/WhichOneof().",
# )
def test_subscribe_request_decode_distinguishes_unset_oneof():
    pb_only_poll = SubscribeRequest(poll=Poll()).encode()
    decoded = SubscribeRequest.decode(pb_only_poll)
    assert decoded.subscribe is None


def test_subscribe_request_rejects_both_subscribe_and_poll():
    # The wire format is a oneof — setting both is illegal. encode() must
    # surface that rather than silently dropping one.
    req = SubscribeRequest(
        subscribe=SubscriptionList(subscriptions=[Subscription(path="/a")]),
        poll=Poll(),
    )
    with pytest.raises(ValueError):
        req.encode()


def test_subscribe_request_rejects_neither_subscribe_nor_poll():
    with pytest.raises(ValueError):
        SubscribeRequest().encode()


def test_subscribe_response_update_decode():
    pb_resp = pb.SubscribeResponse(
        update=pb.Notification(
            timestamp=1234,
            update=[
                pb.Update(
                    path=pb.Path(elem=[pb.PathElem(name="a")]),
                    val=pb.TypedValue(string_val="v"),
                )
            ],
        )
    )
    decoded = SubscribeResponse.decode(pb_resp)
    assert decoded.sync_response is None
    assert decoded.error is None
    assert decoded.update is not None
    assert decoded.update.timestamp == 1234
    assert len(decoded.update.updates) == 1


def test_subscribe_response_sync_response_decode():
    decoded = SubscribeResponse.decode(pb.SubscribeResponse(sync_response=True))
    assert decoded.sync_response is True
    assert decoded.update is None


def test_subscribe_response_error_decode():
    with pytest.warns(DeprecationWarning):
        decoded = SubscribeResponse.decode(
            pb.SubscribeResponse(
                error=pb.Error(code=3, message="boom"),
            )
        )
    assert decoded.error is not None
    assert decoded.error.code == 3


def test_subscribe_response_encodes_update_variant():
    from gnmi.models.notification import Notification

    response = SubscribeResponse(update=Notification(timestamp=1234))

    encoded = response.encode()

    assert encoded.WhichOneof("response") == "update"
    assert encoded.update.timestamp == 1234


def test_subscribe_response_encode_requires_exactly_one_variant():
    with pytest.raises(ValueError, match="exactly one"):
        SubscribeResponse().encode()


def test_subscribe_response_round_trips_false_sync_and_extensions():
    extension = ext_pb.Extension(
        registered_ext=ext_pb.RegisteredExtension(
            id=ext_pb.EID_EXPERIMENTAL,
            msg=b"sync-extension",
        )
    )
    response = pb.SubscribeResponse(sync_response=False, extension=[extension])

    decoded = SubscribeResponse.decode(response)

    assert decoded.update is None
    assert decoded.sync_response is False
    assert decoded.extension == [extension]
    assert decoded.encode() == response


def test_subscribe_response_preserves_present_zero_code_error():
    extension = ext_pb.Extension(
        registered_ext=ext_pb.RegisteredExtension(
            id=ext_pb.EID_EXPERIMENTAL,
            msg=b"error-extension",
        )
    )
    response = pb.SubscribeResponse(
        error=pb.Error(message="informational"), extension=[extension]
    )

    with pytest.warns(DeprecationWarning):
        decoded = SubscribeResponse.decode(response)

    assert decoded.error is not None
    assert decoded.error.code == 0
    assert decoded.error.message == "informational"
    assert decoded.extension == [extension]
    assert decoded.encode() == response


# ---------------------------------------------------------------------------
# SubscriptionList.decode round-trip (T6)
# ---------------------------------------------------------------------------


def test_subscription_list_decode_round_trip():
    from gnmi.models.encoding import Encoding

    orig = SubscriptionList(
        subscriptions=[
            Subscription(path="/a"),
            Subscription(path="/b", mode="on-change"),
        ],
        prefix="/system",
        mode=SubscriptionListMode.ONCE,
        encoding=Encoding.JSON,
        qos=5,
        allow_aggregation=True,
        updates_only=True,
    )
    encoded = orig.encode()
    decoded = SubscriptionList.decode(encoded)
    assert decoded.mode == SubscriptionListMode.ONCE
    assert decoded.encoding == Encoding.JSON
    assert decoded.qos == 5
    assert decoded.allow_aggregation is True
    assert decoded.updates_only is True
    assert len(list(decoded.subscriptions)) == 2


def test_subscription_list_models_round_trip_and_class_descriptor_default():
    from gnmi.models import ModelData

    model = ModelData(name="openconfig-system", organization="OpenConfig", version="1")
    encoded = SubscriptionList(use_models=[model]).encode()

    assert encoded.use_models == [model.encode()]
    assert SubscriptionList.decode(encoded).use_models == [model]
    assert SubscriptionList.subscriptions == []
