"""A certificate this PC makes for itself, so what the phone and Fairy say to each other is encrypted.

The phone cannot check it against anyone, so it warns once; the fingerprint shown on the PC is what the
user can compare. The private key stays in Fairy's own data folder.
"""

import ipaddress
import ssl
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path

DAYS = 397  # iPhones refuse certificates that last longer


@dataclass(frozen=True)
class Certificate:
    context: ssl.SSLContext
    fingerprint: str


def certificate(folder: Path, host: str) -> Certificate | None:
    """The certificate for this address, kept in `folder`; None when it cannot be made here."""
    try:
        from cryptography import x509
        from cryptography.hazmat.primitives import hashes, serialization
        from cryptography.hazmat.primitives.asymmetric import ec
        from cryptography.x509.oid import ExtendedKeyUsageOID, NameOID
    except ImportError:
        return None
    cert_file, key_file = folder / "cert.pem", folder / "key.pem"
    address = ipaddress.ip_address(host)

    def load() -> Certificate | None:
        try:
            made = x509.load_pem_x509_certificate(cert_file.read_bytes())
            names = made.extensions.get_extension_for_class(x509.SubjectAlternativeName).value
            if address not in names.get_values_for_type(x509.IPAddress):
                return None
            if made.not_valid_after_utc < datetime.now(UTC) + timedelta(days=7):
                return None
            context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
            context.minimum_version = ssl.TLSVersion.TLSv1_2
            context.load_cert_chain(cert_file, key_file)
            return Certificate(context, made.fingerprint(hashes.SHA256()).hex(":").upper())
        except (OSError, ValueError, ssl.SSLError, x509.ExtensionNotFound):
            return None

    if found := load():
        return found
    key = ec.generate_private_key(ec.SECP256R1())
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, f"Fairy AI {host}")])
    now = datetime.now(UTC)
    made = (
        x509.CertificateBuilder()
        .subject_name(name)
        .issuer_name(name)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - timedelta(days=1))
        .not_valid_after(now + timedelta(days=DAYS - 1))
        .add_extension(x509.SubjectAlternativeName([x509.IPAddress(address)]), critical=False)
        .add_extension(x509.BasicConstraints(ca=False, path_length=None), critical=True)
        .add_extension(x509.ExtendedKeyUsage([ExtendedKeyUsageOID.SERVER_AUTH]), critical=False)
        .sign(key, hashes.SHA256())
    )
    try:
        folder.mkdir(parents=True, exist_ok=True)
        key_file.write_bytes(
            key.private_bytes(
                serialization.Encoding.PEM,
                serialization.PrivateFormat.PKCS8,
                serialization.NoEncryption(),
            )
        )
        cert_file.write_bytes(made.public_bytes(serialization.Encoding.PEM))
    except OSError:
        return None
    return load()
