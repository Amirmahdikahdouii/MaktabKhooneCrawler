const integerFormatter = new Intl.NumberFormat('fa-IR', { maximumFractionDigits: 0 })

export function faNumber(value: number, fractionDigits = 1): string {
  if (!Number.isFinite(value)) return '۰'
  if (fractionDigits === 0) return integerFormatter.format(value)
  return new Intl.NumberFormat('fa-IR', { maximumFractionDigits: fractionDigits }).format(value)
}

export function faPercent(value: number): string {
  const clamped = Math.max(0, Math.min(100, value || 0))
  const digits = clamped > 0 && clamped < 10 ? 1 : 0
  return `${new Intl.NumberFormat('fa-IR', { maximumFractionDigits: digits }).format(clamped)}٪`
}

export function formatBytes(value: number | null | undefined): string {
  const bytes = Number(value || 0)
  if (!Number.isFinite(bytes) || bytes <= 0) return '۰ بایت'
  const units = ['بایت', 'کیلوبایت', 'مگابایت', 'گیگابایت', 'ترابایت']
  let size = bytes
  let unitIndex = 0
  while (size >= 1024 && unitIndex < units.length - 1) {
    size /= 1024
    unitIndex += 1
  }
  const digits = unitIndex === 0 ? 0 : size >= 100 ? 0 : 1
  return `${faNumber(size, digits)} ${units[unitIndex]}`
}

export function formatSpeed(value: number | null | undefined): string {
  if (!value || value <= 0) return '—'
  return `${formatBytes(value)} بر ثانیه`
}

export function formatDuration(seconds: number | null | undefined): string {
  const total = Math.max(0, Math.round(Number(seconds || 0)))
  const hours = Math.floor(total / 3600)
  const minutes = Math.floor((total % 3600) / 60)
  const secs = total % 60
  const pad = (n: number) => n.toString().padStart(2, '0')
  const base = hours > 0 ? `${hours}:${pad(minutes)}:${pad(secs)}` : `${minutes}:${pad(secs)}`
  return base.replace(/\d/g, (digit) => '۰۱۲۳۴۵۶۷۸۹'[Number(digit)])
}

export function formatClock(iso: string | null | undefined): string {
  if (!iso) return '—'
  const date = new Date(iso)
  if (Number.isNaN(date.getTime())) return '—'
  try {
    return new Intl.DateTimeFormat('fa-IR', {
      month: 'short',
      day: 'numeric',
      hour: '2-digit',
      minute: '2-digit',
    }).format(date)
  } catch {
    return date.toLocaleString()
  }
}

export function formatTimeOnly(iso: string | null | undefined): string {
  if (!iso) return ''
  const date = new Date(iso)
  if (Number.isNaN(date.getTime())) return ''
  try {
    return new Intl.DateTimeFormat('fa-IR', {
      hour: '2-digit',
      minute: '2-digit',
      second: '2-digit',
    }).format(date)
  } catch {
    return date.toLocaleTimeString()
  }
}

interface StatusMeta {
  label: string
  chip: string
  dot: string
}

export function jobStatusMeta(status: string): StatusMeta {
  switch (status) {
    case 'ready':
      return {
        label: 'آماده انتخاب',
        chip: 'bg-sky-500/15 text-sky-200 border-sky-400/25',
        dot: 'bg-sky-300',
      }
    case 'queued':
      return {
        label: 'در صف',
        chip: 'bg-slate-500/15 text-slate-200 border-slate-400/20',
        dot: 'bg-slate-300',
      }
    case 'running':
      return {
        label: 'در حال دانلود',
        chip: 'bg-indigo-500/15 text-indigo-200 border-indigo-400/30',
        dot: 'bg-indigo-300 animate-pulse',
      }
    case 'completed':
      return {
        label: 'تکمیل شد',
        chip: 'bg-emerald-500/15 text-emerald-200 border-emerald-400/30',
        dot: 'bg-emerald-300',
      }
    case 'failed':
      return {
        label: 'ناتمام',
        chip: 'bg-rose-500/15 text-rose-200 border-rose-400/30',
        dot: 'bg-rose-300',
      }
    case 'interrupted':
      return {
        label: 'متوقف شد',
        chip: 'bg-amber-500/15 text-amber-200 border-amber-400/30',
        dot: 'bg-amber-300',
      }
    case 'canceled':
      return {
        label: 'لغو شد',
        chip: 'bg-amber-500/15 text-amber-100 border-amber-400/25',
        dot: 'bg-amber-300',
      }
    default:
      return {
        label: status || 'نامشخص',
        chip: 'bg-slate-500/15 text-slate-200 border-slate-400/20',
        dot: 'bg-slate-300',
      }
  }
}

export function videoStatusMeta(status: string): StatusMeta {
  switch (status) {
    case 'pending':
      return {
        label: 'در صف',
        chip: 'bg-slate-500/15 text-slate-200 border-slate-400/20',
        dot: 'bg-slate-300',
      }
    case 'downloading':
      return {
        label: 'در حال دانلود',
        chip: 'bg-indigo-500/15 text-indigo-200 border-indigo-400/30',
        dot: 'bg-indigo-300 animate-pulse',
      }
    case 'done':
      return {
        label: 'دانلود شد',
        chip: 'bg-emerald-500/15 text-emerald-200 border-emerald-400/30',
        dot: 'bg-emerald-300',
      }
    case 'skipped':
      return {
        label: 'از قبل موجود بود',
        chip: 'bg-sky-500/15 text-sky-200 border-sky-400/30',
        dot: 'bg-sky-300',
      }
    case 'failed':
      return {
        label: 'خطا',
        chip: 'bg-rose-500/15 text-rose-200 border-rose-400/30',
        dot: 'bg-rose-300',
      }
    case 'canceled':
      return {
        label: 'لغو شد',
        chip: 'bg-amber-500/15 text-amber-100 border-amber-400/25',
        dot: 'bg-amber-300',
      }
    default:
      return {
        label: status || 'نامشخص',
        chip: 'bg-slate-500/15 text-slate-200 border-slate-400/20',
        dot: 'bg-slate-300',
      }
  }
}

export function logLevelClass(level: string): string {
  if (level === 'error') return 'text-rose-300'
  if (level === 'warning') return 'text-amber-300'
  return 'text-sky-200'
}

export function progressGradient(status: string): string {
  if (status === 'completed' || status === 'done') {
    return 'from-emerald-400 to-teal-400'
  }
  if (status === 'failed') return 'from-rose-400 to-orange-400'
  if (status === 'canceled' || status === 'interrupted') {
    return 'from-amber-400 to-orange-400'
  }
  if (status === 'skipped') return 'from-sky-400 to-cyan-400'
  return 'from-indigo-400 via-violet-400 to-fuchsia-400'
}
