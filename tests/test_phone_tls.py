"""This PC's own certificate for the phone connection."""

import importlib.util
import ssl
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fairy.phone_tls import certificate

HAS = importlib.util.find_spec("cryptography") is not None


@unittest.skipUnless(HAS, "the cryptography package is not installed")
class Certificate(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)

    def test_it_is_made_once_for_the_address_and_kept(self):
        first = certificate(self.folder, "192.168.1.20")
        again = certificate(self.folder, "192.168.1.20")
        self.assertEqual(first.fingerprint, again.fingerprint)
        self.assertRegex(first.fingerprint, r"^([0-9A-F]{2}:){31}[0-9A-F]{2}$")
        self.assertIsInstance(first.context, ssl.SSLContext)
        self.assertGreaterEqual(first.context.minimum_version, ssl.TLSVersion.TLSv1_2)

    def test_a_new_address_or_a_damaged_file_gets_a_new_one(self):
        first = certificate(self.folder, "192.168.1.20")
        moved = certificate(self.folder, "192.168.1.21")
        self.assertNotEqual(first.fingerprint, moved.fingerprint)
        (self.folder / "cert.pem").write_text("broken", encoding="utf-8")
        self.assertNotEqual(certificate(self.folder, "192.168.1.21").fingerprint, moved.fingerprint)

    def test_a_client_trusting_it_accepts_the_address_it_was_made_for(self):
        from cryptography import x509

        certificate(self.folder, "127.0.0.1")
        loaded = x509.load_pem_x509_certificate((self.folder / "cert.pem").read_bytes())
        names = loaded.extensions.get_extension_for_class(x509.SubjectAlternativeName).value
        self.assertEqual(
            [str(ip) for ip in names.get_values_for_type(x509.IPAddress)], ["127.0.0.1"]
        )
        self.assertLessEqual((loaded.not_valid_after_utc - loaded.not_valid_before_utc).days, 398)
        self.assertFalse(loaded.extensions.get_extension_for_class(x509.BasicConstraints).value.ca)


class Missing(unittest.TestCase):
    def test_without_the_package_there_is_no_certificate(self):
        with patch.dict("sys.modules", {"cryptography": None}):
            self.assertIsNone(certificate(Path(tempfile.gettempdir()) / "none", "127.0.0.1"))


if __name__ == "__main__":
    unittest.main()
