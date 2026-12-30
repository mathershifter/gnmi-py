from dataclasses import dataclass, field

from gnmi.models.error import Error
from gnmi.models.model import BaseModel
from gnmi.models.notification import Notification
from gnmi.models.subscription_list import SubscriptionList
from gnmi.protos import gnmi_ext_pb2 as ext_pb2
from gnmi.protos import gnmi_pb2 as pb
from gnmi.util import oneof


@dataclass
class Poll(BaseModel[pb.Poll]):
    def encode(self) -> pb.Poll:
        return pb.Poll()

    @classmethod
    def decode(cls, v: pb.Poll) -> "Poll":
        return cls()


@dataclass
class SubscribeRequest(BaseModel[pb.SubscribeRequest]):
    subscribe: SubscriptionList | None = None
    poll: Poll | None = None

    extension: list[ext_pb2.Extension] = field(default_factory=list)

    def encode(self) -> pb.SubscribeRequest:
        sub = None
        poll = None

        idx = oneof(self.subscribe, self.poll)

        if self.subscribe and idx == 0:
            sub = self.subscribe.encode()
        elif self.poll and idx == 1:
            poll = self.poll.encode()
        else:
            raise ValueError("no paths requested for subscribe or poll ")

        return pb.SubscribeRequest(
            subscribe=sub,
            poll=poll,
            extension=self.extension,
        )

    @classmethod
    def decode(cls, v: pb.SubscribeRequest) -> "SubscribeRequest":
        if v.HasField(
            "subscribe"
        ):  # protobuf returns default-constructed sub-messages for unset oneof fields, so check presence first
            subscribe = SubscriptionList.decode(v.subscribe)
        else:
            subscribe = None

        if v.HasField("poll"):
            poll = Poll.decode(v.poll)
        else:
            poll = None

        return cls(subscribe=subscribe, poll=poll, extension=list(v.extension))


@dataclass
class SubscribeResponse(BaseModel[pb.SubscribeResponse]):
    update: Notification | None = None
    sync_response: bool | None = None
    error: Error | None = None
    extension: list[ext_pb2.Extension] = field(default_factory=list)

    def encode(self) -> pb.SubscribeResponse:
        selected = sum(
            item is not None for item in (self.update, self.sync_response, self.error)
        )
        if selected != 1:
            raise ValueError("exactly one subscribe response variant must be set")

        response = pb.SubscribeResponse(extension=self.extension)
        if self.update is not None:
            response.update.CopyFrom(self.update.encode())
        elif self.sync_response is not None:
            response.sync_response = self.sync_response
        elif self.error is not None:
            response.error.CopyFrom(self.error.encode())

        return response

    @classmethod
    def decode(cls, v: pb.SubscribeResponse) -> "SubscribeResponse":
        variant = v.WhichOneof("response")
        return cls(
            update=Notification.decode(v.update) if variant == "update" else None,
            sync_response=v.sync_response if variant == "sync_response" else None,
            error=Error.decode(v.error) if variant == "error" else None,
            extension=list(v.extension),
        )
