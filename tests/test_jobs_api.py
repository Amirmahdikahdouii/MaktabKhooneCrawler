import asyncio

import httpx
import pytest


async def wait_for_job(client, job_id, statuses=("completed", "failed", "canceled"), timeout=5.0):
    deadline = asyncio.get_event_loop().time() + timeout
    last = None
    while asyncio.get_event_loop().time() < deadline:
        response = await client.get(f"/api/jobs/{job_id}")
        assert response.status_code == 200
        last = response.json()
        if last["status"] in statuses:
            return last
        await asyncio.sleep(0.02)
    raise AssertionError(f"job did not finish in time: {last}")


@pytest.fixture
def two_video_site(fake_site):
    fake_site.outline = {
        "id": 346,
        "title": "آموزش برنامه‌نویسی پایتون",
        "chapters": [
            {
                "id": 10,
                "title": "مقدمه",
                "units": [
                    {"id": 101, "title": "معرفی دوره", "type": "lecture"},
                    {"id": 103, "title": "کوییز", "type": "assignment"},
                    {"id": 102, "title": "چرا پایتون؟", "type": "lecture"},
                ],
            },
            {
                "id": 11,
                "title": "فصل دوم",
                "units": [
                    {"id": 104, "title": "نصب پایتون", "type": "lecture"},
                ],
            },
        ],
    }
    fake_site.video_urls = {
        101: {
            "hhq": "https://cdn.maktabkhooneh.org/videos/101/1080p.mp4",
            "hq": "https://cdn.maktabkhooneh.org/videos/101/hq.mp4",
            "lq": "https://cdn.maktabkhooneh.org/videos/101/lq.mp4",
        },
        102: {"hq": "https://cdn.maktabkhooneh.org/videos/102/hq.mp4"},
        104: {"lq": "https://cdn.maktabkhooneh.org/videos/104/lq.mp4"},
    }
    fake_site.video_files = {
        "/videos/101/1080p.mp4": b"first-video",
        "/videos/102/hq.mp4": b"second-video",
        "/videos/104/lq.mp4": b"third-video",
    }
    return fake_site


async def test_extract_then_download_only_selected_videos_in_requested_order(
    make_app, two_video_site, settings
):
    app = make_app()
    async with (
        app.router.lifespan_context(app),
        httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client,
    ):
        response = await client.post("/api/jobs/extract", json={"course_url": "mk346"})
        assert response.status_code == 200, response.text
        preview = response.json()
        assert preview["status"] == "ready"
        assert [v["unit_id"] for v in preview["videos"]] == [101, 102, 104]
        job_url = f"/api/jobs/{preview['id']}"
        assert (await client.post(f"{job_url}/resume")).status_code == 409
        assert (await client.post("/api/jobs", json={"course_url": "mk346"})).status_code == 409
        await asyncio.sleep(0.05)
        assert not list(settings.out_dir.rglob("*.mp4"))
        assert not any(path.startswith("/videos/") for _, path in two_video_site.calls)

        first, _, third = [v["id"] for v in preview["videos"]]
        for invalid in ([], [first, first], [9999]):
            response = await client.post(f"{job_url}/start", json={"video_ids": invalid})
            assert response.status_code == 422
        assert (await client.get(job_url)).json()["status"] == "ready"
        response = await client.post(f"{job_url}/start", json={"video_ids": [third, first]})
        assert response.status_code == 200, response.text
        finished = await wait_for_job(client, preview["id"])
        assert finished["status"] == "completed"
        assert finished["completed_videos"] == finished["total_videos"] == 2
        assert finished["progress"] == 100
        assert [path for _, path in two_video_site.calls if path.startswith("/videos/")] == [
            "/videos/104/lq.mp4",
            "/videos/101/1080p.mp4",
        ]


