import json

import test_frontend_ui
from playwright.sync_api import expect

browser = test_frontend_ui.browser
vite_url = test_frontend_ui.vite_url


def test_dashboard_previews_and_starts_only_the_reordered_selection(browser, vite_url):
    page = browser.new_page()
    videos = [
        {
            "id": index + 1,
            "position": index,
            "lesson_title": title,
            "chapter_title": f"فصل {index + 1}",
            "chapter_order": index,
            "duration_seconds": 60,
            "status": "pending",
        }
        for index, title in enumerate(("ویدیو اول", "ویدیو دوم", "ویدیو سوم"))
    ]
    preview = test_frontend_ui.make_job(status="ready", total_videos=3, videos=videos)
    writes = []

    def handler(route):
        req = route.request
        path = req.url.rsplit("/api/", 1)[1]
        if req.method == "POST":
            writes.append((path, req.post_data_json))
        if path == "jobs/extract":
            route.fulfill(json=preview)
        elif path == "jobs/job-1/start":
            route.fulfill(json={**preview, "status": "queued", "download_video_ids": [3, 1]})
        elif path == "jobs":
            route.fulfill(json={"jobs": []})
        elif path.endswith("/events"):
            route.fulfill(content_type="text/event-stream", body="")
        else:
            route.fulfill(status=404)

    page.route("**/api/**", handler)
    page.goto(vite_url)
    page.fill("#course-url", preview["course_url"])
    page.get_by_role("button", name="استخراج ویدیوها").click(timeout=3000)
    start = page.get_by_role("button", name="دانلود ویدیوهای انتخاب‌شده")
    expect(start).to_be_disabled()
    assert writes == [("jobs/extract", {"course_url": preview["course_url"], "force": False})]
    page.get_by_role("checkbox", name="ویدیو اول").check()
    page.get_by_role("checkbox", name="ویدیو سوم").check()
    queue = page.get_by_role("list", name="ترتیب دانلود")
    third = queue.get_by_role("listitem").filter(has_text="ویدیو سوم")
    first = queue.get_by_role("listitem").filter(has_text="ویدیو اول")
    third.drag_to(first)
    expect(queue.get_by_role("listitem").first).to_contain_text("ویدیو سوم")
    with page.expect_response("**/start"):
        start.click()
    assert writes[-1] == ("jobs/job-1/start", {"video_ids": [3, 1]})
    page.close()


def test_dashboard_exports_links_and_can_remove_course(browser, vite_url):
    page = browser.new_page()
    video = {
        "id": 8,
        "position": 0,
        "lesson_title": "ویدیو اول",
        "chapter_title": "فصل اول",
        "chapter_order": 0,
        "duration_seconds": 60,
        "status": "pending",
    }
    preview = test_frontend_ui.make_job(status="ready", videos=[video])
    links = {"videos": [{"id": 8, "url": "https://example.test/video.mp4"}]}
    page.route("**/api/jobs", lambda route: route.fulfill(json={"jobs": [preview]}))
    page.route(
        "**/api/jobs/job-1",
        lambda route: (
            route.fulfill(status=204)
            if route.request.method == "DELETE"
            else route.fulfill(json=preview)
        ),
    )
    page.route("**/api/jobs/job-1/links*", lambda route: route.fulfill(json=links))
    page.route("**/events", lambda route: route.fulfill(content_type="text/event-stream", body=""))
    page.goto(vite_url)

    with page.expect_download() as single:
        page.get_by_role("button", name="خروجی لینک: ویدیو اول").click()
    assert single.value.path().read_text() == "https://example.test/video.mp4\n"
    with page.expect_download() as all_links:
        page.get_by_role("button", name="خروجی همه لینک‌ها").click()
    assert json.loads(all_links.value.path().read_text()) == links

    page.once("dialog", lambda dialog: dialog.accept())
    page.get_by_role("button", name="حذف دوره: دوره تست").click()
    expect(page.get_by_text("هنوز دوره‌ای ثبت نشده")).to_be_visible()
    page.close()
