import csv
import os
import runpy
import shutil
import ssl
import unittest
from contextlib import chdir
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch


SCRIPT = Path(__file__).resolve().with_name("check_outlook_storage.py")
MAIL_SETTINGS = (
    "GMAIL_ACCOUNT=sender@example.com\n"
    "GMAIL_APP_PASSWORD=test-only\n"
    "GMAIL_RECIPIENTS=first@example.com, second@example.com\n"
)


class StorageReportTests(unittest.TestCase):
    def setUp(self):
        project = Path(self.enterContext(TemporaryDirectory()))
        app = project / "app"
        app.mkdir()
        self.script = shutil.copyfile(SCRIPT, app / SCRIPT.name)
        self.env = project / ".env"
        self.report = app / "outlook_storage.csv"
        self.enterContext(chdir(app))
        self.enterContext(patch.dict(os.environ, {}, clear=True))
        Path("credentials.txt").write_text("ClientID=test\nTenantID=test\nClientSecret=test\n")
        Path("accounts.csv").write_text("email\none@example.com\ntwo@example.com\n")
        self.enterContext(patch("requests.post")).return_value.json.return_value = {
            "access_token": "test-token"
        }
        graph = self.enterContext(patch("requests.get"))
        graph.return_value.json.side_effect = [
            {"value": [{"sizeInBytes": 1572864}]},
            {"value": [{"sizeInBytes": 2359296}]},
        ]
        self.connect = self.enterContext(patch("smtplib.SMTP_SSL", autospec=True))
        self.smtp = self.connect.return_value.__enter__.return_value
        self.smtp.send_message.return_value = {}

    def run_check(self):
        runpy.run_path(str(self.script), run_name="__main__")

    def test_sends_one_plaintext_summary_of_the_written_csv(self):
        self.env.write_text(MAIL_SETTINGS)
        rows_at_delivery = []

        def accept(message, *, to_addrs):
            with self.report.open(newline="") as stream:
                rows_at_delivery.extend(csv.DictReader(stream))
            return {}

        self.smtp.send_message.side_effect = accept
        self.run_check()
        self.smtp.send_message.assert_called_once()
        self.smtp.login.assert_called_once_with("sender@example.com", "test-only")
        self.assertEqual(self.connect.call_args.args, ("smtp.gmail.com", 465))
        tls = self.connect.call_args.kwargs["context"]
        self.assertTrue(tls.check_hostname)
        self.assertEqual(tls.verify_mode, ssl.CERT_REQUIRED)
        message = self.smtp.send_message.call_args.args[0]
        self.assertEqual(self.smtp.send_message.call_args.kwargs["to_addrs"],
                         ["first@example.com", "second@example.com"])
        self.assertEqual(message["From"], "sender@example.com")
        self.assertEqual(message.get_content_type(), "text/plain")
        self.assertEqual([row["Total Size (MB)"] for row in rows_at_delivery], ["1.5", "2.25"])
        for row in rows_at_delivery:
            self.assertIn(f"{row['Email']}: {float(row['Total Size (MB)']):.2f} MB",
                          message.get_content())

    def test_no_settings_keeps_csv_only_mode(self):
        self.run_check()
        self.assertTrue(self.report.is_file())
        self.connect.assert_not_called()

    def test_incomplete_settings_fail_after_saving_csv(self):
        self.env.write_text("GMAIL_ACCOUNT=sender@example.com\n")
        with self.assertRaisesRegex(ValueError, "GMAIL_APP_PASSWORD"):
            self.run_check()
        self.assertTrue(self.report.is_file())
        self.connect.assert_not_called()

    def test_partial_smtp_refusal_is_not_reported_as_success(self):
        self.env.write_text(MAIL_SETTINGS)
        self.smtp.send_message.return_value = {"second@example.com": (550, b"Rejected")}
        with self.assertRaisesRegex(RuntimeError, "refused"):
            self.run_check()
        self.assertTrue(self.report.is_file())

    def test_failed_csv_write_does_not_send_mail(self):
        self.env.write_text(MAIL_SETTINGS)
        self.report.mkdir()
        with self.assertRaises(IsADirectoryError):
            self.run_check()
        self.connect.assert_not_called()
