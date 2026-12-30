"""Typed errors raised by the downloader services."""


class MaktabKhooneError(Exception):
    """Base class for all application errors."""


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
