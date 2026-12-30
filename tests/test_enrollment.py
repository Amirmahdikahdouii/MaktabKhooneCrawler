import asyncio
import json
import sqlite3
from pathlib import Path

import httpx
import uvicorn
from test_events import free_port
from test_jobs_api import wait_for_job

from maktabkhoone_downloader.api.app import create_app
from maktabkhoone_downloader.services.errors import (
    COURSE_SLUG_REQUIRED,
    ENROLLMENT_FAILED,
    ENROLLMENT_STILL_DENIED,
)


def one_video_outline(course_id=346, title="دوره تست"):
    return {
        "id": course_id,
        "title": title,
        "chapters": [
            {
                "id": 1,
                "title": "فصل اول",
                "units": [{"id": 201, "title": "ویدیو اول", "type": "lecture"}],
            }
        ],
    }


async def test_outline_403_auto_enrolls_retries_and_records_english_log(
    make_app, fake_site, settings
):
    fake_site.outline = one_video_outline()
    fake_site.enrollment_required_ids = {346}
    fake_site.video_urls = {
        201: {"hq": "https://cdn.maktabkhooneh.org/videos/201/hq.mp4"},
    }
    fake_site.video_files = {"/videos/201/hq.mp4": b"video-201"}
    course_url = "https://maktabkhooneh.org/course/دوره-تست-mk346/"

    app = make_app()
    async with app.router.lifespan_context(app):
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            response = await client.post("/api/jobs", json={"course_url": course_url})
            assert response.status_code == 200, response.text
            finished = await wait_for_job(client, response.json()["id"])

    assert finished["status"] == "completed"
    assert finished["videos"][0]["status"] == "done"
    messages = [line["message"] for line in finished["logs"]]
    assert any("Automatically enrolled" in message for message in messages)
    assert any("«دوره تست»" in message for message in messages)
    enroll_calls = [
        (method, path)
        for method, path in fake_site.calls
        if method == "POST" and path.endswith("/enroll/")
    ]
    assert len(enroll_calls) == 1
    assert "mk346" in enroll_calls[0][1]
    enroll_requests = [
        request
        for request in fake_site.requests
        if request.method == "POST" and request.url.path.endswith("/enroll/")
    ]
    assert enroll_requests[0].headers.get("x-csrftoken") == "csrf-secret"


async def test_outline_403_after_successful_enroll_still_denied_returns_coded_error(
    make_app, fake_site
):
    fake_site.outline = one_video_outline()
    fake_site.enrollment_required_ids = {346}
    fake_site.enroll_grants_access = False
    course_url = "https://maktabkhooneh.org/course/دوره-تست-mk346/"

    app = make_app()
    async with app.router.lifespan_context(app):
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            response = await client.post("/api/jobs", json={"course_url": course_url})

    assert response.status_code == 403
    payload = response.json()
    assert payload["code"] == ENROLLMENT_STILL_DENIED
    assert "still denied" in payload["detail"]
    outline_calls = [
        path for _, path in fake_site.calls if path.endswith("/lms/courses/346/outline/")
    ]
    assert len(outline_calls) == 2


async def test_outline_403_when_enrollment_fails_returns_coded_english_error(
    make_app, fake_site
):
    fake_site.outline = one_video_outline()
    fake_site.enrollment_required_ids = {346}
    fake_site.enroll_status = 500
    course_url = "https://maktabkhooneh.org/course/دوره-تست-mk346/"

    app = make_app()
    async with app.router.lifespan_context(app):
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            response = await client.post("/api/jobs", json={"course_url": course_url})

    assert response.status_code == 403
    payload = response.json()
    assert payload["code"] == ENROLLMENT_FAILED
    assert "Automatic enrollment failed" in payload["detail"]
    enroll_calls = [
        (method, path)
        for method, path in fake_site.calls
        if method == "POST" and path.endswith("/enroll/")
    ]
    assert len(enroll_calls) == 1


async def test_bare_numeric_id_requiring_enrollment_returns_slug_required_without_enroll_call(
    make_app, fake_site
):
    fake_site.outline = one_video_outline()
    fake_site.enrollment_required_ids = {346}

    app = make_app()
    async with app.router.lifespan_context(app):
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            response = await client.post("/api/jobs", json={"course_url": "346"})

    assert response.status_code == 403
    payload = response.json()
    assert payload["code"] == COURSE_SLUG_REQUIRED
    assert "full course URL" in payload["detail"]
    assert not [
        path
        for method, path in fake_site.calls
        if method == "POST" and path.endswith("/enroll/")
    ]


