const PERSIAN_ERRORS: Record<string, string> = {
  enrollment_failed:
    'ثبت‌نام خودکار در این دوره انجام نشد. لطفاً از صحت لینک دوره مطمئن شوید و وضعیت ثبت‌نام را در مکتب‌خونه بررسی کنید.',
  enrollment_still_denied:
    'ثبت‌نام خودکار انجام شد، اما حساب شما هنوز به این دوره دسترسی ندارد. لطفاً وضعیت ثبت‌نام را در مکتب‌خونه بررسی کنید.',
  course_slug_required:
    'برای ثبت‌نام خودکار باید لینک کامل صفحه دوره را وارد کنید. روی آیکون راهنما کنار کادر لینک کلیک کنید تا روش کپی لینک را ببینید.',
  course_access_denied:
    'حساب شما به این دوره دسترسی ندارد. لطفاً از لینک کامل دوره و وضعیت ثبت‌نام در مکتب‌خونه مطمئن شوید.',
}

export function translateError(code: string | null | undefined, fallback: string): string {
  if (code && PERSIAN_ERRORS[code]) return PERSIAN_ERRORS[code]
  return fallback
}
