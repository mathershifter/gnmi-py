import socket
import ssl
from dataclasses import dataclass

from grpc import ChannelCredentials, ssl_channel_credentials

from gnmi.models.target import Target


@dataclass
class TLSConfig:
    ca_cert: bytes | None
    client_cert: bytes | None
    client_key: bytes | None
    get_server_cert: bool = False

    def channel_credentials(self, target: Target) -> ChannelCredentials:
        trusted_cert = self.ca_cert or None
        if self.get_server_cert:
            trusted_cert = _get_server_certificate(target, self.context, pem=True)

        return ssl_channel_credentials(
            root_certificates=trusted_cert,
            private_key=self.client_key or None,
            certificate_chain=self.client_cert or None,
        )

    @property
    def context(self):
        return ssl.create_default_context(cadata=self.ca_cert)


def _get_server_certificate(
    t: Target, context: ssl.SSLContext | None = None, pem: bool = False
) -> bytes | None:
    hostaddr, port = t.hostaddr, t.port
    context = context if context else ssl.create_default_context()
    with (
        socket.create_connection((hostaddr, port)) as conn,
        context.wrap_socket(conn, server_hostname=hostaddr) as sconn,
    ):
        cert = sconn.getpeercert(binary_form=True)
        if not cert:
            return None
        if pem:
            return ssl.DER_cert_to_PEM_cert(cert).encode()
        return cert
