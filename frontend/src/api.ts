import { translateError } from './errors'
import type { CreateJobPayload, JobDetail, JobSummary, VideoLink } from './types'

async function parseError(response: Response): Promise<string> {
  try {
    const data = await response.json()
    const code = typeof data?.code === 'string' ? data.code : undefined
    if (typeof data?.detail === 'string') return translateError(code, data.detail)
    if (Array.isArray(data?.detail)) {
      const message = data.detail
        .map((item: { msg?: string }) => item.msg || '')
        .filter(Boolean)
        .join('، ')
      return translateError(code, message)
    }
  } catch {
    // ignore non-JSON bodies
  }
  return `خطای سرور (${response.status})`
}

async function request<T>(url: string, init?: RequestInit): Promise<T> {
  let response: Response
  try {
    response = await fetch(url, {
      ...init,
      headers: {
        'Content-Type': 'application/json',
        ...(init?.headers || {}),
      },
    })
  } catch {
    throw new Error('ارتباط با سرور برقرار نشد. مطمئن شوید سرور در حال اجراست.')
  }
  if (!response.ok) {
    throw new Error(await parseError(response))
  }
  return (response.status === 204 ? undefined : await response.json()) as T
}

export async function fetchJobs(): Promise<JobSummary[]> {
  const data = await request<{ jobs: JobSummary[] }>('/api/jobs')
  return data.jobs
}

export async function fetchJob(jobId: string): Promise<JobDetail> {
  return request<JobDetail>(`/api/jobs/${jobId}`)
}

export async function extractCourseVideos(payload: CreateJobPayload): Promise<JobDetail> {
  return request<JobDetail>('/api/jobs/extract', {
    method: 'POST',
    body: JSON.stringify(payload),
  })
}

export function startJob(jobId: string, videoIds: number[]): Promise<JobDetail> {
  return request<JobDetail>(`/api/jobs/${jobId}/start`, {
    method: 'POST',
    body: JSON.stringify({ video_ids: videoIds }),
  })
}

export function deleteJob(jobId: string): Promise<void> {
  return request<void>(`/api/jobs/${jobId}`, { method: 'DELETE' })
}

export function fetchVideoLinks(jobId: string, videoId?: number): Promise<{
  videos: VideoLink[]
  unavailable?: { id: number; title: string; error: string }[]
}> {
  const query = videoId === undefined ? '' : `?video_id=${videoId}`
  return request(`/api/jobs/${jobId}/links${query}`)
}

export async function resumeJob(jobId: string): Promise<JobDetail> {
  return request<JobDetail>(`/api/jobs/${jobId}/resume`, { method: 'POST' })
}

export async function cancelJob(jobId: string): Promise<JobDetail> {
  return request<JobDetail>(`/api/jobs/${jobId}/cancel`, { method: 'POST' })
}
