import httpx
from test_jobs_api import wait_for_job
from test_real_payloads import real_outline, real_video_url_payload

from maktabkhoone_downloader.api.app import create_app


class StubSolver:
    def __init__(self) -> None:
        self.phases: list[str] = []

    async def solve(self, phase: str) -> str:
        self.phases.append(phase)
        return "solved-token"


async def test_captcha_solver_hook_is_used_when_configured(settings, fake_site):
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
    fake_site.check_response = {"status": "failure", "message": "captcha required"}
    fake_site.check_accept_token = "solved-token"
    solver = StubSolver()
    app = create_app(
        settings,
        upstream_transport=httpx.MockTransport(fake_site.handler),
        captcha_solver=solver,
    )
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
    assert solver.phases == ["identifier check"]


async def test_best_mp4_falls_back_to_lower_quality_on_failure(make_app, fake_site, settings):
    hq = "https://cdn.maktabkhooneh.org/videos/hq8330044307597977.mp4?token=a"
    lq = "https://cdn.maktabkhooneh.org/videos/8330044307597977.mp4?token=b"
    fake_site.outline = real_outline()
    fake_site.video_urls = {
        36387: real_video_url_payload(
            hq, lq, "https://cdn.maktabkhooneh.org/videos/master.m3u8?token=c"
        )
    }
    fake_site.video_files = {"/videos/8330044307597977.mp4": b"480p-bytes"}
    fake_site.fail_downloads["/videos/hq8330044307597977.mp4"] = 404
    app = make_app()
    async with app.router.lifespan_context(app):
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            response = await client.post(
                "/api/jobs",
                json={
                    "course_url": "https://maktabkhooneh.org/course/"
                    "آموزش-asynchronous-در-جاوا-اسکریپت-mk1120/"
                },
            )
            assert response.status_code == 200, response.text
            finished = await wait_for_job(client, response.json()["id"])
    assert finished["status"] == "completed"
    path = (
        settings.out_dir
        / "آموزش Asynchronous در جاوا اسکریپت (1120)"
        / "01 - فصل اول برنامه‌نویسی ناهمگام"
        / "01 - مفهوم برنامه‌نویسی ناهمگام.mp4"
    )
    assert path.read_bytes() == b"480p-bytes"
    video_requests = [p for _, p in fake_site.calls if p.startswith("/videos/")]
    assert video_requests == [
        "/videos/hq8330044307597977.mp4",
        "/videos/8330044307597977.mp4",
    ]


async def test_effort_time_in_minutes_numeric_is_converted_to_seconds(make_app, fake_site):
    fake_site.outline = {
        "id": 346,
        "title": "دوره تست",
        "chapters": [
            {
                "id": 1,
                "title": "فصل اول",
                "units": [
                    {
                        "id": 201,
                        "title": "ویدیو اول",
                        "type": "lecture",
                        "effort_time_in_minutes": 12,
                    }
                ],
            }
        ],
    }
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
            finished = await wait_for_job(client, response.json()["id"])
    assert finished["videos"][0]["duration_seconds"] == 720


async def test_resume_and_cancel_on_completed_job_return_conflict(make_app, fake_site):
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
    async with app.router.lifespan_context(app):
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            response = await client.post(
                "/api/jobs",
                json={"course_url": "https://maktabkhooneh.org/course/دوره-تست-mk346/"},
            )
            job_id = response.json()["id"]
            finished = await wait_for_job(client, job_id)
            assert finished["status"] == "completed"
            resume = await client.post(f"/api/jobs/{job_id}/resume")
            cancel = await client.post(f"/api/jobs/{job_id}/cancel")
    assert resume.status_code == 409
    assert cancel.status_code == 409


async def test_force_resubmission_of_failed_job_redownloads_skipped_files(
    make_app, fake_site, settings
):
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
        "/videos/201/hq.mp4": b"new-201",
        "/videos/202/hq.mp4": b"new-202",
    }
    existing = settings.out_dir / "دوره تست (346)" / "01 - فصل اول" / "01 - ویدیو اول.mp4"
    existing.parent.mkdir(parents=True, exist_ok=True)
    existing.write_bytes(b"old-201")
    fake_site.fail_downloads["/videos/202/hq.mp4"] = 404
    course_url = "https://maktabkhooneh.org/course/دوره-تست-mk346/"
    app = make_app()
    async with app.router.lifespan_context(app):
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            response = await client.post("/api/jobs", json={"course_url": course_url})
            job_id = response.json()["id"]
            failed = await wait_for_job(client, job_id)
            assert failed["status"] == "failed"
            assert failed["skipped_videos"] == 1

            fake_site.fail_downloads.clear()
            response = await client.post(
                "/api/jobs", json={"course_url": course_url, "force": True}
            )
            assert response.status_code == 200, response.text
            finished = await wait_for_job(client, job_id)
            assert finished["status"] == "completed"
            assert finished["skipped_videos"] == 0
            assert finished["downloaded_videos"] == 2
            assert existing.read_bytes() == b"new-201"
