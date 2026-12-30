import os

import httpx
import pytest
from test_jobs_api import wait_for_job


def one_video_outline(course_id=346, title="دوره تست", unit_id=201):
    return {
        "id": course_id,
        "title": title,
        "chapters": [
            {
                "id": 1,
                "title": "فصل اول",
                "units": [
                    {"id": unit_id, "title": "ویدیو اول", "type": "lecture"},
                ],
            }
        ],
    }


@pytest.fixture
def site(fake_site):
    fake_site.outline = one_video_outline()
    fake_site.video_urls = {
        201: {"hq": "https://cdn.maktabkhooneh.org/videos/201/hq.mp4"},
    }
    fake_site.video_files = {"/videos/201/hq.mp4": b"video-201"}
    return fake_site


async def test_session_cookies_are_cached_between_app_restarts(make_app, site, settings):
    course_url = "https://maktabkhooneh.org/course/دوره-تست-mk346/"
    app1 = make_app()
    async with app1.router.lifespan_context(app1):
        transport = httpx.ASGITransport(app=app1)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            response = await client.post("/api/jobs", json={"course_url": course_url})
            assert response.status_code == 200, response.text
            finished = await wait_for_job(client, response.json()["id"])
            assert finished["status"] == "completed"
    assert site.login_calls == 1
    assert settings.session_file.is_file()
    assert oct(os.stat(settings.session_file).st_mode & 0o777) == "0o600"

    app2 = make_app()
    async with app2.router.lifespan_context(app2):
        transport = httpx.ASGITransport(app=app2)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            response = await client.post("/api/jobs", json={"course_url": course_url})
            assert response.status_code == 200, response.text
            finished = await wait_for_job(client, response.json()["id"])
            assert finished["status"] == "completed"
    assert site.login_calls == 1


async def test_rejected_session_triggers_one_relogin(make_app, site):
    course_url = "https://maktabkhooneh.org/course/دوره-تست-mk346/"
    app = make_app()
    async with app.router.lifespan_context(app):
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            response = await client.post("/api/jobs", json={"course_url": course_url})
            await wait_for_job(client, response.json()["id"])
            assert site.login_calls == 1

            site.expire_sessions()
            response = await client.post("/api/jobs", json={"course_url": course_url})
            assert response.status_code == 200, response.text
            finished = await wait_for_job(client, response.json()["id"])
            assert finished["status"] == "completed"
    assert site.login_calls == 2


async def test_captcha_or_rate_limit_is_reported_clearly(make_app, site):
    site.check_response = {"status": "failure", "message": "rate-limited"}
    app = make_app()
    async with app.router.lifespan_context(app):
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            response = await client.post(
                "/api/jobs",
                json={"course_url": "https://maktabkhooneh.org/course/دوره-تست-mk346/"},
            )
    assert response.status_code == 401
    detail = response.json()["detail"]
    assert "CAPTCHA" in detail or "rate limit" in detail


async def test_wrong_password_returns_auth_error(make_app, site):
    site.login_response = {"status": "failure", "message": "password"}
    app = make_app()
    async with app.router.lifespan_context(app):
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            response = await client.post(
                "/api/jobs",
                json={"course_url": "https://maktabkhooneh.org/course/دوره-تست-mk346/"},
            )
    assert response.status_code == 401
    assert "password" in response.json()["detail"]


async def test_invalid_course_url_is_rejected(make_app, site):
    app = make_app()
    async with app.router.lifespan_context(app):
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            response = await client.post(
                "/api/jobs",
                json={"course_url": "https://maktabkhooneh.org/learn/not-a-course/"},
            )
    assert response.status_code == 400


async def test_missing_course_returns_404(make_app, site):
    site.outline_status = 404
    app = make_app()
    async with app.router.lifespan_context(app):
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            response = await client.post(
                "/api/jobs",
                json={"course_url": "https://maktabkhooneh.org/course/دوره-تست-mk346/"},
            )
    assert response.status_code == 404


async def test_forbidden_course_returns_403(make_app, site):
    site.outline_status = 403
    app = make_app()
    async with app.router.lifespan_context(app):
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            response = await client.post(
                "/api/jobs",
                json={"course_url": "https://maktabkhooneh.org/course/دوره-تست-mk346/"},
            )
    assert response.status_code == 403
