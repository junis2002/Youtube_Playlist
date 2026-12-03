"""Windows 로컬 브라우저에서 Google 데스크톱 앱 OAuth를 수행한다."""
from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path
from typing import Any

from google.auth.exceptions import GoogleAuthError, RefreshError, TransportError
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import Resource, build
from requests.exceptions import RequestException

SCOPES = ["https://www.googleapis.com/auth/youtube"]


class AuthError(Exception):
    """인증 화면에 표시할 수 있는 한국어 오류."""


def _save_private(path: Path, text: str) -> None:
    # 같은 디렉터리에서 임시 파일을 닫은 뒤 교체해야 Windows에서도 원자적으로 저장된다.
    temporary: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w", encoding="utf-8", dir=path.parent, delete=False,
            prefix=".youtube-auth-", suffix=".tmp",
        ) as handle:
            temporary = Path(handle.name)
            handle.write(text)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, path)
        temporary = None
    except OSError:
        raise AuthError("인증 파일을 저장할 수 없습니다. 프로젝트 폴더의 쓰기 권한을 확인하세요.") from None
    finally:
        if temporary is not None:
            try:
                temporary.unlink(missing_ok=True)
            except OSError:
                raise AuthError("임시 인증 파일을 정리할 수 없습니다. 앱 폴더의 쓰기 권한을 확인하세요.") from None


def _client_config(raw: bytes) -> dict[str, Any]:
    try:
        installed = json.loads(raw.decode("utf-8-sig"))["installed"]
        # 업로드한 파일의 임의 주소로 로그인 정보가 전송되지 않도록 Google 발급 주소만 사용한다.
        if not isinstance(installed, dict) or not all(
            isinstance(installed.get(key), str) and installed[key].strip()
            for key in ("client_id", "client_secret")
        ):
            raise ValueError
        if installed.get("auth_uri") not in {
            "https://accounts.google.com/o/oauth2/auth",
            "https://accounts.google.com/o/oauth2/v2/auth",
        } or installed.get("token_uri") != "https://oauth2.googleapis.com/token":
            raise ValueError
        return {"installed": installed}
    except (ValueError, KeyError, TypeError):
        raise AuthError(
            "Google Cloud Console에서 ‘데스크톱 앱’ 유형의 OAuth 클라이언트 JSON을 다시 다운로드하세요."
        ) from None


def save_client_secrets(root: Path, raw: bytes) -> None:
    """선택한 OAuth 클라이언트 JSON을 검증한 후 로컬 앱 폴더에 저장한다."""
    _save_private(root / "client_secrets.json", json.dumps(_client_config(raw)))


def _read_client(root: Path) -> dict[str, Any] | None:
    try:
        return _client_config((root / "client_secrets.json").read_bytes())
    except FileNotFoundError:
        return None
    except OSError:
        raise AuthError("client_secrets.json 파일을 열 수 없습니다. 앱 폴더의 읽기 권한을 확인하세요.") from None


def _authorize(config: dict[str, Any]) -> Credentials:
    # 루프백 콜백은 임시 포트를 사용하며 OAuth 인증 코드는 앱 화면에 표시하지 않는다.
    try:
        flow = InstalledAppFlow.from_client_config(config, SCOPES, autogenerate_code_verifier=True)
        credentials = flow.run_local_server(
            host="127.0.0.1",
            port=0,
            open_browser=True,
            authorization_prompt_message=None,
            success_message="Sign-in complete. Return to the playlist app.",
            timeout_seconds=180,
            prompt="consent select_account",
            access_type="offline",
        )
    except Exception:
        raise AuthError("브라우저 로그인을 완료하지 못했습니다. 테스트 사용자, 네트워크 및 동의를 확인하고 다시 시도하세요.") from None
    if not credentials.refresh_token or (
        credentials.granted_scopes and not set(SCOPES).issubset(credentials.granted_scopes)
    ):
        raise AuthError("YouTube 권한을 모두 허용한 뒤 다시 로그인하세요.")
    return credentials


