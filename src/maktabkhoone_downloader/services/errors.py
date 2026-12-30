"""Typed errors raised by the downloader services."""

COURSE_ACCESS_DENIED = "course_access_denied"
ENROLLMENT_FAILED = "enrollment_failed"
ENROLLMENT_STILL_DENIED = "enrollment_still_denied"
COURSE_SLUG_REQUIRED = "course_slug_required"


class MaktabKhooneError(Exception):
    """Base class for all application errors."""

    code: str | None = None


class AuthError(MaktabKhooneError):
    """Login or session handling failed."""


class CaptchaError(AuthError):
    """The site demanded a CAPTCHA or blocked the login attempt."""


class ExtractionError(MaktabKhooneError):
    """Could not turn a course URL/API response into a course outline."""


class CourseNotFoundError(ExtractionError):
    """The requested course does not exist."""


class CourseAccessError(ExtractionError):
    """The logged-in account cannot access the requested course."""

    code = COURSE_ACCESS_DENIED


class EnrollmentError(CourseAccessError):
    """Automatic enrollment failed."""

    code = ENROLLMENT_FAILED


class EnrollmentStillDeniedError(CourseAccessError):
    """Enrollment succeeded but the course or unit is still denied."""

    code = ENROLLMENT_STILL_DENIED


class CourseSlugRequiredError(CourseAccessError):
    """Automatic enrollment needs the course slug from the full course URL."""

    code = COURSE_SLUG_REQUIRED


class StreamError(MaktabKhooneError):
    """Could not resolve a playable stream for a video."""


class DownloadError(MaktabKhooneError):
    """A video download failed."""


class DownloadCancelled(Exception):
    """Internal signal used to unwind a cancelled download."""


class JobNotFoundError(MaktabKhooneError):
    """No download job exists with the given id."""


class JobConflictError(MaktabKhooneError):
    """A job cannot perform the requested transition in its current state."""


class VideoSelectionError(MaktabKhooneError):
    """A download plan does not name a valid set of videos for this job."""
