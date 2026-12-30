"""HTTP client for the maktabkhooneh.org JSON APIs."""

from __future__ import annotations

import re
from typing import Any
from urllib.parse import quote

import httpx

from maktabkhoone_downloader.services.auth import API_BASE, SITE_BASE, AuthService
from maktabkhoone_downloader.services.errors import (
    CourseNotFoundError,
    CourseSlugRequiredError,
    EnrollmentError,
    EnrollmentStillDeniedError,
    ExtractionError,
    StreamError,
)
from maktabkhoone_downloader.services.models import CourseRef, StreamInfo
from maktabkhoone_downloader.services.user_agents import UserAgentRotator

QUALITY_KEYS = ("hhq", "1080p", "1080", "hq", "lq")


class MaktabKhooneClient:
    """Fetches courses and video streams using the site's HTTP endpoints."""

    def __init__(
        self,
        http: httpx.AsyncClient,
        auth: AuthService,
        user_agents: UserAgentRotator,
    ) -> None:
        self.http = http
        self.auth = auth
        self.user_agents = user_agents

    def _headers(self, *, accept: str = "application/json, text/plain, */*") -> dict[str, str]:
        return {
            "User-Agent": self.user_agents.next(),
            "Accept": accept,
            "Accept-Language": "fa-IR,fa;q=0.9,en-US;q=0.8,en;q=0.7",
            "X-Requested-With": "XMLHttpRequest",
            "Origin": SITE_BASE,
            "Referer": f"{SITE_BASE}/",
        }

    async def _get(self, url: str, *, accept: str | None = None) -> httpx.Response:
        session = await self.auth.get_session()
        resp: httpx.Response | None = None
        for attempt in range(2):
            headers = self._headers(**({"accept": accept} if accept else {}))
            try:
                resp = await self.http.get(url, headers=headers)
            except httpx.HTTPError as exc:
                raise ExtractionError(f"Could not reach maktabkhooneh.org: {exc}") from exc
            if resp.status_code == 401 and attempt == 0:
                session = await self.auth.refresh(rejected_token=session)
                continue
            break
        assert resp is not None
        if resp.status_code == 401:
            raise ExtractionError("Session was rejected after logging in again")
        return resp

    async def enroll_course(self, ref: CourseRef) -> None:
        """Enroll the logged-in account in a course via its slug endpoint."""
        slug_pattern = rf".+-mk{ref.slug_id}$"
        if not ref.course_slug or not re.match(
            slug_pattern, ref.course_slug, flags=re.IGNORECASE
        ):
            raise CourseSlugRequiredError(
                "Automatic enrollment requires the full course URL; paste the course page link "
                "instead of only the numeric course id"
            )
        slug = quote(ref.course_slug, safe="")
        url = f"{API_BASE}/courses/{slug}/enroll/"
        session = await self.auth.get_session()
        for attempt in range(2):
            token = self.http.cookies.get("csrftoken") or ""
            headers = self._headers()
            headers["X-CSRFToken"] = token
            headers["Referer"] = f"{SITE_BASE}/"
            try:
                response = await self.http.post(url, headers=headers)
            except httpx.HTTPError as exc:
                raise EnrollmentError(
                    f"Automatic enrollment failed for course {ref.slug_id}: {exc}"
                ) from exc
            if response.status_code == 401 and attempt == 0:
                session = await self.auth.refresh(rejected_token=session)
                continue
            if 200 <= response.status_code < 300:
                return
            raise EnrollmentError(
                f"Automatic enrollment failed for course {ref.slug_id} "
                f"(status {response.status_code})"
            )
        raise EnrollmentError(f"Automatic enrollment failed for course {ref.slug_id}")

    async def _enroll_and_retry_get(
        self,
        url: str,
        ref: CourseRef,
        denied_message: str,
    ) -> httpx.Response:
        await self.enroll_course(ref)
        response = await self._get(url)
        if response.status_code == 403:
            raise EnrollmentStillDeniedError(denied_message)
        return response

    async def fetch_course(self, ref: CourseRef) -> tuple[dict[str, Any], bool]:
        """Fetch the course outline, auto-enrolling on 403, and return payload + flag."""
        data: dict[str, Any] | None = None
        enrolled = False
        denied_message = (
            f"Automatic enrollment succeeded for course {ref.slug_id}, "
            "but access is still denied"
        )
        outline_url = f"{API_BASE}/lms/courses/{ref.slug_id}/outline/"
        response = await self._get(outline_url)
        if response.status_code == 403:
            enrolled = True
            response = await self._enroll_and_retry_get(
                outline_url,
                ref,
                denied_message,
            )
        if response.status_code == 200:
            try:
                parsed = response.json()
            except ValueError as exc:
                raise ExtractionError("Course response was not valid JSON") from exc
            data = _normalize_outline(parsed)
        if data is None and ref.course_slug:
            slug = quote(ref.course_slug, safe="")
            fallback_url = f"{API_BASE}/courses/{slug}/chapters/"
            fallback = await self._get(fallback_url)
            if fallback.status_code == 403:
                if enrolled:
                    raise EnrollmentStillDeniedError(denied_message)
                enrolled = True
                fallback = await self._enroll_and_retry_get(
                    fallback_url,
                    ref,
                    denied_message,
                )
            if fallback.status_code == 200:
                try:
                    parsed = fallback.json()
                except ValueError as exc:
                    raise ExtractionError("Course response was not valid JSON") from exc
                data = _normalize_outline(parsed)
        if data is None:
            raise CourseNotFoundError(f"Course {ref.slug_id} was not found")

        data.setdefault("id", ref.slug_id)
        if not data.get("title"):
            data["title"] = await self._fetch_title(ref)
        if not isinstance(data.get("chapters"), list):
            raise ExtractionError("Course response has an unexpected shape")
        return data, enrolled

    async def _fetch_title(self, ref: CourseRef) -> str:
        if ref.course_slug:
            slug = quote(ref.course_slug, safe="")
            response = await self._get(f"{API_BASE}/courses/{slug}/")
            if response.status_code == 200:
                try:
                    data = response.json()
                except ValueError:
                    data = None
                if isinstance(data, dict):
                    if isinstance(data.get("title"), str) and data["title"].strip():
                        return data["title"].strip()
                    details = data.get("courseDetails")
                    if isinstance(details, dict) and isinstance(details.get("title"), str):
                        return details["title"].strip()
        if ref.course_slug:
            return ref.course_slug.removesuffix(f"-mk{ref.slug_id}").strip() or (
                f"course-{ref.slug_id}"
            )
        return f"course-{ref.slug_id}"

    async def fetch_video_url(
        self,
        unit_id: int,
        *,
        course_ref: CourseRef | None = None,
    ) -> StreamInfo:
        """Resolve the best direct MP4 URL, falling back to a DASH/HLS manifest."""
        video_url_endpoint = f"{API_BASE}/lms/units/{unit_id}/video_url/"
        response = await self._get(video_url_endpoint)
        enrolled = False
        if response.status_code == 403 and course_ref is not None:
            enrolled = True
            response = await self._enroll_and_retry_get(
                video_url_endpoint,
                course_ref,
                f"Automatic enrollment succeeded for course {course_ref.slug_id}, "
                f"but access to unit {unit_id} is still denied",
            )
        if response.status_code in (403, 404, 410):
            raise StreamError(
                f"Could not resolve video stream for unit {unit_id} (status {response.status_code})"
            )
        if response.status_code != 200:
            raise StreamError(
                f"Could not resolve video stream for unit {unit_id} (status {response.status_code})"
            )
        try:
            data = response.json()
        except ValueError as exc:
            raise StreamError("Stream response was not valid JSON") from exc
        urls = _pick_mp4_candidates(data)
        if urls:
            return StreamInfo(
                kind="file",
                url=urls[0],
                fallback_urls=tuple(urls[1:]),
                enrolled=enrolled,
            )
        hls_url = _pick_hls(data)
        if hls_url:
            return StreamInfo(kind="hls", url=hls_url, enrolled=enrolled)

        manifest = await self._get(
            f"{API_BASE}/lms/units/{unit_id}/dash-manifest/",
            accept="*/*",
        )
        if manifest.status_code == 200 and manifest.text.strip():
            text = manifest.text.strip()
            manifest_url = f"{API_BASE}/lms/units/{unit_id}/dash-manifest/"
            if "#EXTM3U" in text:
                return StreamInfo(kind="hls", url=manifest_url, enrolled=enrolled)
            if "<MPD" in text or "<mpd" in text:
                return StreamInfo(kind="dash", url=manifest_url, enrolled=enrolled)
        raise StreamError(f"No stream link returned for unit {unit_id}")


