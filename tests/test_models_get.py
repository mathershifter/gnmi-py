import time

from gnmi.models import Notification
from gnmi.models.encoding import Encoding
from gnmi.models.get import DataType, GetRequest, GetResponse
from gnmi.models.model_data import ModelData
from gnmi.models.path import Path
from gnmi.models.update import update_factory
from gnmi.protos import gnmi_ext_pb2 as ext_pb
from gnmi.protos import gnmi_pb2 as pb


def test_get_request():
    tests = [
        (
            GetRequest(
                prefix="z",
                paths=[
                    "a/b/b/a",
                    "a/c/d/c",
                ],
                type=DataType.ALL,
            ),
            pb.GetRequest(
                prefix=pb.Path(elem=[pb.PathElem(name="z")]),
                path=[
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
        assert GetRequest.decode(have) == want


def test_get_response():
    now = time.time_ns()
    tests = [
        (
            GetResponse(
                notifications=[
                    Notification(
                        timestamp=now,
                        prefix=Path.from_str("z"),
                        deletes=[Path.from_str(p) for p in ["a/b"]],
                        updates=[
                            update_factory(u)
                            for u in [("a/b", "test"), ("a/c", {"another": "test"})]
                        ],
                    ),
                ]
            ),
            pb.GetResponse(
                notification=[
                    pb.Notification(
                        timestamp=now,
                        prefix=pb.Path(elem=[pb.PathElem(name="z")]),
                        delete=[
                            pb.Path(elem=[pb.PathElem(name="a"), pb.PathElem(name="b")])
                        ],
                        update=[
                            pb.Update(
                                path=pb.Path(
                                    elem=[
                                        pb.PathElem(name="a", key={}),
                                        pb.PathElem(name="b", key={}),
                                    ]
                                ),
                                val=pb.TypedValue(string_val="test"),
                            ),
                            pb.Update(
                                path=pb.Path(
                                    elem=[
                                        pb.PathElem(name="a", key={}),
                                        pb.PathElem(name="c", key={}),
                                    ]
                                ),
                                val=pb.TypedValue(json_val=b'{"another": "test"}'),
                            ),
                        ],
                    )
                ]
            ),
        )
    ]

    for test in tests:
        want, have = test

        assert want.encode() == have
        decoded = GetResponse.decode(have)
        assert len(decoded.notifications) == len(want.notifications)
        for got_n, want_n in zip(decoded.notifications, want.notifications):
            assert got_n.timestamp == want_n.timestamp
            assert len(got_n.updates) == len(want_n.updates)


def test_get_request_data_type_round_trip():
    # Each DataType variant must survive encode → decode.
    for dt in DataType:
        req = GetRequest(paths=["/a"], type=dt)
        decoded = GetRequest.decode(req.encode())
        assert decoded.type == dt


def test_get_request_accepts_integer_data_type():
    assert GetRequest(type=1).type is DataType.CONFIG


def test_get_request_round_trips_encoding_models_and_extensions():
    model = ModelData(
        name="openconfig-system", organization="OpenConfig", version="1.0.0"
    )
    extension = ext_pb.Extension(
        registered_ext=ext_pb.RegisteredExtension(
            id=ext_pb.EID_EXPERIMENTAL,
            msg=b"request-extension",
        )
    )
    request = GetRequest(
        paths=["/system/state/hostname"],
        encoding=Encoding.JSON_IETF,
        models=[model],
        extensions=[extension],
    )

    encoded = request.encode()

    assert encoded.encoding == pb.JSON_IETF
    assert list(encoded.use_models) == [model.encode()]
    assert list(encoded.extension) == [extension]

    decoded = GetRequest.decode(encoded)
    assert decoded.encoding == Encoding.JSON_IETF
    assert decoded.models == [model]
    assert decoded.extensions == [extension]
    assert decoded.encode() == encoded


def test_get_response_round_trips_error_extensions_and_atomic_notifications():
    extension = ext_pb.Extension(
        registered_ext=ext_pb.RegisteredExtension(
            id=ext_pb.EID_EXPERIMENTAL,
            msg=b"response-extension",
        )
    )
    response = pb.GetResponse(
        notification=[pb.Notification(timestamp=123, atomic=True)],
        error=pb.Error(code=7, message="partial result"),
        extension=[extension],
    )

    import pytest

    with pytest.warns(DeprecationWarning):
        decoded = GetResponse.decode(response)

    assert decoded.error is not None
    assert decoded.error.code == 7
    assert decoded.error.message == "partial result"
    assert decoded.extension == [extension]
    assert decoded.notifications[0].atomic is True
    assert decoded.encode() == response
