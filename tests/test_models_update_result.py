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
