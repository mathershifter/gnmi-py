"""
Configuration model for gNMI client configuration.

For future use, this model may be extended to include additional configuration options such as authentication credentials, TLS settings, etc.
"""

from dataclasses import dataclass, field

from gnmi.models.model import BaseModel
from gnmi.models.subscribe import SubscribeRequest
from gnmi.models.target import Target
from gnmi.protos import gnmi_pb2 as gnmi_pb
from gnmi.protos import target_pb2 as pb


@dataclass
class Configuration(BaseModel[pb.Configuration]):
    request: dict[str, SubscribeRequest] = field(default_factory=dict)
    target: dict[str, Target] = field(default_factory=dict)
    instance_id: str = ""
    meta: dict[str, str] = field(default_factory=dict)

    @classmethod
    def decode(cls, v: pb.Configuration) -> "Configuration":
        request: dict[str, SubscribeRequest] = {}
        for key, request_value in v.request.items():
            request[key] = SubscribeRequest.decode(request_value)

        target: dict[str, Target] = {}
        for key, target_value in v.target.items():
            target[key] = Target.decode(target_value)

        return cls(
            request=request,
            target=target,
            instance_id=v.instance_id,
            meta=dict(v.meta),
        )

    def encode(self) -> pb.Configuration:
        request: dict[str, gnmi_pb.SubscribeRequest] = {}
        for key, request_value in self.request.items():
            request[key] = request_value.encode()

        targets: dict[str, pb.Target] = {}
        for key, target_value in self.target.items():
            targets[key] = target_value.encode()

        return pb.Configuration(
            request=request,
            target=targets,
            instance_id=self.instance_id,
            meta=self.meta,
        )
