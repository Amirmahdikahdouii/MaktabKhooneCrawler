import asyncio
import json
import socket

import httpx
import uvicorn
from test_jobs_api import wait_for_job


def free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


async def test_job_events_stream_starts_with_snapshot(make_app, fake_site):
    fake_site.outline = {
        "id": 346,
        "title": "دوره تست",
        "chapters": [
            {
                "id": 1,
                "title": "فصل اول",
                "units": [{"id": 201, "title": "ویدیو اول", "type": "lecture"}],
            }
        ],
    }
    fake_site.video_urls = {
        201: {"hq": "https://cdn.maktabkhooneh.org/videos/201/hq.mp4"},
    }
    fake_site.video_files = {"/videos/201/hq.mp4": b"video-201"}
    app = make_app()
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
                await wait_for_job(client, job_id)

                event_name = None
                snapshot = None
                async with asyncio.timeout(3):
                    async with client.stream("GET", f"/api/jobs/{job_id}/events") as stream:
                        async for line in stream.aiter_lines():
                            if line.startswith("event:"):
                                event_name = line.split(":", 1)[1].strip()
                            elif line.startswith("data:") and event_name == "snapshot":
                                snapshot = json.loads(line.split(":", 1)[1].strip())
                                break
        assert snapshot is not None
        assert snapshot["id"] == job_id
        assert snapshot["status"] == "completed"
        assert snapshot["videos"][0]["unit_id"] == 201
    finally:
        server.should_exit = True
        await server_task


async def test_resume_stream_emits_job_video_and_log_events(make_app, fake_site):
    fake_site.outline = {
        "id": 346,
        "title": "دوره تست",
        "chapters": [
            {
                "id": 1,
                "title": "فصل اول",
                "units": [{"id": 201, "title": "ویدیو اول", "type": "lecture"}],
            }
        ],
    }
    fake_site.video_urls = {
        201: {"hq": "https://cdn.maktabkhooneh.org/videos/201/hq.mp4"},
    }
    fake_site.video_files = {"/videos/201/hq.mp4": b"video-201"}
    fake_site.fail_downloads["/videos/201/hq.mp4"] = 404
    app = make_app()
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
                failed = await wait_for_job(client, job_id)
                assert failed["status"] == "failed"
                fake_site.fail_downloads.clear()

                seen_events: list[str] = []
                completed = False
                async with asyncio.timeout(5):
                    async with client.stream("GET", f"/api/jobs/{job_id}/events") as stream:
                        event_name = None
                        async for line in stream.aiter_lines():
                            if line.startswith("event:"):
                                event_name = line.split(":", 1)[1].strip()
                            elif line.startswith("data:") and event_name:
                                seen_events.append(event_name)
                                data = json.loads(line.split(":", 1)[1].strip())
                                if event_name == "snapshot":
                                    async with httpx.AsyncClient(base_url=base) as other:
                                        await other.post(f"/api/jobs/{job_id}/resume")
                                if event_name == "job" and data.get("status") == "completed":
                                    completed = True
                                    break
        assert completed
        assert "snapshot" in seen_events
        assert "job" in seen_events
        assert "video" in seen_events
        assert "log" in seen_events
    finally:
        server.should_exit = True
        await server_task
