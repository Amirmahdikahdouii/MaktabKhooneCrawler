import httpx
from test_jobs_api import wait_for_job


def make_outline(course_id=346, title="دوره تست", units=None, chapter_title="فصل اول"):
    return {
        "id": course_id,
        "title": title,
        "chapters": [
            {
                "id": 1,
                "title": chapter_title,
                "units": units or [{"id": 201, "title": "ویدیو اول", "type": "lecture"}],
            }
        ],
    }


async def test_existing_file_is_skipped_unless_force_is_set(make_app, fake_site, settings):
    fake_site.outline = make_outline()
    fake_site.video_urls = {
        201: {"hq": "https://cdn.maktabkhooneh.org/videos/201/hq.mp4"},
    }
    fake_site.video_files = {"/videos/201/hq.mp4": b"fresh-bytes"}
    existing = settings.out_dir / "دوره تست (346)" / "01 - فصل اول" / "01 - ویدیو اول.mp4"
    existing.parent.mkdir(parents=True, exist_ok=True)
    existing.write_bytes(b"old-bytes")
    course_url = "https://maktabkhooneh.org/course/دوره-تست-mk346/"

    app = make_app()
    async with app.router.lifespan_context(app):
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            response = await client.post("/api/jobs", json={"course_url": course_url})
            assert response.status_code == 200, response.text
            finished = await wait_for_job(client, response.json()["id"])
            assert finished["status"] == "completed"
            assert finished["skipped_videos"] == 1
            assert finished["downloaded_videos"] == 0
            assert existing.read_bytes() == b"old-bytes"
            assert not [p for _, p in fake_site.calls if p.startswith("/videos/")]

            response = await client.post(
                "/api/jobs", json={"course_url": course_url, "force": True}
            )
            assert response.status_code == 200, response.text
            forced = await wait_for_job(client, response.json()["id"])
            assert forced["status"] == "completed"
            assert forced["downloaded_videos"] == 1
            assert existing.read_bytes() == b"fresh-bytes"


async def test_failed_video_does_not_stop_others_and_resume_retries_only_it(make_app, fake_site):
    fake_site.outline = make_outline(
        units=[
            {"id": 301, "title": "ویدیو خطادار", "type": "lecture"},
            {"id": 302, "title": "ویدیو سالم", "type": "lecture"},
        ]
    )
    fake_site.video_urls = {
        301: {"hq": "https://cdn.maktabkhooneh.org/videos/301/hq.mp4"},
        302: {"hq": "https://cdn.maktabkhooneh.org/videos/302/hq.mp4"},
    }
    fake_site.video_files = {
        "/videos/301/hq.mp4": b"video-301",
        "/videos/302/hq.mp4": b"video-302",
    }
    fake_site.fail_downloads["/videos/301/hq.mp4"] = 404
    course_url = "https://maktabkhooneh.org/course/دوره-تست-mk346/"

    app = make_app()
    async with app.router.lifespan_context(app):
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            response = await client.post("/api/jobs", json={"course_url": course_url})
            assert response.status_code == 200, response.text
            job_id = response.json()["id"]
            finished = await wait_for_job(client, job_id)
            assert finished["status"] == "failed"
            assert finished["failed_videos"] == 1
            assert finished["downloaded_videos"] == 1
            statuses = {v["unit_id"]: v["status"] for v in finished["videos"]}
            assert statuses == {301: "failed", 302: "done"}

            fake_site.fail_downloads.clear()
            fake_site.reset_calls()
            resume = await client.post(f"/api/jobs/{job_id}/resume")
            assert resume.status_code == 200, resume.text
            resumed = await wait_for_job(client, job_id)
            assert resumed["status"] == "completed"
            assert resumed["failed_videos"] == 0
            video_requests = [p for _, p in fake_site.calls if p.startswith("/videos/")]
            assert video_requests == ["/videos/301/hq.mp4"]


async def test_output_path_sanitizes_unsafe_characters_and_preserves_persian(make_app, fake_site):
    fake_site.outline = make_outline(
        title="دوره: تست/ویژه?",
        chapter_title="فصل/اول",
        units=[{"id": 201, "title": "درس: اول/تست", "type": "lecture"}],
    )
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
    from pathlib import Path

    path = Path(finished["videos"][0]["output_path"])
    assert path.name == "01 - درس اول تست.mp4"
    assert path.parent.name == "01 - فصل اول"
    assert path.parent.parent.name == "دوره تست ویژه (346)"


async def test_two_courses_run_sequentially_without_interleaving(make_app, fake_site):
    fake_site.outlines = {
        346: make_outline(
            course_id=346,
            title="دوره اول",
            units=[
                {"id": 401, "title": "اول-۱", "type": "lecture"},
                {"id": 402, "title": "اول-۲", "type": "lecture"},
            ],
        ),
        347: make_outline(
            course_id=347,
            title="دوره دوم",
            units=[
                {"id": 501, "title": "دوم-۱", "type": "lecture"},
                {"id": 502, "title": "دوم-۲", "type": "lecture"},
            ],
        ),
    }
    fake_site.video_urls = {
        401: {"hq": "https://cdn.maktabkhooneh.org/videos/401/hq.mp4"},
        402: {"hq": "https://cdn.maktabkhooneh.org/videos/402/hq.mp4"},
        501: {"hq": "https://cdn.maktabkhooneh.org/videos/501/hq.mp4"},
        502: {"hq": "https://cdn.maktabkhooneh.org/videos/502/hq.mp4"},
    }
    for unit in (401, 402, 501, 502):
        fake_site.video_files[f"/videos/{unit}/hq.mp4"] = f"vid-{unit}".encode()
    app = make_app()
    async with app.router.lifespan_context(app):
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            first = await client.post(
                "/api/jobs",
                json={"course_url": "https://maktabkhooneh.org/course/a-mk346/"},
            )
            second = await client.post(
                "/api/jobs",
                json={"course_url": "https://maktabkhooneh.org/course/b-mk347/"},
            )
            assert first.status_code == 200 and second.status_code == 200
            done_first = await wait_for_job(client, first.json()["id"])
            done_second = await wait_for_job(client, second.json()["id"])
    assert done_first["status"] == "completed"
    assert done_second["status"] == "completed"
    order = [p for _, p in fake_site.calls if p.startswith("/videos/")]
    assert order == [
        "/videos/401/hq.mp4",
        "/videos/402/hq.mp4",
        "/videos/501/hq.mp4",
        "/videos/502/hq.mp4",
    ]
