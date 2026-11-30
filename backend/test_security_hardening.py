import unittest
from app import app

class SecurityHardeningTests(unittest.TestCase):
    def setUp(self):
        app.config["TESTING"] = True
        self.client = app.test_client()

    def test_csrf_token_is_not_cacheable(self):
        response = self.client.get("/api/csrf-token")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.headers.get("Cache-Control"), "no-store")
        self.assertTrue(response.get_json().get("csrf_token"))

    def test_cors_is_limited_to_configured_frontend(self):
        allowed = self.client.get("/api/csrf-token", headers={"Origin":"http://localhost:5174"})
        blocked = self.client.get("/api/csrf-token", headers={"Origin":"https://attacker.invalid"})
        self.assertEqual(allowed.headers.get("Access-Control-Allow-Origin"), "http://localhost:5174")
        self.assertIsNone(blocked.headers.get("Access-Control-Allow-Origin"))
        self.assertEqual(allowed.headers.get("Access-Control-Allow-Credentials"), "true")

    def test_security_headers_exist(self):
        response = self.client.get("/api/health")
        self.assertEqual(response.headers.get("X-Content-Type-Options"), "nosniff")
        self.assertEqual(response.headers.get("X-Frame-Options"), "DENY")
        self.assertEqual(response.headers.get("Referrer-Policy"), "strict-origin-when-cross-origin")

    def test_login_rate_limit_is_enforced(self):
        responses = [self.client.post("/api/login", json={"email":"bad@example.test","password":"bad"}) for _ in range(6)]
        self.assertTrue(any(response.status_code == 429 for response in responses),
                        [response.status_code for response in responses])

    def test_authenticated_mutation_requires_csrf(self):
        with self.client.session_transaction() as session:
            session["user_id"] = 999999
        response = self.client.post("/api/student/certificates", json={"course_id":1})
        self.assertEqual(response.status_code, 403)

if __name__ == "__main__":
    unittest.main(verbosity=2)