def _normalize_outline(payload: Any) -> dict[str, Any] | None:
    if isinstance(payload, list):
        return {"chapters": payload}
    if not isinstance(payload, dict):
        return None
    if "chapters" in payload or "units" in payload:
        return dict(payload)
    course = payload.get("course")
    if isinstance(course, dict):
        merged = dict(payload)
        merged.update({k: v for k, v in course.items() if k not in merged})
        return merged
    if "data" in payload and isinstance(payload["data"], (dict, list)):
        return _normalize_outline(payload["data"])
    return None


KEY_QUALITY_SCORES = {
    "hhq": 1080,
    "1080p": 1080,
    "1080": 1080,
    "hq": 720,
    "720p": 720,
    "lq": 480,
    "480p": 480,
}


def _is_manifest_url(url: str) -> bool:
    path = url.split("?", 1)[0].lower()
    return path.endswith(".m3u8") or path.endswith(".mpd")


def _quality_score(node: dict[str, Any], key: str = "", url: str = "") -> int:
    resolution = node.get("resolution")
    if isinstance(resolution, (int, float)) and not isinstance(resolution, bool):
        return int(resolution)
    quality = node.get("quality")
    if isinstance(quality, str):
        digits = "".join(ch for ch in quality if ch.isdigit())
        if digits:
            return int(digits)
    lower_key = key.lower()
    if lower_key in KEY_QUALITY_SCORES:
        return KEY_QUALITY_SCORES[lower_key]
    lower_url = url.lower()
    for candidate, score in KEY_QUALITY_SCORES.items():
        if candidate in lower_url:
            return score
    return 0


