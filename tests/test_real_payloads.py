import httpx
from test_jobs_api import wait_for_job


def real_outline():
    return {
        "slug_id": 1120,
        "title": "آموزش Asynchronous در جاوا اسکریپت",
        "chapters_count": 1,
        "chapters": [
            {
                "id": 3527,
                "slug": "chapter-1",
                "slug_id": 3527,
                "title": "فصل اول: برنامه‌نویسی ناهمگام",
                "order": 1,
                "units": [
                    {
                        "id": 36387,
                        "title": "مفهوم برنامه‌نویسی ناهمگام",
                        "slug": "async-concept",
                        "type": 1,
                        "type_display": "Video Lecture",
                        "order": 1,
                        "student_effort_seconds": 634,
                        "view_access": 0,
                    },
                    {
                        "id": 36388,
                        "title": "کوییز فصل اول",
                        "slug": "quiz-1",
                        "type": 3,
                        "type_display": "Quiz",
                        "order": 2,
                        "student_effort_seconds": 120,
                        "view_access": 0,
                    },
                ],
            }
        ],
    }


def real_video_url_payload(hq_url, lq_url, master_url):
    return {
        "file_id": "8330044307597977",
        "duration": 634,
        "has_caption": False,
        "qualities": [
            {
                "id": 2,
                "quality": "720p",
                "resolution": 720,
                "download_url": hq_url,
                "display_name": "HD",
                "display_name_fa": "کیفیت 720p",
            },
            {
                "id": 1,
                "quality": "480p",
                "resolution": 480,
                "download_url": lq_url,
                "display_name": "SD",
                "display_name_fa": "کیفیت 480p",
            },
        ],
        "hls": {
            "master_url": master_url,
            "qualities": [
                {
                    "quality": "1080p",
                    "resolution": 1080,
                    "url": "https://cdn.maktabkhooneh.org/videos/8330044307597977/1080p.m3u8",
                }
            ],
        },
        "video_urls": {"lq": lq_url, "hq": hq_url},
    }


async def test_real_outline_and_best_direct_mp4_shape(make_app, fake_site, settings):
    fake_site.outline = real_outline()
    fake_site.video_urls = {
        36387: real_video_url_payload(
            "https://cdn.maktabkhooneh.org/videos/hq8330044307597977.mp4?token=a",
            "https://cdn.maktabkhooneh.org/videos/8330044307597977.mp4?token=b",
            "https://cdn.maktabkhooneh.org/videos/8330044307597977/master.m3u8?token=c",
        )
    }
    fake_site.video_files = {
        "/videos/hq8330044307597977.mp4": b"720p-video-bytes",
    }
    app = make_app()
    async with app.router.lifespan_context(app) as _:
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
    assert finished["total_videos"] == 1
    assert finished["course_id"] == 1120
    assert finished["course_title"] == "آموزش Asynchronous در جاوا اسکریپت"
    video = finished["videos"][0]
    assert video["unit_id"] == 36387
    assert video["duration_seconds"] == 634
    assert video["status"] == "done"
    assert "Skipped 1 non-video unit(s)" in [line["message"] for line in finished["logs"]]
    assert any(line["message"] == "Skipped 1 non-video unit(s)" for line in finished["logs"])
    assert any(
        line["message"] == "Skipped non-video unit: کوییز فصل اول (Quiz)"
        for line in finished["logs"]
    )
    path = (
        settings.out_dir
        / "آموزش Asynchronous در جاوا اسکریپت (1120)"
        / ("01 - فصل اول برنامه‌نویسی ناهمگام")
        / "01 - مفهوم برنامه‌نویسی ناهمگام.mp4"
    )
    assert path.read_bytes() == b"720p-video-bytes"
    video_requests = [p for _, p in fake_site.calls if p.startswith("/videos/")]
    assert video_requests == ["/videos/hq8330044307597977.mp4"]
