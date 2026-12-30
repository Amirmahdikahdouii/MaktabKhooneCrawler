from __future__ import annotations

import httpx
import pytest
from fastapi import FastAPI

from maktabkhoone_downloader.api.app import create_app
from maktabkhoone_downloader.config import Settings


class FakeSite:
    """A fake maktabkhooneh.org upstream served through httpx.MockTransport."""

    def __init__(self) -> None:
        self.calls: list[tuple[str, str]] = []
        self.login_calls = 0
        self.check_calls = 0
        self.check_response: dict = {"status": "success", "message": "get-pass"}
        self.check_accept_token: str | None = None
        self.login_response: dict = {
            "status": "success",
            "message": "ok",
            "user_id": 1,
        }
        self.login_http_status = 200
        self.outline_status = 200
        self.outline: dict = {
            "id": 346,
            "title": "آموزش برنامه‌نویسی پایتون",
            "chapters": [],
        }
        self.outlines: dict[int, dict] = {}
        self.video_urls: dict[int, dict] = {}
        self.video_files: dict[str, bytes] = {}
        self.fail_downloads: dict[str, int] = {}
        self.require_session = True
        self.session_counter = 0
        self.valid_sessions: set[str] = set()
        self.video_gate: dict[str, bool] = {}
        self.requests: list[httpx.Request] = []

    def expire_sessions(self) -> None:
        self.valid_sessions.clear()

    def reset_calls(self) -> None:
        self.calls.clear()

    def handler(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        path = request.url.path
        self.calls.append((request.method, path))
        if path == "/api/v1/general/csrf/":
            return httpx.Response(
                201,
                json={"csrftoken": "csrf-secret"},
                headers=[("set-cookie", "csrftoken=csrf-secret; Path=/")],
            )
        if path == "/api/v1/auth/check-active-user":
            self.check_calls += 1
            body = request.content.decode("utf-8", errors="replace")
            if "g-recaptcha-response" not in body:
                return httpx.Response(400, json={"detail": "captcha missing"})
            if self.check_accept_token and self.check_accept_token in body:
                return httpx.Response(200, json={"status": "success", "message": "get-pass"})
            return httpx.Response(200, json=self.check_response)
        if path == "/api/v1/auth/login-authentication":
            self.login_calls += 1
            if self.login_http_status != 200:
                return httpx.Response(self.login_http_status, json={"detail": "nope"})
            self.session_counter += 1
            session_id = f"session-{self.session_counter}"
            self.valid_sessions.add(session_id)
            return httpx.Response(
                200,
                json=self.login_response,
                headers={
                    "set-cookie": f"sessionid={session_id}; Path=/; HttpOnly",
                },
            )
        if path.startswith("/videos/") or path.startswith("/cdn/"):
            status = self.fail_downloads.get(path)
            if status:
                return httpx.Response(status, text="failed")
            payload = self.video_files.get(path, b"video-bytes")
            range_header = request.headers.get("range")
            if range_header and range_header.startswith("bytes="):
                start = int(range_header.split("=")[1].split("-")[0])
                chunk = payload[start:]
                return httpx.Response(
                    206,
                    content=chunk,
                    headers={
                        "content-range": f"bytes {start}-{len(payload) - 1}/{len(payload)}",
                        "content-length": str(len(chunk)),
                    },
                )
            return httpx.Response(
                200,
                content=payload,
                headers={"content-length": str(len(payload))},
            )
        if self.require_session:
            cookie = request.headers.get("cookie", "")
            session = ""
            for part in cookie.split(";"):
                name, _, value = part.strip().partition("=")
                if name == "sessionid":
                    session = value
                    break
            if not session or session not in self.valid_sessions:
                return httpx.Response(
                    401,
                    json={"detail": "Authentication credentials were not provided."},
                )
        if path.endswith("/outline/") or path.endswith("/chapters/"):
            if self.outline_status != 200:
                return httpx.Response(self.outline_status, json={"detail": "err"})
            payload = self.outline
            if path.endswith("/outline/"):
                parts = path.split("/")
                slug_id = int(parts[parts.index("courses") + 1])
                payload = self.outlines.get(slug_id, self.outline)
            return httpx.Response(200, json=payload)
        if path.startswith("/api/v1/courses/") and path.endswith("/"):
            payload = self.outline
            parts = [part for part in path.split("/") if part]
            slug = parts[2] if len(parts) > 2 else ""
            for candidate in self.outlines.values():
                if slug == f"course-{candidate.get('id')}":
                    payload = candidate
                    break
            return httpx.Response(
                200,
                json={
                    "id": payload.get("id", 346),
                    "title": payload.get("title", "Course"),
                    "slug_id": payload.get("id", 346),
                },
            )
        if "/video_url/" in path:
            unit_id = int(path.split("/units/")[1].split("/")[0])
            return httpx.Response(200, json=self.video_urls[unit_id])
        if "/dash-manifest/" in path:
            return httpx.Response(200, text="#EXTM3U\n#EXT-X-ENDLIST\n")
        if path.startswith("/videos/") or path.startswith("/cdn/"):
            status = self.fail_downloads.get(path)
            if status:
                return httpx.Response(status, text="failed")
            payload = self.video_files.get(path, b"video-bytes")
            range_header = request.headers.get("range")
            if range_header and range_header.startswith("bytes="):
                start = int(range_header.split("=")[1].split("-")[0])
                chunk = payload[start:]
                return httpx.Response(
                    206,
                    content=chunk,
                    headers={
                        "content-range": f"bytes {start}-{len(payload) - 1}/{len(payload)}",
                        "content-length": str(len(chunk)),
                    },
                )
            return httpx.Response(
                200,
                content=payload,
                headers={"content-length": str(len(payload))},
            )
        return httpx.Response(404, json={"detail": "not found"})


@pytest.fixture
def fake_site() -> FakeSite:
    return FakeSite()


@pytest.fixture
def settings(tmp_path, fake_site) -> Settings:
    return Settings(
        _env_file=None,
        email="user@example.com",
        password="secret",
        out_dir=tmp_path / "downloads",
        state_dir=tmp_path / "state",
        database_url=f"sqlite+aiosqlite:///{tmp_path / 'test.db'}",
        frontend_dist=tmp_path / "missing-dist",
    )


@pytest.fixture
def make_app(settings, fake_site):
    def build() -> FastAPI:
        return create_app(settings, upstream_transport=httpx.MockTransport(fake_site.handler))

    return build