async def test_bare_mk_slug_requiring_enrollment_returns_slug_required_without_enroll_call(
    make_app, fake_site
):
    fake_site.outline = one_video_outline()
    fake_site.enrollment_required_ids = {346}

    app = make_app()
    async with app.router.lifespan_context(app):
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            response = await client.post("/api/jobs", json={"course_url": "mk346"})

    assert response.status_code == 403
    assert response.json()["code"] == COURSE_SLUG_REQUIRED
    assert not [
        path
        for method, path in fake_site.calls
        if method == "POST" and path.endswith("/enroll/")
    ]


async def test_accessible_outline_does_not_call_enrollment(make_app, fake_site):
    fake_site.outline = one_video_outline()
    fake_site.video_urls = {
        201: {"hq": "https://cdn.maktabkhooneh.org/videos/201/hq.mp4"},
    }
    fake_site.video_files = {"/videos/201/hq.mp4": b"video-201"}

    app = make_app()
    async with app.router.lifespan_context(app):
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            response = await client.post(
                "/api/jobs",
                json={"course_url": "https://maktabkhooneh.org/course/دوره-تست-mk346/"},
            )
            assert response.status_code == 200, response.text
            finished = await wait_for_job(client, response.json()["id"])

    assert finished["status"] == "completed"
    assert not [
        path
        for method, path in fake_site.calls
        if method == "POST" and path.endswith("/enroll/")
    ]
    assert not any("Automatically enrolled" in line["message"] for line in finished["logs"])


async def test_video_url_403_auto_enrolls_retries_and_completes_video(make_app, fake_site):
    fake_site.outline = one_video_outline()
    fake_site.unit_course_ids = {201: 346}
    fake_site.video_url_forbidden_ids = {201}
    fake_site.video_urls = {
        201: {"hq": "https://cdn.maktabkhooneh.org/videos/201/hq.mp4"},
    }
    fake_site.video_files = {"/videos/201/hq.mp4": b"video-201"}

    app = make_app()
    async with app.router.lifespan_context(app):
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            response = await client.post(
                "/api/jobs",
                json={"course_url": "https://maktabkhooneh.org/course/دوره-تست-mk346/"},
            )
            assert response.status_code == 200, response.text
            finished = await wait_for_job(client, response.json()["id"])

    assert finished["status"] == "completed"
    assert finished["videos"][0]["status"] == "done"
    assert any("Automatically enrolled" in line["message"] for line in finished["logs"])
    video_url_calls = [
        path for _, path in fake_site.calls if path.endswith("/lms/units/201/video_url/")
    ]
    assert len(video_url_calls) == 2
    enroll_calls = [
        path
        for method, path in fake_site.calls
        if method == "POST" and path.endswith("/enroll/")
    ]
    assert len(enroll_calls) == 1


async def test_video_url_403_when_enrollment_fails_records_coded_video_and_english_log(
    make_app, fake_site
):
    fake_site.outline = one_video_outline()
    fake_site.unit_course_ids = {201: 346}
    fake_site.video_url_forbidden_ids = {201}
    fake_site.enroll_status = 500

    app = make_app()
    async with app.router.lifespan_context(app):
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            response = await client.post(
                "/api/jobs",
                json={"course_url": "https://maktabkhooneh.org/course/دوره-تست-mk346/"},
            )
            assert response.status_code == 200, response.text
            finished = await wait_for_job(client, response.json()["id"])

    assert finished["status"] == "failed"
    video = finished["videos"][0]
    assert video["status"] == "failed"
    assert video["error_code"] == ENROLLMENT_FAILED
    assert "Automatic enrollment failed" in video["error"]
    messages = [line["message"] for line in finished["logs"]]
    assert any("Automatic enrollment failed" in message for message in messages)


