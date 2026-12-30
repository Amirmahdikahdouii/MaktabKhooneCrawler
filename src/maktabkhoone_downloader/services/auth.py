"""Login and cached session (cookies) lifecycle for maktabkhooneh.org."""

from __future__ import annotations

import asyncio
import json
import logging
import os
from pathlib import Path
from typing import Any, Protocol

import httpx

from maktabkhoone_downloader.config import Settings
from maktabkhoone_downloader.services.errors import AuthError, CaptchaError
from maktabkhoone_downloader.services.user_agents import UserAgentRotator

logger = logging.getLogger(__name__)

SITE_BASE = "https://maktabkhooneh.org"
API_BASE = f"{SITE_BASE}/api/v1"
CAPTCHA_PLACEHOLDER = "recaptcha-token"
CAPTCHA_WORDS = (
    "captcha",
    "recaptcha",
    "robot",
    "rate-limited",
    "rate limited",
    "too many",
    "بیش از حد مجاز",
)


class CaptchaSolver(Protocol):
    """Optional hook for solving a CAPTCHA challenge during login."""

    async def solve(self, phase: str) -> str: ...


def _is_captcha_text(*values: Any) -> bool:
    text = " ".join(str(v) for v in values if v).lower()
    return any(word in text for word in CAPTCHA_WORDS)


class SessionStore:
    """Stores session cookies in `.maktabkhoone/session.json` (mode 600)."""

    def __init__(self, path: Path) -> None:
        self.path = path

    def load(self, account: str) -> list[dict[str, str]] | None:
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
        except (FileNotFoundError, OSError, ValueError):
            return None
        if not isinstance(data, dict) or data.get("account") != account:
            return None
        cookies = data.get("cookies")
        if not isinstance(cookies, list) or not cookies:
            return None
        entries: list[dict[str, str]] = []
        for item in cookies:
            if (
                isinstance(item, dict)
                and isinstance(item.get("name"), str)
                and isinstance(item.get("value"), str)
            ):
                entries.append(
                    {
                        "name": item["name"],
                        "value": item["value"],
                        "domain": str(item.get("domain") or ""),
                        "path": str(item.get("path") or "/"),
                    }
                )
        return entries or None

    def save(self, account: str, cookies: httpx.Cookies) -> None:
        entries = [
            {
                "name": cookie.name,
                "value": cookie.value,
                "domain": cookie.domain or "",
                "path": cookie.path or "/",
            }
            for cookie in cookies.jar
        ]
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(
            json.dumps({"account": account, "cookies": entries}, ensure_ascii=False),
            encoding="utf-8",
        )
        try:
            os.chmod(tmp, 0o600)
        except OSError:
            pass
        os.replace(tmp, self.path)

    def clear(self) -> None:
        try:
            self.path.unlink()
        except FileNotFoundError:
            pass


