# 0001 — Talk to MaktabKhoone's HTTP APIs instead of browser automation

- Status: Accepted
- Date: 2026-12-30

## Context

The original crawler used Selenium to log in and open every lesson page. That was slow,
heavy, and required Chrome and a driver. Inspecting the live site showed the whole flow is
reachable over plain HTTP:

- **Login:** a DRF session-cookie flow: fetch a CSRF token from the general CSRF endpoint,
  submit the email/phone to the tessera check endpoint, then submit the password to the
  login-authentication endpoint. Both form submissions include a `g-recaptcha-response`
  field whose value in the site's own frontend is the literal string `recaptcha-token`;
  no reCAPTCHA widget or script is loaded on the signin page.
- **Course outline:** authenticated requests to the LMS course outline endpoint return the
  course's ordered chapters and units; only units of type `lecture` are videos.
- **Video URLs:** authenticated requests to the LMS unit video URL endpoint return signed
  direct MP4 links at several qualities (`hhq`/1080p, `hq`, `lq`); a DASH manifest endpoint
  exists as a fallback.

## Decision

Implement all site access as plain HTTP in the auth and client services using `httpx`:

- Replicate the two-step multipart login with CSRF cookies and the placeholder CAPTCHA
  field.
- Persist session cookies in `.maktabkhoone/session.json` (gitignored, mode `600`, bound to
  the configured account) and log in again automatically when an API request returns 401.
- Rotate realistic browser user agents on upstream requests.
- Detect CAPTCHA/rate-limit/block responses and raise a clear auth error; keep a solver
  hook point, but ship no solver or browser automation in the runtime dependency path.
- Download the best available direct MP4 with resumable `Range` requests; use the HLS
  downloader/`ffmpeg` only as a fallback when no direct MP4 URL is returned.
- Development-only Playwright tooling may capture real page screenshots for dashboard guide
  assets. It is not imported by the runtime package or its runtime dependencies.

## Consequences

- Fast, lightweight runtime with no browser binary required.
- Resumable per-video downloads, byte/speed progress, and a sequential job queue are
  straightforward because we control each HTTP request.
- Private endpoints can change; all knowledge of them stays behind the services layer.
