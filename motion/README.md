# Copy Course Link Motion

Remotion source for the dashboard guide that shows how to copy a MaktabKhoone
course URL in the correct format.

The captured course-page screenshot is generated with Playwright using the local
cached Session and with the account avatar masked:

```console
.venv/bin/python motion/scripts/capture_course_page.py
```

Preview or render the 14-second 16:9 motion:

```console
cd motion
npm run dev
npx remotion render CopyCourseLinkGuide ../frontend/public/guides/copy-course-link.mp4 --codec=h264
```
