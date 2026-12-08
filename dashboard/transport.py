"""One literal private bind address and one explicit peer for LAN mode."""
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from ipaddress import ip_address, ip_network
from pathlib import Path
import secrets
import ssl
import tempfile


def private_ipv4(value):
    ip = ip_address(value)
    if not any(ip in ip_network(net) for net in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16")):
        raise ValueError("Select a private LAN IPv4 address.")
    return str(ip)


def make_identity(host, password):
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import ec
    from cryptography.x509.oid import ExtendedKeyUsageOID, NameOID
    key = ec.generate_private_key(ec.SECP256R1())
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "ULTRON LAN")])
    now = datetime.now(timezone.utc)
    signer = ec.generate_private_key(ec.SECP256R1())
    root_name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "ULTRON pairing " + secrets.token_hex(5))])
    ca = (x509.CertificateBuilder().subject_name(root_name).issuer_name(root_name).public_key(signer.public_key())
          .serial_number(x509.random_serial_number()).not_valid_before(now - timedelta(minutes=2))
          .not_valid_after(now + timedelta(days=91))
          .add_extension(x509.BasicConstraints(ca=True, path_length=0), critical=True)
          .add_extension(x509.KeyUsage(False, False, False, False, False, True, True, False, False), critical=True)
          .add_extension(x509.SubjectKeyIdentifier.from_public_key(signer.public_key()), critical=False)
          .add_extension(x509.AuthorityKeyIdentifier.from_issuer_public_key(signer.public_key()), critical=False)
          .sign(signer, hashes.SHA256()))
    cert = (x509.CertificateBuilder().subject_name(name).issuer_name(root_name).public_key(key.public_key())
            .serial_number(x509.random_serial_number()).not_valid_before(now - timedelta(minutes=2))
            .not_valid_after(now + timedelta(days=90))
            .add_extension(x509.BasicConstraints(ca=False, path_length=None), critical=True)
            .add_extension(x509.SubjectAlternativeName([x509.IPAddress(ip_address(host))]), critical=False)
            .add_extension(x509.ExtendedKeyUsage([ExtendedKeyUsageOID.SERVER_AUTH]), critical=False)
            .add_extension(x509.AuthorityKeyIdentifier.from_issuer_public_key(signer.public_key()), critical=False)
            .add_extension(x509.KeyUsage(True,False,False,False,False,False,False,False,False),critical=True)
            .sign(signer, hashes.SHA256()))
    return (cert.public_bytes(serialization.Encoding.PEM) + ca.public_bytes(serialization.Encoding.PEM),
            key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                              serialization.BestAvailableEncryption(password.encode())))


@contextmanager
def tls_files(host, *, rotate=False):
    """Store only a user-bound DPAPI bundle. Uvicorn receives a temporary encrypted PEM."""
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes
    import win32crypt
    from core.workspace import private_root
    import base64
    import json
    import os
    from core.workspace import ordinary_path
    root = private_root()
    bundle = root / (private_ipv4(host) + ".identity")
    ordinary_path(bundle, file=True)
    if bundle.exists() and not rotate:
        raw = win32crypt.CryptUnprotectData(bundle.read_bytes(), None, None, None, 1)[1]
        password, cert64, key64 = json.loads(raw)
        cert, key = base64.b64decode(cert64), base64.b64decode(key64)
    else:
        password = secrets.token_urlsafe(32)
        cert, key = make_identity(host, password)
        raw = json.dumps([password, base64.b64encode(cert).decode(), base64.b64encode(key).decode()]).encode()
        protected = win32crypt.CryptProtectData(raw, "ULTRON TLS", None, None, None, 1)
        with tempfile.NamedTemporaryFile(dir=root, delete=False) as tmp:
            tmp.write(protected)
            tmp.flush()
            os.fsync(tmp.fileno())
        try:
            (os.replace if rotate else os.rename)(tmp.name, bundle)  # Windows refuses replacement if another creator won.
        finally:
            Path(tmp.name).unlink(missing_ok=True)
    chain = x509.load_pem_x509_certificates(cert)
    if len(chain) != 2:
        raise PermissionError("Rotate the previous LAN identity in the Network dialog.")
    parsed, ca = chain
    from cryptography.hazmat.primitives import serialization
    public = ordinary_path(root / (host + "-trust.cer"), file=True)
    with tempfile.NamedTemporaryFile(dir=root, delete=False) as tmp:
        tmp.write(ca.public_bytes(serialization.Encoding.DER))
    try:
        os.replace(tmp.name, public)
    finally:
        Path(tmp.name).unlink(missing_ok=True)
    if not parsed.not_valid_before_utc <= datetime.now(timezone.utc) < parsed.not_valid_after_utc:
        raise PermissionError("TLS certificate expired. Rotate and pair again.")
    with tempfile.TemporaryDirectory(dir=root) as tmp:
        crt, pem = Path(tmp) / "ultron.crt", Path(tmp) / "encrypted.pem"
        crt.write_bytes(cert)
        pem.write_bytes(key)
        yield ({"ssl_certfile": str(crt), "ssl_keyfile": str(pem), "ssl_keyfile_password": password,
                "ssl_version": ssl.PROTOCOL_TLS_SERVER},
               f"Public trust certificate {public}\nSHA-256 {ca.fingerprint(hashes.SHA256()).hex()}")