async def test_chapters_fallback_403_auto_enrolls_and_retries(make_app, fake_site):
    fake_site.outline = one_video_outline()
    fake_site.outline_statuses = {346: 404}
    fake_site.chapters_status = 200
    fake_site.enrollment_required_ids = {346}
    fake_site.video_urls = {
        201: {"hq": "https://cdn.maktabkhooneh.org/videos/201/hq.mp4"},
    }
    fake_site.video_files = {"/videos/201/hq.mp4": b"video-201"}

    app = make_app()
    async with app.router.lifespan_context(app):
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            response = await client.post(
                "/api/jobs",
                json={"course_url": "https://maktabkhooneh.org/course/دوره-تست-mk346/"},
            )
            assert response.status_code == 200, response.text
            finished = await wait_for_job(client, response.json()["id"])

    assert finished["status"] == "completed"
    assert any("Automatically enrolled" in line["message"] for line in finished["logs"])
    chapters_calls = [path for _, path in fake_site.calls if path.endswith("/chapters/")]
    assert len(chapters_calls) == 2


async def test_existing_database_without_error_code_column_is_migrated(
    make_app, fake_site, settings
):
    first_app = make_app()
    async with first_app.router.lifespan_context(first_app):
        pass
    db_path = Path(settings.database_url.split("///", 1)[1])
    with sqlite3.connect(db_path) as connection:
        connection.execute("ALTER TABLE videos DROP COLUMN error_code")
        connection.commit()

    fake_site.outline = one_video_outline()
    fake_site.unit_course_ids = {201: 346}
    fake_site.video_url_forbidden_ids = {201}
    fake_site.enroll_status = 500
    app = make_app()
    async with app.router.lifespan_context(app):
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            response = await client.post(
                "/api/jobs",
                json={"course_url": "https://maktabkhooneh.org/course/دوره-تست-mk346/"},
            )
            finished = await wait_for_job(client, response.json()["id"])

    assert finished["videos"][0]["error_code"] == ENROLLMENT_FAILED


class GateVideoUrlTransport(httpx.AsyncBaseTransport):
    def __init__(self, fake_site, started: asyncio.Event, gate: asyncio.Event):
        self.fake_site = fake_site
        self.started = started
        self.gate = gate

    async def handle_async_request(self, request: httpx.Request) -> httpx.Response:
        if request.method == "POST":
            await request.aread()
        if (
            request.url.path == "/api/v1/lms/units/201/video_url/"
            and not self.started.is_set()
        ):
            self.started.set()
            await self.gate.wait()
        return self.fake_site.handler(request)


async def test_mid_job_enrollment_failure_emits_alert_event(
    settings, fake_site
):
    fake_site.outline = one_video_outline()
    fake_site.unit_course_ids = {201: 346}
    fake_site.video_url_forbidden_ids = {201}
    fake_site.enroll_status = 500
    started = asyncio.Event()
    gate = asyncio.Event()
    transport = GateVideoUrlTransport(fake_site, started, gate)
    app = create_app(settings, upstream_transport=transport)
    port = free_port()
    config = uvicorn.Config(app, host="127.0.0.1", port=port, lifespan="off", log_level="error")
    server = uvicorn.Server(config)
    server_task = asyncio.create_task(server.serve())
    try:
        while not server.started:
            await asyncio.sleep(0.01)
        async with app.router.lifespan_context(app):
            base = f"http://127.0.0.1:{port}"
            async with httpx.AsyncClient(base_url=base) as client:
                response = await client.post(
                    "/api/jobs",
                    json={"course_url": "https://maktabkhooneh.org/course/دوره-تست-mk346/"},
                )
                job_id = response.json()["id"]
                await asyncio.wait_for(started.wait(), timeout=3)
                alert = None
                async with asyncio.timeout(5):
                    async with client.stream("GET", f"/api/jobs/{job_id}/events") as stream:
                        event_name = None
                        async for line in stream.aiter_lines():
                            if line.startswith("event:"):
                                event_name = line.split(":", 1)[1].strip()
                            elif line.startswith("data:") and event_name:
                                data = json.loads(line.split(":", 1)[1].strip())
                                if event_name == "snapshot":
                                    gate.set()
                                if event_name == "alert":
                                    alert = data
                                    break
        assert alert is not None
        assert alert["code"] == ENROLLMENT_FAILED
        assert "Automatic enrollment failed" in alert["message"]
    finally:
        server.should_exit = True
        await server_task
