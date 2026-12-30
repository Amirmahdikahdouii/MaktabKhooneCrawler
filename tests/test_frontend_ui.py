from __future__ import annotations

import json
import os
import socket
import subprocess
import time
from pathlib import Path

import pytest
from playwright.sync_api import Browser, Page, sync_playwright
from test_events import free_port

ROOT = Path(__file__).resolve().parents[1]


def chromium_executable() -> str | None:
    configured = os.environ.get("PLAYWRIGHT_CHROMIUM_EXECUTABLE")
    if configured:
        return configured
    cache = Path.home() / ".cache" / "ms-playwright"
    candidates = sorted(cache.glob("chromium-*/chrome-linux64/chrome"))
    return str(candidates[-1]) if candidates else None


@pytest.fixture(scope="session")
def vite_url() -> str:
    port = free_port()
    proc = subprocess.Popen(
        [
            "npm",
            "run",
            "dev",
            "--",
            "--host",
            "127.0.0.1",
            "--port",
            str(port),
        ],
        cwd=ROOT / "frontend",
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    deadline = time.time() + 30
    while time.time() < deadline:
        try:
            with socket.create_connection(("127.0.0.1", port), timeout=0.5):
                break
        except OSError:
            time.sleep(0.1)
    else:
        proc.terminate()
        raise RuntimeError("Vite dev server did not start")
    try:
        yield f"http://127.0.0.1:{port}"
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()


@pytest.fixture(scope="module")
def browser() -> Browser:
    with sync_playwright() as playwright:
        try:
            instance = playwright.chromium.launch(headless=True)
        except Exception:
            executable = chromium_executable()
            if not executable:
                pytest.skip("Chromium is not installed for Playwright")
            instance = playwright.chromium.launch(
                headless=True,
                executable_path=executable,
            )
        try:
            yield instance
        finally:
            instance.close()


def make_job(**overrides) -> dict:
    job = {
        "id": "job-1",
        "course_id": 346,
        "course_title": "دوره تست",
        "course_url": "https://maktabkhooneh.org/course/دوره-تست-mk346/",
        "output_dir": "/tmp/out",
        "status": "completed",
        "force": False,
        "error": None,
        "total_videos": 1,
        "downloaded_videos": 0,
        "skipped_videos": 0,
        "failed_videos": 0,
        "canceled_videos": 0,
        "downloading_videos": 0,
        "pending_videos": 1,
        "completed_videos": 0,
        "progress": 0,
        "downloaded_bytes": 0,
        "total_bytes": None,
        "speed_bps": None,
        "created_at": "2026-12-30T00:00:00Z",
        "started_at": None,
        "finished_at": None,
        "updated_at": "2026-12-30T00:00:00Z",
        "videos": [],
        "logs": [],
    }
    job.update(overrides)
    return job


def stub_api(
    page: Page,
    *,
    create_status: int = 200,
    create_body: dict | None = None,
    jobs: list[dict] | None = None,
    detail: dict | None = None,
    details: dict[str, dict] | None = None,
    events_body: str = "",
):
    jobs_body = detail or create_body or make_job()

    def handler(route):
        request = route.request
        if request.method == "GET" and request.url.endswith("/api/jobs"):
            route.fulfill(json={"jobs": jobs if jobs is not None else []})
            return
        if request.method == "POST" and request.url.endswith("/api/jobs/extract"):
            route.fulfill(status=create_status, json=create_body or jobs_body)
            return
        if "/api/jobs/" in request.url and request.url.endswith("/events"):
            route.fulfill(
                status=200,
                headers={"content-type": "text/event-stream"},
                body=events_body,
            )
            return
        if request.method == "GET" and "/api/jobs/" in request.url:
            job_id = request.url.split("?", 1)[0].rstrip("/").split("/")[-1]
            route.fulfill(json=(details or {}).get(job_id, jobs_body))
            return
        route.continue_()

    page.route("**/api/**", handler)


def test_job_creation_enrollment_error_shows_persian_toast(browser, vite_url):
    page = browser.new_page()
    stub_api(
        page,
        create_status=403,
        create_body={
            "detail": "Automatic enrollment failed for course 346 (status 500)",
            "code": "enrollment_failed",
        },
    )
    page.goto(vite_url)
    page.wait_for_load_state("networkidle")
    page.fill("#course-url", "https://maktabkhooneh.org/course/دوره-تست-mk346/")
    page.get_by_role("button", name="استخراج ویدیوها").click()
    alert = page.get_by_role("alert")
    alert.wait_for(timeout=5000)
    text = alert.inner_text()
    assert "ثبت‌نام خودکار" in text
    assert "Automatic enrollment failed" not in text
    page.close()


def test_failed_video_row_is_persian_while_log_stays_english(browser, vite_url):
    page = browser.new_page()
    english_error = "Automatic enrollment failed for course 346 (status 500)"
    detail = make_job(
        status="failed",
        failed_videos=1,
        completed_videos=0,
        total_videos=1,
        progress=0,
        videos=[
            {
                "id": 1,
                "job_id": "job-1",
                "position": 0,
                "unit_id": 201,
                "chapter_title": "فصل اول",
                "chapter_order": 0,
                "lesson_title": "ویدیو اول",
                "lesson_order": 0,
                "duration_seconds": 60,
                "output_path": "/tmp/out/video.mp4",
                "status": "failed",
                "progress": 0,
                "downloaded_bytes": 0,
                "total_bytes": None,
                "speed_bps": None,
                "error": english_error,
                "error_code": "enrollment_failed",
                "created_at": "2026-12-30T00:00:00Z",
                "updated_at": "2026-12-30T00:00:00Z",
            }
        ],
        logs=[
            {
                "id": 1,
                "job_id": "job-1",
                "ts": "2026-12-30T00:00:00Z",
                "level": "error",
                "message": f"Failed «ویدیو اول»: {english_error}",
                "unit_id": 201,
            }
        ],
    )
    stub_api(page, jobs=[detail], detail=detail)
    page.goto(vite_url)
    page.wait_for_load_state("networkidle")
    assert page.get_by_text("ثبت‌نام خودکار").first.is_visible()
    assert page.get_by_text(f"Failed «ویدیو اول»: {english_error}").is_visible()
    page.close()


def test_slug_required_error_shows_persian_guidance_to_hint(browser, vite_url):
    page = browser.new_page()
    stub_api(
        page,
        create_status=403,
        create_body={
            "detail": "Automatic enrollment requires the full course URL",
            "code": "course_slug_required",
        },
    )
    page.goto(vite_url)
    page.wait_for_load_state("networkidle")
    page.fill("#course-url", "346")
    page.get_by_role("button", name="استخراج ویدیوها").click()
    alert = page.get_by_role("alert")
    alert.wait_for(timeout=5000)
    text = alert.inner_text()
    assert "لینک کامل" in text
    assert "آیکون راهنما" in text
    page.close()


def test_help_icon_opens_link_guide_popover_with_motion_and_closes(browser, vite_url):
    page = browser.new_page()
    stub_api(page)
    page.goto(vite_url)
    page.wait_for_load_state("networkidle")
    trigger = page.get_by_role("button", name="راهنمای کپی لینک دوره")
    trigger.click()
    popover = page.get_by_role("dialog", name="راهنمای کپی لینک دوره")
    popover.wait_for(timeout=5000)
    text = popover.inner_text()
    assert "نوار آدرس" in text
    assert "https://maktabkhooneh.org/course/" in text
    video = popover.locator("video")
    assert video.get_attribute("src") == "/guides/copy-course-link.mp4"
    assert video.evaluate("el => el.muted && el.autoplay && el.loop")
    metadata = video.evaluate(
        """el => new Promise((resolve) => {
            const done = () => resolve({
                width: el.videoWidth,
                height: el.videoHeight,
                duration: el.duration
            });
            if (el.readyState >= 1) return done();
            el.addEventListener('loadedmetadata', done, {once: true});
            el.addEventListener('error', () => resolve(null), {once: true});
            setTimeout(() => resolve(null), 5000);
        })"""
    )
    assert metadata is not None
    assert metadata["width"] == 1280
    assert metadata["height"] == 720
    assert 10 <= metadata["duration"] <= 15
    replay = popover.get_by_role("button", name="پخش دوباره")
    assert replay.is_visible()
    video.evaluate("el => { el.pause(); el.currentTime = 5; }")
    replay.click()
    replayed = video.evaluate(
        """el => new Promise((resolve) => {
            requestAnimationFrame(() => requestAnimationFrame(() => resolve({
                currentTime: el.currentTime,
                paused: el.paused
            })));
        })"""
    )
    assert replayed["currentTime"] < 2
    assert replayed["paused"] is False
    assert trigger.get_attribute("aria-expanded") == "true"
    page.keyboard.press("Escape")
    popover.wait_for(state="hidden", timeout=3000)
    trigger.click()
    popover.wait_for(timeout=3000)
    page.locator("h1").click()
    popover.wait_for(state="hidden", timeout=3000)
    page.close()


def test_unknown_error_code_falls_back_to_server_detail(browser, vite_url):
    page = browser.new_page()
    stub_api(
        page,
        create_status=400,
        create_body={
            "detail": "Some upstream detail",
            "code": "mystery_code",
        },
    )
    page.goto(vite_url)
    page.wait_for_load_state("networkidle")
    page.fill("#course-url", "https://maktabkhooneh.org/course/دوره-تست-mk346/")
    page.get_by_role("button", name="استخراج ویدیوها").click()
    alert = page.get_by_role("alert")
    alert.wait_for(timeout=5000)
    assert alert.inner_text() == "Some upstream detail"
    page.close()


def test_course_access_denied_code_shows_persian_toast(browser, vite_url):
    page = browser.new_page()
    stub_api(
        page,
        create_status=403,
        create_body={
            "detail": "Your account does not have access to this course",
            "code": "course_access_denied",
        },
    )
    page.goto(vite_url)
    page.wait_for_load_state("networkidle")
    page.fill("#course-url", "https://maktabkhooneh.org/course/دوره-تست-mk346/")
    page.get_by_role("button", name="استخراج ویدیوها").click()
    alert = page.get_by_role("alert")
    alert.wait_for(timeout=5000)
    text = alert.inner_text()
    assert "دسترسی ندارد" in text
    assert "Your account" not in text
    page.close()


def test_mid_job_enrollment_alert_event_shows_persian_toast(browser, vite_url):
    page = browser.new_page()
    alert_data = {
        "code": "enrollment_failed",
        "message": "Automatic enrollment failed for course 346 (status 500)",
    }
    events_body = f"event: alert\ndata: {json.dumps(alert_data)}\n\n"
    detail = make_job(status="running")
    stub_api(page, create_body=detail, detail=detail, events_body=events_body)
    page.goto(vite_url)
    page.wait_for_load_state("networkidle")
    page.fill("#course-url", "https://maktabkhooneh.org/course/دوره-تست-mk346/")
    page.get_by_role("button", name="استخراج ویدیوها").click()
    alert = page.get_by_role("alert")
    alert.wait_for(timeout=5000)
    text = alert.inner_text()
    assert "ثبت‌نام خودکار" in text
    assert "Automatic enrollment failed" not in text
    page.close()


def test_background_job_alert_event_shows_toast_after_selecting_other_job(
    browser, vite_url
):
    page = browser.new_page()
    page.add_init_script(
        """
        class FakeEventSource {
          constructor(url) {
            this.url = url;
            this.listeners = {};
            this.closed = false;
            FakeEventSource.instances.push(this);
          }
          addEventListener(type, callback) {
            (this.listeners[type] ||= []).push(callback);
          }
          emit(type, data) {
            for (const callback of this.listeners[type] || []) {
              callback({ data: JSON.stringify(data) });
            }
          }
          close() {
            this.closed = true;
          }
        }
        FakeEventSource.instances = [];
        window.EventSource = FakeEventSource;
        window.FakeEventSource = FakeEventSource;
        """
    )
    running_job = make_job(
        id="job-a",
        course_title="دوره در حال دانلود",
        status="running",
        total_videos=1,
        pending_videos=1,
    )
    completed_job = make_job(
        id="job-b",
        course_title="دوره تمام شده",
        status="completed",
        total_videos=1,
        completed_videos=1,
        pending_videos=0,
        progress=100,
    )
    stub_api(
        page,
        jobs=[running_job, completed_job],
        details={"job-a": running_job, "job-b": completed_job},
    )
    page.goto(vite_url)
    page.wait_for_load_state("networkidle")
    page.locator("button", has_text="دوره تمام شده").click()
    page.locator("h2", has_text="دوره تمام شده").wait_for(timeout=3000)
    page.evaluate(
        """() => {
          const source = window.FakeEventSource.instances.find((item) =>
            item.url.endsWith("/job-a/events")
          );
          source.emit("alert", {
            code: "enrollment_failed",
            message: "Automatic enrollment failed for course 346 (status 500)"
          });
        }"""
    )
    alert = page.get_by_role("alert")
    alert.wait_for(timeout=3000)
    text = alert.inner_text()
    assert "ثبت‌نام خودکار" in text
    assert "Automatic enrollment failed" not in text
    page.close()
