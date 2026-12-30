from dataclasses import dataclass, field

from gnmi.models.encoding import Encoding
from gnmi.models.model import BaseModel
from gnmi.models.model_data import ModelData
from gnmi.protos import gnmi_ext_pb2 as ext_pb2
from gnmi.protos import gnmi_pb2 as pb
from gnmi.util import get_gnmi_constant


@dataclass
class CapabilityRequest(BaseModel[pb.CapabilityRequest]):
    extension: list[ext_pb2.Extension] = field(default_factory=list)

    def encode(self) -> pb.CapabilityRequest:
        return pb.CapabilityRequest(
            extension=self.extension,
        )

    @classmethod
    def decode(cls, v: pb.CapabilityRequest) -> "CapabilityRequest":
        return CapabilityRequest(
            extension=list(v.extension),
        )


@dataclass
class CapabilityResponse(BaseModel[pb.CapabilityResponse]):
    supported_models: list[ModelData]
    supported_encodings: list[Encoding]
    gnmi_version: str
    extensions: list[ext_pb2.Extension] = field(default_factory=list)

    def encode(self) -> pb.CapabilityResponse:
        return pb.CapabilityResponse(
            supported_models=[m.encode() for m in self.supported_models],
            supported_encodings=[
                get_gnmi_constant(e.name) for e in self.supported_encodings
            ],
            gNMI_version=self.gnmi_version,
            extension=self.extensions,
        )

    @classmethod
    def decode(cls, v: pb.CapabilityResponse) -> "CapabilityResponse":
        # data.supported_encodings
        return CapabilityResponse(
            supported_models=[ModelData.decode(m) for m in v.supported_models],
            supported_encodings=[Encoding(e) for e in v.supported_encodings],
            gnmi_version=v.gNMI_version,
            extensions=list(v.extension),
        )
