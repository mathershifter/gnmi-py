import pytest

from gnmi.models import Update
from gnmi.models.path import Path
from gnmi.models.update import update_factory
from gnmi.models.value import Value
from gnmi.protos import gnmi_pb2 as pb


def test_update():
    tests = [
        (
            Update(path="a/b", value="test"),
            pb.Update(
                path=pb.Path(
                    elem=[
                        pb.PathElem(name="a", key={}),
                        pb.PathElem(name="b", key={}),
                    ]
                ),
                val=pb.TypedValue(string_val="test"),
            ),
        ),
        (
            Update(Path.from_str("a/b"), {"another": "test"}, 1),
            pb.Update(
                path=pb.Path(
                    elem=[
                        pb.PathElem(name="a", key={}),
                        pb.PathElem(name="b", key={}),
                    ]
                ),
                val=pb.TypedValue(json_val=b'{"another": "test"}'),
                duplicates=1,
            ),
        ),
    ]

    for test in tests:
        have, want = test

        assert isinstance(have.value, Value)
        assert isinstance(have.path, Path)
        assert want == have.encode()
        assert Update.decode(want) == have


def test_update_factory_decodes_protobuf_update():
    encoded = pb.Update(
        path=pb.Path(elem=[pb.PathElem(name="system")]),
        val=pb.TypedValue(string_val="router"),
    )

    decoded = update_factory(encoded)

    assert decoded == Update(path="/system", value="router")


def test_update_factory_rejects_invalid_input():
    with pytest.raises(ValueError, match="Invalid update format"):
        update_factory("/system")  # type: ignore[arg-type]
