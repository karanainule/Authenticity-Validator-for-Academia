"""Load settings in a separate process without connecting to any database."""
import os
from pathlib import Path
import subprocess
import sys
import unittest
from secrets import token_urlsafe


class ConfigTests(unittest.TestCase):
    def setUp(self):
        self.env = {
            **os.environ,
            "RENDER": "true",
            "DATABASE_URL": "postgresql://example.invalid/registry",
            "SECRET_KEY": token_urlsafe(32),
            "FRONTEND_URL": "https://frontend.invalid/",
            "PORT": "9301",
            "MAX_FILE_SIZE": "10485760",
            "ACCESS_TOKEN_EXPIRE_MINUTES": "30",
        }
        # Exercise Render detection without an explicit environment override.
        self.env.pop("DEGREEGUARD_ENV", None)

    def load_settings(self):
        # Reimport settings in a fresh interpreter for each environment.
        code = """
from app.config import PRODUCTION, settings
assert PRODUCTION
assert settings.PORT == 9301
assert settings.FRONTEND_URL == 'https://frontend.invalid'
assert settings.ACCESS_TOKEN_EXPIRE_MINUTES == 30
"""
        return subprocess.run(
            [sys.executable, "-c", code], cwd=Path(__file__).resolve().parents[1],
            env=self.env, capture_output=True, text=True, timeout=10,
        )

    def test_render_settings(self):
        self.assertEqual(self.load_settings().returncode, 0)

    def test_missing_production_settings(self):
        for key in ("SECRET_KEY", "DATABASE_URL", "FRONTEND_URL"):
            with self.subTest(key=key):
                value = self.env.pop(key)
                result = self.load_settings()
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("Production requires " + key, result.stderr)
                self.env[key] = value

    def test_invalid_upload_limit(self):
        self.env["MAX_FILE_SIZE"] = "-2"
        self.assertIn("MAX_FILE_SIZE must be positive", self.load_settings().stderr)

    def test_invalid_origin_or_expiry(self):
        self.env["FRONTEND_URL"] = "https://frontend.invalid/login"
        self.assertIn("FRONTEND_URL must be", self.load_settings().stderr)
        self.env["FRONTEND_URL"] = "https://frontend.invalid"
        self.env["ACCESS_TOKEN_EXPIRE_MINUTES"] = "0"
        self.assertIn("must be positive", self.load_settings().stderr)
