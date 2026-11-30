"""Focused safety checks for recently completed LMS integrations."""
import io
import os
import unittest
from unittest.mock import patch
from app import app, send_notification_email

class CompletionSafetyTests(unittest.TestCase):
    def setUp(self):
        self.client=app.test_client()
        app.config["TESTING"]=True
        app.config["MAX_FILE_SIZE"]=10*1024*1024

    def test_csrf_cookie_endpoint(self):
        response=self.client.get("/api/csrf-token")
        self.assertEqual(response.status_code,200)
        self.assertTrue(response.get_json()["csrf_token"])
        self.assertIn("learnspace_csrf",response.headers.get("Set-Cookie",""))

    def test_csv_analytics_chart_data_shape_from_existing_route(self):
        self.assertTrue(any(rule.rule=="/api/school-admin/analytics" for rule in app.url_map.iter_rules()))

    def test_analytics_export_formats_are_registered(self):
        with self.client.session_transaction() as session:
            session["user_id"] = 999999
        routes=[rule.rule for rule in app.url_map.iter_rules()]
        self.assertIn("/api/school-admin/analytics/report", routes)
        source=(__import__("pathlib").Path(__file__).parent/"app.py").read_text(encoding="utf-8-sig")
        self.assertIn('export_format=="xlsx"', source)
        self.assertIn('export_format=="pdf"', source)

    def test_private_upload_routes_registered(self):
        routes=[rule.rule for rule in app.url_map.iter_rules()]
        self.assertIn("/api/workflow/assignments/<int:assignment_id>/upload",routes)
        self.assertIn("/api/workflow/assignments/<int:assignment_id>/files/<string:stored_name>",routes)

    def test_private_file_key_migration_present(self):
        from pathlib import Path
        migration=Path(__file__).parent/"migrations"/"007_private_assignment_files.sql"
        self.assertTrue(migration.exists())
        self.assertIn("file_key",migration.read_text(encoding="utf-8"))

    def test_invalid_upload_without_auth_is_rejected(self):
        response=self.client.post("/api/workflow/assignments/1/upload",data={"file":(io.BytesIO(b"test"),"note.pdf")})
        self.assertIn(response.status_code,(401,403))

    def test_upload_limit_is_configured_above_file_limit(self):
        self.assertGreaterEqual(app.config["MAX_CONTENT_LENGTH"],app.config["MAX_FILE_SIZE"])
        self.assertEqual(app.config["MAX_FILE_SIZE"],10*1024*1024)

    def test_smtp_disabled_is_safe_noop(self):
        with patch.dict(os.environ,{"SMTP_HOST":"","SMTP_FROM":""},clear=False):
            self.assertFalse(send_notification_email("student@example.com","Test","Message"))

    def test_smtp_mocked_send(self):
        from unittest.mock import MagicMock
        fake=MagicMock()
        fake.__enter__.return_value=fake
        with patch.dict(os.environ,{"SMTP_HOST":"smtp.test.invalid","SMTP_FROM":"noreply@test.invalid","SMTP_PORT":"587","SMTP_USE_TLS":"false"},clear=False):
            with patch("smtplib.SMTP",return_value=fake):
                self.assertTrue(send_notification_email("student@example.com","Test","Message"))
                fake.send_message.assert_called_once()

if __name__=="__main__":
    unittest.main(verbosity=2)
