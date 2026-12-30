import time

from gnmi.models import Notification
from gnmi.models.path import Path
from gnmi.protos import gnmi_pb2 as pb


def test_notification():
    now = time.time_ns()
    tests = [
        (
            Notification(
                timestamp=now,
                prefix="z",
                deletes=["a/b"],
                updates=[("a/b", "test"), ("a/c", {"another": "test"})],
            ),
            pb.Notification(
                timestamp=now,
                prefix=pb.Path(elem=[pb.PathElem(name="z", key={})]),
                delete=[pb.Path(elem=[pb.PathElem(name="a"), pb.PathElem(name="b")])],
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
            ),
        ),
        (
            Notification(
                timestamp=now,
                updates=[],
                deletes=[
                    "/interfaces/interface[name=Ethernet1]",
                ],
            ),
            pb.Notification(
                timestamp=now,
                delete=[
                    pb.Path(
                        elem=[
                            pb.PathElem(name="interfaces", key={}),
                            pb.PathElem(name="interface", key={"name": "Ethernet1"}),
                        ]
                    )
                ],
            ),
        ),
        (
            Notification(
                timestamp=now,
                prefix="",
                updates=[],
                deletes=[
                    "/interfaces/interface[name=Ethernet1]",
                ],
            ),
            pb.Notification(
                timestamp=now,
                prefix=pb.Path(),
                delete=[
                    pb.Path(
                        elem=[
                            pb.PathElem(name="interfaces", key={}),
                            pb.PathElem(name="interface", key={"name": "Ethernet1"}),
                        ]
                    )
                ],
            ),
        ),
        (
            Notification(
                timestamp=now,
                prefix="/interfaces",
                deletes=[
                    "interface[name=Ethernet1]",
                ],
            ),
            pb.Notification(
                timestamp=now,
                prefix=pb.Path(
                    elem=[
                        pb.PathElem(name="interfaces", key={}),
                    ]
                ),
                delete=[
                    pb.Path(
                        elem=[
                            pb.PathElem(name="interface", key={"name": "Ethernet1"}),
                        ]
                    )
                ],
            ),
        ),
    ]

    for test in tests:
        notif, want = test
        assert Notification.decode(want).encode() == want, (
            "Decoded and re-encoded notification does not match expected"
        )
        assert Notification.decode(notif.encode()) == notif, (
            "Decoded and re-encoded notification does not match original"
        )
        assert Notification.decode(want) == notif
        assert notif.encode() == want
        # assert Notification.decode(want) == notif


def test_notification_deletes_factory_converts_supported_path_inputs():
    encoded_path = pb.Path(elem=[pb.PathElem(name="interfaces")])

    paths = Notification.deletes_factory(
        ["/system", Path.from_str("/state"), encoded_path]
    )

    assert [str(path) for path in paths] == ["/system", "/state", "/interfaces"]
