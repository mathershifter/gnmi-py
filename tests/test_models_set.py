import pytest

from gnmi.models.set import SetRequest, SetResponse
from gnmi.models.update_result import Operation, UpdateResult
from gnmi.protos import gnmi_pb2 as pb


def test_model_set_request():
    tests = [
        (
            SetRequest(prefix="z", deletes=["a/b/b/a", "a/c/d/c"]),
            pb.SetRequest(
                prefix=pb.Path(elem=[pb.PathElem(name="z")]),
                delete=[
                    pb.Path(
                        elem=[
                            pb.PathElem(name="a"),
                            pb.PathElem(name="b"),
                            pb.PathElem(name="b"),
                            pb.PathElem(name="a"),
                        ]
                    ),
                    pb.Path(
                        elem=[
                            pb.PathElem(name="a"),
                            pb.PathElem(name="c"),
                            pb.PathElem(name="d"),
                            pb.PathElem(name="c"),
                        ]
                    ),
                ],
            ),
        )
    ]

    for test in tests:
        want, have = test
        assert want.encode() == have
        assert SetRequest.decode(have) == want


def test_model_set_response_round_trip():
    resp = SetResponse(
        prefix="/system",
        responses=[
            UpdateResult(path="/config/hostname", op=Operation.UPDATE),
            UpdateResult(path="/state/stale", op=Operation.DELETE),
        ],
        timestamp=99,
    )
    encoded = resp.encode()
    assert encoded.timestamp == 99
    assert len(encoded.response) == 2

    decoded = SetResponse.decode(encoded)
    assert decoded.timestamp == 99
    assert [r.op.name for r in decoded.responses] == ["UPDATE", "DELETE"]


def test_model_set_response_decode_empty():
    decoded = SetResponse.decode(pb.SetResponse())
    assert decoded.responses == []
    assert decoded.prefix is None
    assert decoded.message is None
    assert decoded.encode() == pb.SetResponse()


def test_set_response_factories_accept_models_and_protobufs():
    model_response = UpdateResult(path="/system", op=Operation.UPDATE)
    proto_response = pb.UpdateResult(
        path=pb.Path(elem=[pb.PathElem(name="interfaces")]),
        op=pb.UpdateResult.Operation.DELETE,
    )

    responses = SetResponse.responses_factory([model_response, proto_response])

    assert responses[0] is model_response
    assert responses[1] == UpdateResult.decode(proto_response)


@pytest.mark.parametrize(
    "prefix",
    [
        "/system",
        pb.Path(elem=[pb.PathElem(name="system")]),
    ],
)
def test_set_response_prefix_factory_accepts_path_inputs(prefix):
    path = SetResponse.prefix_factory(prefix)

    assert str(path) == "/system"


def test_model_set_response_preserves_present_zero_code_message():
    response = pb.SetResponse(message=pb.Error(message="informational"))

    with pytest.warns(DeprecationWarning):
        decoded = SetResponse.decode(response)

    assert decoded.message is not None
    assert decoded.message.code == 0
    assert decoded.message.message == "informational"
    assert decoded.encode() == response
