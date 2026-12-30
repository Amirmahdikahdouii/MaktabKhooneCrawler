import asyncio

import httpx
import pytest
from test_jobs_api import wait_for_job

from maktabkhoone_downloader.api.app import create_app


class GatedStream(httpx.AsyncByteStream):
    def __init__(self, payload: bytes, started: asyncio.Event, gate: asyncio.Event):
        self.payload = payload
        self.started = started
        self.gate = gate

    async def __aiter__(self):
        self.started.set()
        yield self.payload[:4]
        await self.gate.wait()
        yield self.payload[4:]

    async def aclose(self) -> None:
        return None


class GatedTransport(httpx.AsyncBaseTransport):
    def __init__(self, fake_site, path: str, gate: asyncio.Event, started: asyncio.Event):
        self.fake_site = fake_site
        self.path = path
        self.gate = gate
        self.started = started

    async def handle_async_request(self, request: httpx.Request) -> httpx.Response:
        if request.method == "POST":
            await request.aread()
        if request.url.path == self.path and "range" not in request.headers:
            self.fake_site.requests.append(request)
            self.fake_site.calls.append((request.method, request.url.path))
            payload = self.fake_site.video_files.get(self.path, b"")
            return httpx.Response(
                200,
                headers={"content-length": str(len(payload))},
                stream=GatedStream(payload, self.started, self.gate),
            )
        return self.fake_site.handler(request)


@pytest.fixture
def slow_site(fake_site):
    fake_site.outline = {
        "id": 346,
        "title": "دوره تست",
        "chapters": [
            {
                "id": 1,
                "title": "فصل اول",
                "units": [
                    {"id": 201, "title": "ویدیو اول", "type": "lecture"},
                    {"id": 202, "title": "ویدیو دوم", "type": "lecture"},
                ],
            }
        ],
    }
    fake_site.video_urls = {
        201: {"hq": "https://cdn.maktabkhooneh.org/videos/201/hq.mp4"},
        202: {"hq": "https://cdn.maktabkhooneh.org/videos/202/hq.mp4"},
    }
    fake_site.video_files = {
        "/videos/201/hq.mp4": b"video-201-complete",
        "/videos/202/hq.mp4": b"video-202-complete",
    }
    return fake_site


async def test_cancel_running_job_and_resume_it(settings, slow_site):
    gate = asyncio.Event()
    started = asyncio.Event()
    transport = GatedTransport(slow_site, "/videos/201/hq.mp4", gate, started)
    app = create_app(settings, upstream_transport=transport)
    async with app.router.lifespan_context(app):
        asgi = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=asgi, base_url="http://test") as client:
            response = await client.post(
                "/api/jobs",
                json={"course_url": "https://maktabkhooneh.org/course/دوره-تست-mk346/"},
            )
            assert response.status_code == 200, response.text
            job_id = response.json()["id"]
            await asyncio.wait_for(started.wait(), timeout=3)
            cancel = await client.post(f"/api/jobs/{job_id}/cancel")
            assert cancel.status_code == 200, cancel.text
            gate.set()
            canceled = await wait_for_job(client, job_id)
            assert canceled["status"] == "canceled"
            assert canceled["downloaded_videos"] == 0

            resume = await client.post(f"/api/jobs/{job_id}/resume")
            assert resume.status_code == 200, resume.text
            finished = await wait_for_job(client, job_id, timeout=10)
            assert finished["status"] == "completed"
            assert finished["downloaded_videos"] == 2
            assert [path for _, path in slow_site.calls if path.startswith("/videos/")] == [
                "/videos/201/hq.mp4",
                "/videos/201/hq.mp4",
                "/videos/202/hq.mp4",
            ]


async def test_direct_download_resumes_from_existing_part_file(make_app, slow_site, settings):
    slow_site.outline["chapters"][0]["units"] = slow_site.outline["chapters"][0]["units"][:1]
    part = settings.state_dir / "parts" / "201" / "download.part"
    part.parent.mkdir(parents=True, exist_ok=True)
    part.write_bytes(b"video-201-")
    app = make_app()
    async with app.router.lifespan_context(app):
        asgi = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=asgi, base_url="http://test") as client:
            response = await client.post(
                "/api/jobs",
                json={"course_url": "https://maktabkhooneh.org/course/دوره-تست-mk346/"},
            )
            assert response.status_code == 200, response.text
            finished = await wait_for_job(client, response.json()["id"])
    assert finished["status"] == "completed"
    ranges = [
        r.headers.get("range") for r in slow_site.requests if r.url.path == "/videos/201/hq.mp4"
    ]
    assert "bytes=10-" in ranges
    path = finished["videos"][0]["output_path"]
    from pathlib import Path

    assert Path(path).read_bytes() == b"video-201-complete"
