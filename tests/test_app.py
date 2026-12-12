"""Smoke tests: every module's pages respond and admin pages are protected."""
import os
import re
import tempfile
import unittest

from modules import database

database.DATABASE = os.path.join(tempfile.mkdtemp(), "smoke.db")

from app import app  # noqa: E402


class SmokeTests(unittest.TestCase):
    def setUp(self):
        self.c = app.test_client()

    def test_public_pages(self):
        for url in ("/", "/register", "/login"):
            self.assertEqual(self.c.get(url).status_code, 200, url)

    def test_admin_pages_need_login(self):
        for url in ("/dashboard", "/audit", "/member/1"):
            r = self.c.get(url)
            self.assertEqual(r.status_code, 302, url)
            self.assertIn("/login", r.headers["Location"])

    def test_post_without_csrf_token_is_rejected(self):
        self.assertEqual(self.c.post("/login", data={"username": "a", "password": "b"}).status_code, 400)

    def test_admin_login_and_dashboard(self):
        token = re.search(r'name="_csrf" value="([^"]+)"', self.c.get("/login").text).group(1)
        r = self.c.post("/login", data={"username": "admin", "password": "Admin@12345", "_csrf": token})
        self.assertEqual(r.status_code, 302)
        self.assertEqual(self.c.get("/dashboard").status_code, 200)

    def test_security_headers_present(self):
        h = self.c.get("/").headers
        self.assertEqual(h["X-Frame-Options"], "DENY")
        self.assertIn("default-src 'self'", h["Content-Security-Policy"])


if __name__ == "__main__":
    unittest.main()
