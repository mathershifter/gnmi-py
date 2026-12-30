"""Behavioral tests for the reusable in-process telemetry server."""

from gnmi.models import Update
from gnmi.session import Session
from tests.conftest import STUB_GNMI_VERSION


def test_mock_server_has_deterministic_capabilities(mock_gnmi_server):
    with Session(mock_gnmi_server.target, insecure=True) as session:
        response = session.capabilities()

    assert response.gnmi_version == STUB_GNMI_VERSION
    assert [encoding.name for encoding in response.supported_encodings] == [
        "JSON",
        "JSON_IETF",
    ]
    assert [
        (model.name, model.organization, model.version)
        for model in response.supported_models
    ] == [("openconfig-system", "OpenConfig", "1.0.0")]


def test_mock_server_get_reads_seeded_telemetry(mock_gnmi_server):
    with Session(mock_gnmi_server.target, insecure=True) as session:
        response = session.get(["/system/config/hostname", "/system/state/uptime"])

    values = {
        str(update.path): update.value.value
        for notification in response.notifications
        if notification is not None
        for update in notification.updates
    }
    assert values == {
        "/system/config/hostname": "mock-router",
        "/system/state/uptime": 1234,
    }


def test_mock_server_once_subscription_reads_seeded_telemetry(mock_gnmi_server):
    with Session(mock_gnmi_server.target, insecure=True) as session:
        responses = list(
            session.subscribe(
                ["/system/config/hostname", "/system/state/uptime"], mode="once"
            )
        )

    updates = [
        update
        for response in responses
        if not response.sync_response
        if response.update is not None
        for update in response.update.updates
    ]
    assert all(isinstance(update, Update) for update in updates)
    assert {str(update.path): update.value.value for update in updates} == {
        "/system/config/hostname": "mock-router",
        "/system/state/uptime": 1234,
    }
    assert responses[-1].sync_response is True


def test_mock_server_set_mutates_store_and_request_state_is_isolated(
    mock_gnmi_server_factory,
):
    first = mock_gnmi_server_factory()
    second = mock_gnmi_server_factory()

    assert first.servicer is not second.servicer
    assert first.servicer.store is not second.servicer.store
    assert second.servicer.last_set_request is None

    with Session(first.target, insecure=True) as session:
        session.set(updates=[("/system/config/hostname", "changed-router")])
        updated = session.get(["/system/config/hostname"])

    with Session(second.target, insecure=True) as session:
        untouched = session.get(["/system/config/hostname"])

    assert updated.notifications[0].updates[0].value.value == "changed-router"
    assert untouched.notifications[0].updates[0].value.value == "mock-router"
    assert first.servicer.last_set_request is not None
    assert second.servicer.last_set_request is None
    assert [elem.name for elem in first.servicer.last_get_request.path[0].elem] == [
        "system",
        "config",
        "hostname",
    ]
    assert [elem.name for elem in second.servicer.last_get_request.path[0].elem] == [
        "system",
        "config",
        "hostname",
    ]
