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
