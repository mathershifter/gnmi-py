from typing import Any, cast

import pytest

from gnmi.models.update_result import UpdateResult
from gnmi.protos import gnmi_pb2 as pb


def test_update_result():
    tests = [
        (
            ("/a/b/c", "replace"),
            pb.UpdateResult(
                path=pb.Path(
                    elem=[
                        pb.PathElem(name="a"),
                        pb.PathElem(name="b"),
                        pb.PathElem(name="c"),
                    ]
                ),
                op=pb.UpdateResult.Operation.REPLACE,
            ),
        )
    ]

    for test in tests:
        have, want = test
        path, op = have

        r = UpdateResult(path=path, op=op)
        assert r.encode() == want


def test_update_result_factory_rejects_invalid_type():
    with pytest.raises(TypeError, match="Invalid operation type"):
        UpdateResult.op_factory(cast(Any, None))


def test_update_result_round_trips_timestamp_and_error():
    response = pb.UpdateResult(
        timestamp=123,
        path=pb.Path(elem=[pb.PathElem(name="system")]),
        op=pb.UpdateResult.Operation.UPDATE,
        message=pb.Error(code=7, message="update rejected"),
    )

    with pytest.warns(DeprecationWarning):
        decoded = UpdateResult.decode(response)

    assert decoded.timestamp == 123
    assert decoded.error is not None
    assert decoded.error.code == 7
    assert decoded.error.message == "update rejected"
    assert decoded.encode() == response


def test_update_result_round_trips_absent_path():
    response = pb.UpdateResult(op=pb.UpdateResult.Operation.DELETE)
    decoded = UpdateResult.decode(response)
    assert decoded.path is None
    assert decoded.encode() == response
