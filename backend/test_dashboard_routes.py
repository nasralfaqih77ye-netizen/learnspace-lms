import unittest
from unittest.mock import patch
from app import app

class DashboardRouteTests(unittest.TestCase):
    def setUp(self):
        self.client=app.test_client()
        app.config["TESTING"]=True

    def test_dashboard_pages_are_registered_in_frontend_source(self):
        from pathlib import Path
        root=Path(__file__).resolve().parents[1]/"frontend"/"src"
        router=(root/"router"/"index.js").read_text(encoding="utf-8")
        self.assertIn("StudentDashboardView",router)
        self.assertIn("InstructorDashboardView",router)
        self.assertIn("SuperAdminDashboardView",router)
        self.assertIn("school-admin-dashboard",router)

    def test_dashboard_api_endpoints_require_authentication(self):
        for path in ("/api/student/courses","/api/student/progress","/api/student/certificates","/api/notifications","/api/instructor/courses","/api/admin/schools"):
            response=self.client.get(path)
            self.assertIn(response.status_code,(401,403),path)

    def test_cors_credentials_for_local_frontend(self):
        response=self.client.get("/api/csrf-token",headers={"Origin":"http://localhost:5174"})
        self.assertEqual(response.headers.get("Access-Control-Allow-Origin"),"http://localhost:5174")
        self.assertEqual(response.headers.get("Access-Control-Allow-Credentials"),"true")

    def test_csrf_and_health_endpoints(self):
        health=self.client.get("/api/health")
        self.assertIn(health.status_code,(200,503))
        csrf=self.client.get("/api/csrf-token")
        self.assertEqual(csrf.status_code,200)
        self.assertTrue(csrf.get_json().get("csrf_token"))

if __name__=="__main__":
    unittest.main(verbosity=2)