def _pick_mp4_candidates(payload: Any) -> list[str]:
    found: list[tuple[int, int, str]] = []
    seen: set[str] = set()
    order = 0
    direct_keys = (
        "download_url",
        "video_url",
        "url",
        "link",
        "src",
        "file",
        "mp4",
        "hhq",
        "hq",
        "lq",
    )

    def consider(url: str, score: int) -> None:
        nonlocal order
        if not url.startswith("http") or _is_manifest_url(url) or url in seen:
            return
        seen.add(url)
        found.append((score, order, url))
        order += 1

    def walk(node: Any) -> None:
        if isinstance(node, dict):
            for key, value in node.items():
                lower = str(key).lower()
                if isinstance(value, str) and value.startswith("http"):
                    if lower in direct_keys or "mp4" in value.lower():
                        consider(value, _quality_score(node, lower, value))
                elif isinstance(value, (dict, list)):
                    walk(value)
        elif isinstance(node, list):
            for item in node:
                walk(item)

    walk(payload)
    found.sort(key=lambda item: (-item[0], item[1]))
    return [url for _, _, url in found]


def _pick_hls(payload: Any) -> str | None:
    master: str | None = None
    best_url: str | None = None
    best_score = -1

    def walk(node: Any) -> None:
        nonlocal master, best_url, best_score
        if isinstance(node, dict):
            for key, value in node.items():
                lower = str(key).lower()
                if isinstance(value, str) and ".m3u8" in value.lower().split("?")[0]:
                    if lower == "master_url":
                        master = master or value
                    score = _quality_score(node, lower, value)
                    if score > best_score:
                        best_score = score
                        best_url = value
                elif isinstance(value, (dict, list)):
                    walk(value)
        elif isinstance(node, list):
            for item in node:
                walk(item)

    walk(payload)
    return master or best_url