def _read_token(path: Path) -> Credentials | None:
    try:
        raw = path.read_bytes()
    except FileNotFoundError:
        return None
    except OSError:
        raise AuthError("token.json 파일을 열 수 없습니다. 파일의 읽기 권한과 사용 중인 프로그램을 확인하세요.") from None
    try:
        stored = json.loads(raw.decode("utf-8-sig"))
        if not isinstance(stored, dict) or not all(
            isinstance(stored.get(key), str) and stored[key].strip()
            for key in ("client_id", "client_secret", "refresh_token")
        ):
            raise ValueError
        token = stored.get("token")
        if token is not None:
            if not isinstance(token, str):
                raise ValueError
            if not token.strip():
                stored["token"] = None  # 저장된 갱신 토큰으로 복구할 수 있다.
        credentials = Credentials.from_authorized_user_info(stored)
        authorized = credentials.has_scopes(SCOPES)
    except (ValueError, KeyError, TypeError, AttributeError, RecursionError):
        raise AuthError("token.json의 형식을 읽을 수 없습니다. ‘Google 계정 로그인(OAuth)’으로 인증을 새로 저장하세요.") from None
    if not authorized:
        raise AuthError("저장한 토큰의 YouTube 권한이 부족합니다. Google 계정 로그인을 다시 진행하세요.")
    return credentials


def _refresh_code(error: RefreshError) -> str:
    # google-auth는 보통 두 번째 인수에 OAuth 오류 객체를 담는다. 원문은 표시하지 않는다.
    for part in error.args:
        if isinstance(part, dict) and isinstance(part.get("error"), str):
            return part["error"]
    if error.args and isinstance(error.args[0], str):
        return error.args[0].partition(":")[0].strip()
    return ""


def _refresh(credentials: Credentials) -> None:
    transient = "Google 인증 서버에서 갱신을 완료하지 못했습니다. 연결 상태를 확인하고 잠시 후 다시 시도하세요."
    try:
        credentials.refresh(Request())
    except RefreshError as error:
        code = _refresh_code(error)
        if code == "invalid_grant":
            raise AuthError("Google이 저장된 인증의 갱신을 거절했습니다(invalid_grant). ‘Google 계정 로그인(OAuth)’으로 다시 연결하세요.") from None
        if getattr(error, "retryable", False) or code in {"temporarily_unavailable", "server_error", "internal_failure"}:
            raise AuthError(transient) from None
        raise AuthError("Google이 인증 갱신 요청을 승인하지 않았습니다. OAuth 설정과 연결한 계정의 YouTube 권한을 확인하세요.") from None
    except (TransportError, RequestException, OSError):
        raise AuthError(transient) from None
    except GoogleAuthError as error:
        if getattr(error, "retryable", False):
            raise AuthError(transient) from None
        raise AuthError("인증 갱신을 완료할 수 없습니다. OAuth 설정과 클라이언트 파일을 확인하세요.") from None
    except (ValueError, TypeError, KeyError, AttributeError, OverflowError):
        # 공급자가 잘못된 필드 형식을 보내면 SDK 변환 오류에 응답 본문 일부가 들어갈 수 있다.
        raise AuthError("Google 인증 서버의 갱신 응답 형식을 읽지 못했습니다. 잠시 후 다시 시도하세요.") from None


def get_service(root: Path, login: bool = False) -> Resource | None:
    """저장된 토큰을 사용한다. login=True이면 계정을 명시적으로 선택한다."""
    token = root / "token.json"
    if login:
        config = _read_client(root)
        if config is None:
            raise AuthError("client_secrets.json을 업로드하거나 영상 앱 폴더에 넣은 뒤 다시 로그인하세요.")
        credentials = _authorize(config)
        _save_private(token, credentials.to_json())
    else:
        credentials = _read_token(token)
        if credentials is None:
            return None
        config = _read_client(root)
        if config and config["installed"]["client_id"] != credentials.client_id:
            raise AuthError("OAuth 클라이언트가 변경되었습니다. 새 클라이언트로 다시 로그인하세요.")
        if not credentials.valid:
            _refresh(credentials)
            # Google이 갱신 토큰을 교체한 경우에도 새 자격 증명을 즉시 보관한다.
            _save_private(token, credentials.to_json())

    try:
        # 정적 discovery 문서를 사용하는 API 클라이언트 구성 자체는 유닛을 소비하지 않는다.
        return build("youtube", "v3", credentials=credentials, cache_discovery=False, static_discovery=True)
    except Exception:
        raise AuthError("YouTube API 클라이언트를 열 수 없습니다. 앱을 닫고 run.bat으로 다시 실행하세요.") from None