class AuthService:
    """Obtains and caches a session via MaktabKhoone's HTTP login flow."""

    def __init__(
        self,
        settings: Settings,
        http: httpx.AsyncClient,
        user_agents: UserAgentRotator,
        *,
        captcha_solver: CaptchaSolver | None = None,
    ) -> None:
        self.settings = settings
        self.http = http
        self.user_agents = user_agents
        self._captcha_solver = captcha_solver
        self._store = SessionStore(settings.session_file)
        self._authenticated = False
        self._lock = asyncio.Lock()

    def _base_headers(self) -> dict[str, str]:
        return {
            "User-Agent": self.user_agents.next(),
            "Accept": "application/json, text/plain, */*",
            "Accept-Language": "fa-IR,fa;q=0.9,en-US;q=0.8,en;q=0.7",
            "X-Requested-With": "XMLHttpRequest",
            "Origin": SITE_BASE,
            "Referer": f"{SITE_BASE}/signin/",
        }

    def session_fingerprint(self) -> str:
        parts = sorted(f"{cookie.name}={cookie.value}" for cookie in self.http.cookies.jar)
        return "|".join(parts)

    async def get_session(self) -> str:
        if self._authenticated:
            return self.session_fingerprint()
        async with self._lock:
            if self._authenticated:
                return self.session_fingerprint()
            cached = self._store.load(self._account())
            if cached:
                for item in cached:
                    self.http.cookies.set(
                        item["name"],
                        item["value"],
                        domain=item["domain"],
                        path=item["path"],
                    )
                self._authenticated = True
                logger.info("Using cached maktabkhooneh.org session")
                return self.session_fingerprint()
            return await self._login_locked()

    async def refresh(self, rejected_token: str | None = None) -> str:
        """Log in again after the session identified by `rejected_token` was refused."""
        async with self._lock:
            current = self.session_fingerprint()
            if rejected_token and current and current != rejected_token:
                return current
            self._authenticated = False
            self.http.cookies.clear()
            self._store.clear()
            logger.info("Session rejected; logging in again")
            return await self._login_locked()

    def _account(self) -> str:
        return (self.settings.email or "").strip().lower()

    async def _login_locked(self) -> str:
        account = self._account()
        password = self.settings.password or ""
        if not account or not password:
            raise AuthError(
                "Credentials are missing: set MAKTABKHOONE_EMAIL and MAKTABKHOONE_PASSWORD in .env"
            )
        try:
            csrf_resp = await self.http.get(
                f"{API_BASE}/general/csrf/", headers=self._base_headers()
            )
        except httpx.HTTPError as exc:
            raise AuthError(f"Could not reach maktabkhooneh.org login: {exc}") from exc
        if csrf_resp.status_code >= 400:
            raise AuthError(f"Could not obtain login CSRF token ({csrf_resp.status_code})")
        token = self.http.cookies.get("csrftoken")
        if not token:
            try:
                data = csrf_resp.json()
            except ValueError:
                data = {}
            token = data.get("csrftoken") if isinstance(data, dict) else None
        if not isinstance(token, str) or not token:
            raise AuthError("CSRF response did not include a token")

        form_headers = self._base_headers() | {
            "X-CSRFToken": token,
            "Referer": f"{SITE_BASE}/signin/",
        }
        check_fields = {
            "csrfmiddlewaretoken": token,
            "tessera": account,
            "g-recaptcha-response": CAPTCHA_PLACEHOLDER,
        }
        check_resp = await self._post_auth_form(
            "identifier check",
            f"{API_BASE}/auth/check-active-user",
            check_fields,
            form_headers,
        )
        self._raise_for_login_phase(check_resp, "identifier check")
        check_data = _json_or_empty(check_resp)
        if check_data.get("status") != "success":
            message = str(
                check_data.get("message") or _safe_detail(check_resp) or "identifier was rejected"
            )
            self._raise_for_failure_message(message)

        login_fields = {
            "csrfmiddlewaretoken": token,
            "tessera": account,
            "hidden_username": account,
            "password": password,
            "g-recaptcha-response": CAPTCHA_PLACEHOLDER,
        }
        login_resp = await self._post_auth_form(
            "login",
            f"{API_BASE}/auth/login-authentication",
            login_fields,
            form_headers,
        )
        self._raise_for_login_phase(login_resp, "login")
        login_data = _json_or_empty(login_resp)
        if login_data.get("status") != "success":
            message = str(login_data.get("message") or _safe_detail(login_resp) or "login failed")
            self._raise_for_failure_message(message)

        self._authenticated = True
        self._store.save(account, self.http.cookies)
        logger.info("Logged in to maktabkhooneh.org")
        return self.session_fingerprint()

    async def _post_auth_form(
        self,
        phase: str,
        url: str,
        fields: dict[str, str],
        headers: dict[str, str],
    ) -> httpx.Response:
        try:
            resp = await self.http.post(
                url,
                files={k: (None, v) for k, v in fields.items()},
                headers=headers,
            )
        except httpx.HTTPError as exc:
            raise AuthError(f"Could not reach maktabkhooneh.org login: {exc}") from exc
        if not self._is_captcha_response(resp):
            return resp
        if self._captcha_solver is None:
            raise CaptchaError("MaktabKhoone blocked the login attempt with a CAPTCHA/rate limit")
        solved = await self._captcha_solver.solve(phase)
        if not isinstance(solved, str) or not solved:
            raise CaptchaError("CAPTCHA solver did not return a token")
        solved_fields = dict(fields)
        solved_fields["g-recaptcha-response"] = solved
        try:
            return await self.http.post(
                url,
                files={k: (None, v) for k, v in solved_fields.items()},
                headers=headers,
            )
        except httpx.HTTPError as exc:
            raise AuthError(f"Could not reach maktabkhooneh.org login: {exc}") from exc

    @staticmethod
    def _is_captcha_response(resp: httpx.Response) -> bool:
        if resp.status_code == 429:
            return True
        if _is_captcha_text(_safe_detail(resp)):
            return True
        data = _json_or_empty(resp)
        return data.get("status") == "failure" and _is_captcha_text(data.get("message"))

    def _raise_for_login_phase(self, resp: httpx.Response, phase: str) -> None:
        detail = _safe_detail(resp)
        if resp.status_code == 429 or _is_captcha_text(detail):
            raise CaptchaError("MaktabKhoone blocked the login attempt with a CAPTCHA/rate limit")
        if resp.status_code >= 400:
            raise AuthError(f"Login {phase} failed ({resp.status_code}){detail}")

    def _raise_for_failure_message(self, message: str) -> None:
        clean = message[:200]
        if _is_captcha_text(clean):
            raise CaptchaError(
                f"MaktabKhoone blocked the login attempt (CAPTCHA/rate limit): {clean}"
            )
        raise AuthError(f"Login failed: {clean}")


def _json_or_empty(resp: httpx.Response) -> dict[str, Any]:
    try:
        data = resp.json()
    except ValueError:
        return {}
    return data if isinstance(data, dict) else {}


def _safe_detail(resp: httpx.Response) -> str:
    try:
        data = resp.json()
    except ValueError:
        return ""
    if isinstance(data, dict):
        for key in ("detail", "message", "error", "title"):
            value = data.get(key)
            if isinstance(value, str) and value:
                return f": {value[:200]}"
    return ""