async def test_export_one_or_all_course_links_without_downloading(make_app, two_video_site):
    app = make_app()
    async with (
        app.router.lifespan_context(app),
        httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client,
    ):
        preview = (await client.post("/api/jobs/extract", json={"course_url": "mk346"})).json()
        url = f"/api/jobs/{preview['id']}/links"
        one = await client.get(url, params={"video_id": preview["videos"][1]["id"]})
        assert one.status_code == 200
        assert [v["url"] for v in one.json()["videos"]] == [
            "https://cdn.maktabkhooneh.org/videos/102/hq.mp4"
        ]
        all_links = await client.get(url)
        assert all_links.status_code == 200
        assert [v["url"] for v in all_links.json()["videos"]] == [
            "https://cdn.maktabkhooneh.org/videos/101/1080p.mp4",
            "https://cdn.maktabkhooneh.org/videos/102/hq.mp4",
            "https://cdn.maktabkhooneh.org/videos/104/lq.mp4",
        ]
        assert (await client.get(url, params={"video_id": 9999})).status_code == 404
        two_video_site.video_url_forbidden_ids.add(102)
        partial = await client.get(url)
        assert partial.status_code == 200
        assert [video["id"] for video in partial.json()["videos"]] == [
            preview["videos"][0]["id"],
            preview["videos"][2]["id"],
        ]
        assert partial.json()["unavailable"][0]["id"] == preview["videos"][1]["id"]
        assert not any(path.startswith("/videos/") for _, path in two_video_site.calls)


async def test_forced_download_does_not_reset_unselected_video_state(make_app, two_video_site):
    app = make_app()
    async with (
        app.router.lifespan_context(app),
        httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client,
    ):
        response = await client.post(
            "/api/jobs/extract", json={"course_url": "mk346", "force": True}
        )
        preview = response.json()
        job_id = preview["id"]
        first, second, _ = [v["id"] for v in preview["videos"]]
        for video_id in (first, second):
            response = await client.post(
                f"/api/jobs/{job_id}/start", json={"video_ids": [video_id]}
            )
            assert response.status_code == 200
            finished = await wait_for_job(client, job_id)
            assert finished["status"] == "completed"
        assert [v["status"] for v in finished["videos"]] == ["done", "done", "pending"]


async def test_removing_course_preserves_downloaded_files(make_app, two_video_site, settings):
    app = make_app()
    async with (
        app.router.lifespan_context(app),
        httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client,
    ):
        preview = (await client.post("/api/jobs/extract", json={"course_url": "mk346"})).json()
        job_id = preview["id"]
        url = f"/api/jobs/{job_id}"
        await client.post(f"{url}/start", json={"video_ids": [preview["videos"][0]["id"]]})
        assert (await wait_for_job(client, job_id))["status"] == "completed"
        assert (await client.delete(url)).status_code == 204
        assert (await client.get(url)).status_code == 404
        assert (await client.get("/api/jobs")).json() == {"jobs": []}
        assert [file.read_bytes() for file in settings.out_dir.rglob("*.mp4")] == [b"first-video"]


async def test_create_job_extracts_and_downloads_videos_in_original_hierarchy(
    make_app, two_video_site, settings
):
    app = make_app()
    async with app.router.lifespan_context(app):
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            response = await client.post(
                "/api/jobs",
                json={"course_url": "https://maktabkhooneh.org/course/آموزش-پایتون-mk346/"},
            )
            assert response.status_code == 200, response.text
            created = response.json()
            job_id = created["id"]
            finished = await wait_for_job(client, job_id)

    assert finished["status"] == "completed"
    assert finished["course_title"] == "آموزش برنامه‌نویسی پایتون"
    assert finished["total_videos"] == 3
    assert finished["completed_videos"] == 3
    assert finished["progress"] == 100.0
    assert [v["unit_id"] for v in finished["videos"]] == [101, 102, 104]
    assert all(v["status"] == "done" for v in finished["videos"])
    base = settings.out_dir / "آموزش برنامه‌نویسی پایتون (346)"
    assert (base / "01 - مقدمه" / "01 - معرفی دوره.mp4").read_bytes() == b"first-video"
    assert (base / "01 - مقدمه" / "02 - چرا پایتون؟.mp4").read_bytes() == b"second-video"
    assert (base / "02 - فصل دوم" / "01 - نصب پایتون.mp4").read_bytes() == b"third-video"
    messages = [line["message"] for line in finished["logs"]]
    assert any(
        "کوییز" in message or "non-video" in message or "غیر" in message for message in messages
    )
    video_requests = [path for method, path in two_video_site.calls if path.startswith("/videos/")]
    assert video_requests == [
        "/videos/101/1080p.mp4",
        "/videos/102/hq.mp4",
        "/videos/104/lq.mp4",
    ]
