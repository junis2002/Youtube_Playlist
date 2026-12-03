"""임시 토큰과 모의 OAuth 응답으로 영상 앱의 저장 인증 복구 경로를 검증한다."""

import json
import sys
import unittest
from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock, patch

from google.auth.exceptions import RefreshError, TransportError
from requests.exceptions import ConnectionError

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from video.core import auth


def oauth_response(status, payload):
    return Mock(status=status, data=json.dumps(payload).encode("utf-8"))


class AuthRecoveryTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.token = self.root / "token.json"
        self.marker = "synthetic-private-diagnostic"
        self.expired = {"token": "old-test-token", "refresh_token": "test-refresh", "client_id": "test-client",
                        "client_secret": "test-secret", "scopes": auth.SCOPES, "expiry": "2000-01-01T00:00:00Z"}
        self.token.write_text(json.dumps(self.expired), encoding="utf-8")
        self.transport = self.enterContext(patch.object(auth, "Request")).return_value
        self.build = self.enterContext(patch.object(auth, "build"))
        self.flow = self.enterContext(patch.object(auth.InstalledAppFlow, "from_client_config"))

    def error_message(self):
        with self.assertRaises(auth.AuthError) as caught:
            auth.get_service(self.root)
        message = str(caught.exception)
        for hidden in (self.marker, self.expired["refresh_token"], self.expired["client_secret"], str(self.root)):
            self.assertNotIn(hidden, message)
        self.build.assert_not_called()
        self.flow.assert_not_called()
        return message

    def test_explicit_invalid_grant_prompts_for_login_without_overwriting_token(self):
        original = self.token.read_bytes()
        self.transport.return_value = oauth_response(400, {"error": "invalid_grant", "error_description": self.marker})
        message = self.error_message()
        self.assertIn("invalid_grant", message)
        self.assertIn("Google 계정 로그인", message)
        self.transport.assert_called_once()
        self.assertEqual(self.token.read_bytes(), original)

    def test_other_oauth_rejection_does_not_misclassify_description_as_revocation(self):
        original = self.token.read_bytes()
        self.transport.return_value = oauth_response(400, {
            "error": "invalid_client", "error_description": f"invalid_grant · {self.marker}",
        })
        message = self.error_message()
        self.assertIn("OAuth", message)
        self.assertNotIn("invalid_grant", message)
        self.assertEqual(self.token.read_bytes(), original)

    def test_explicit_reconnect_preserves_old_token_until_browser_consent_succeeds(self):
        original = self.token.read_bytes()
        client = {"installed": {"client_id": "test-client", "client_secret": "test-secret",
                                "auth_uri": "https://accounts.google.com/o/oauth2/auth",
                                "token_uri": "https://oauth2.googleapis.com/token"}}
        auth.save_client_secrets(self.root, json.dumps(client).encode())
        self.transport.return_value = oauth_response(400, {"error": "invalid_grant"})
        self.assertIn("invalid_grant", self.error_message())
        replacement = auth.Credentials("replacement-access", refresh_token="replacement-refresh", client_id="test-client",
                                       client_secret="test-secret", token_uri=client["installed"]["token_uri"],
                                       scopes=auth.SCOPES, granted_scopes=auth.SCOPES, expiry=datetime(2099, 1, 1))
        browser = self.flow.return_value.run_local_server
        browser.side_effect = [TimeoutError(self.marker), replacement]
        with self.assertRaisesRegex(auth.AuthError, "브라우저 로그인") as cancelled:
            auth.get_service(self.root, login=True)
        self.assertNotIn(self.marker, str(cancelled.exception))
        self.assertEqual(self.token.read_bytes(), original)
        self.build.assert_not_called()

        self.assertIs(auth.get_service(self.root, login=True), self.build.return_value)
        saved = json.loads(self.token.read_text(encoding="utf-8"))
        self.assertEqual((saved["token"], saved["refresh_token"], saved["scopes"]),
                         ("replacement-access", "replacement-refresh", auth.SCOPES))
        self.assertIs(auth.get_service(self.root), self.build.return_value)
        self.assertEqual(browser.call_count, 2)
        self.transport.assert_called_once()

    def test_transient_refresh_errors_can_retry_with_the_original_credentials(self):
        original = self.token.read_bytes()
        for error in (TransportError(self.marker), ConnectionError(self.marker), OSError(self.marker),
                      RefreshError(self.marker, retryable=True),
                      RefreshError(self.marker, {"error": "temporarily_unavailable"})):
            with self.subTest(error=type(error).__name__):
                self.transport.side_effect = error
                message = self.error_message()
                self.assertIn("다시 시도", message)
                self.assertNotIn("로그인", message)
                self.assertEqual(self.token.read_bytes(), original)
        self.transport.side_effect = None
        self.transport.return_value = oauth_response(200, {"access_token": "renewed-test-token", "expires_in": 3600})
        self.assertIs(auth.get_service(self.root), self.build.return_value)
        saved = json.loads(self.token.read_text(encoding="utf-8"))
        self.assertEqual(saved["token"], "renewed-test-token")
        self.assertEqual(saved["refresh_token"], self.expired["refresh_token"])
        self.transport.reset_mock()
        self.assertIs(auth.get_service(self.root), self.build.return_value)
        self.transport.assert_not_called()
        self.flow.assert_not_called()

    def test_missing_malformed_and_unreadable_tokens_are_distinguished_without_refresh(self):
        self.token.unlink()
        self.assertIsNone(auth.get_service(self.root))
        for content in (b"\xff", self.marker.encode(), b"[]", b'{"client_id":"fixture"}'):
            with self.subTest(content=content):
                self.token.write_bytes(content)
                message = self.error_message()
                self.assertIn("token.json", message)
                self.assertIn("형식", message)
                self.assertEqual(self.token.read_bytes(), content)
        original = self.token.read_bytes()
        with patch.object(Path, "open", side_effect=PermissionError(self.marker)):
            message = self.error_message()
        self.assertIn("읽기 권한", message)
        self.assertNotIn("로그인", message)
        self.assertEqual(self.token.read_bytes(), original)
        self.transport.assert_not_called()
