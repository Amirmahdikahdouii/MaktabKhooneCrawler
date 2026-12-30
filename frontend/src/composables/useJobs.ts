import { onBeforeUnmount, ref } from 'vue'
import { cancelJob, createJob, fetchJob, fetchJobs, resumeJob } from '../api'
import { translateError } from '../errors'
import type { CreateJobPayload, JobDetail, JobSummary, LogLine, VideoItem } from '../types'

function messageOf(error: unknown): string {
  if (error instanceof Error) return error.message
  return 'خطای ناشناخته'
}

export function useJobs() {
  const jobs = ref<JobSummary[]>([])
  const selectedId = ref<string | null>(null)
  const detail = ref<JobDetail | null>(null)
  const loadingJobs = ref(false)
  const selecting = ref(false)
  const creating = ref(false)
  const actionPending = ref(false)
  const errorMessage = ref<string | null>(null)

  const eventSources = new Map<string, EventSource>()
  let errorTimer: ReturnType<typeof setTimeout> | null = null

  function showError(message: string) {
    errorMessage.value = message
    if (errorTimer) clearTimeout(errorTimer)
    errorTimer = setTimeout(() => {
      errorMessage.value = null
    }, 9000)
  }

  function dismissError() {
    errorMessage.value = null
    if (errorTimer) {
      clearTimeout(errorTimer)
      errorTimer = null
    }
  }

  function mergeSummary(job: JobSummary) {
    const index = jobs.value.findIndex((item) => item.id === job.id)
    if (index >= 0) {
      const next = jobs.value.slice()
      next[index] = { ...next[index], ...job }
      jobs.value = next
    } else {
      jobs.value = [job, ...jobs.value]
    }
  }

  function applyJobSummary(job: JobSummary) {
    mergeSummary(job)
    if (!detail.value || detail.value.id !== job.id) return
    detail.value = {
      ...detail.value,
      ...job,
      videos: detail.value.videos,
      logs: detail.value.logs,
    }
  }

  function applyVideo(video: VideoItem) {
    if (!detail.value || detail.value.id !== video.job_id) return
    const index = detail.value.videos.findIndex((item) => item.id === video.id)
    if (index < 0) return
    const videos = detail.value.videos.slice()
    videos[index] = video
    detail.value = { ...detail.value, videos }
  }

  function appendLog(line: LogLine) {
    if (!detail.value || detail.value.id !== line.job_id) return
    if (detail.value.logs.some((item) => item.id === line.id)) return
    const logs = [...detail.value.logs, line]
    if (logs.length > 800) logs.splice(0, logs.length - 800)
    detail.value = { ...detail.value, logs }
  }

  function closeEvents(jobId?: string) {
    if (jobId) {
      const source = eventSources.get(jobId)
      if (source) {
        source.close()
        eventSources.delete(jobId)
      }
      return
    }
    for (const source of eventSources.values()) source.close()
    eventSources.clear()
  }

  function closeInactiveEvents() {
    for (const [jobId, source] of eventSources) {
      if (jobId === selectedId.value) continue
      const job = jobs.value.find((item) => item.id === jobId)
      if (!job || !['running', 'queued'].includes(job.status)) {
        source.close()
        eventSources.delete(jobId)
      }
    }
  }

  function connectEvents(jobId: string) {
    if (eventSources.has(jobId)) return
    const source = new EventSource(`/api/jobs/${jobId}/events`)
    eventSources.set(jobId, source)

    source.addEventListener('snapshot', (event) => {
      if (selectedId.value !== jobId) return
      const data = JSON.parse((event as MessageEvent).data) as JobDetail
      detail.value = data
      mergeSummary(data)
    })
    source.addEventListener('job', (event) => {
      const data = JSON.parse((event as MessageEvent).data) as JobSummary
      if (selectedId.value === jobId) {
        applyJobSummary(data)
      } else {
        mergeSummary(data)
      }
      if (!['running', 'queued'].includes(data.status) && selectedId.value !== jobId) {
        closeEvents(jobId)
      }
    })
    source.addEventListener('video', (event) => {
      if (selectedId.value !== jobId) return
      const data = JSON.parse((event as MessageEvent).data) as VideoItem
      applyVideo(data)
    })
    source.addEventListener('log', (event) => {
      if (selectedId.value !== jobId) return
      const data = JSON.parse((event as MessageEvent).data) as LogLine
      appendLog(data)
    })
    source.addEventListener('alert', (event) => {
      const data = JSON.parse((event as MessageEvent).data) as {
        code?: string
        message?: string
      }
      showError(translateError(data.code, data.message || 'خطای ناشناخته'))
    })
    source.onerror = () => {
      // EventSource reconnects automatically; the next snapshot restores state.
    }
  }

  async function refreshJobs() {
    loadingJobs.value = true
    try {
      jobs.value = await fetchJobs()
    } catch (error) {
      showError(messageOf(error))
    } finally {
      loadingJobs.value = false
    }
  }

  async function selectJob(jobId: string) {
    if (selectedId.value === jobId && detail.value?.id === jobId) return
    selectedId.value = jobId
    selecting.value = true
    detail.value = null
    closeInactiveEvents()
    try {
      const data = await fetchJob(jobId)
      if (selectedId.value !== jobId) return
      detail.value = data
      mergeSummary(data)
      connectEvents(jobId)
    } catch (error) {
      showError(messageOf(error))
    } finally {
      if (selectedId.value === jobId) selecting.value = false
    }
  }

  async function submitJob(payload: CreateJobPayload): Promise<JobDetail | null> {
    creating.value = true
    dismissError()
    try {
      const created = await createJob(payload)
      selectedId.value = created.id
      detail.value = created
      selecting.value = false
      mergeSummary(created)
      connectEvents(created.id)
      fetchJobs()
        .then((list) => {
          jobs.value = list
        })
        .catch(() => undefined)
      return created
    } catch (error) {
      showError(messageOf(error))
      return null
    } finally {
      creating.value = false
    }
  }

  async function resumeSelected() {
    const jobId = selectedId.value
    if (!jobId) return
    actionPending.value = true
    dismissError()
    try {
      const updated = await resumeJob(jobId)
      if (selectedId.value !== jobId) return
      detail.value = updated
      mergeSummary(updated)
      if (!eventSources.has(jobId)) connectEvents(jobId)
    } catch (error) {
      showError(messageOf(error))
    } finally {
      actionPending.value = false
    }
  }

  async function cancelSelected() {
    const jobId = selectedId.value
    if (!jobId) return
    actionPending.value = true
    dismissError()
    try {
      const updated = await cancelJob(jobId)
      if (selectedId.value !== jobId) return
      detail.value = updated
      mergeSummary(updated)
    } catch (error) {
      showError(messageOf(error))
    } finally {
      actionPending.value = false
    }
  }

  async function init() {
    await refreshJobs()
    const preferred =
      jobs.value.find((job) => job.status === 'running') || jobs.value[0]
    if (preferred) {
      await selectJob(preferred.id)
    }
  }

  onBeforeUnmount(() => {
    closeEvents()
    if (errorTimer) clearTimeout(errorTimer)
  })

  return {
    jobs,
    selectedId,
    detail,
    loadingJobs,
    selecting,
    creating,
    actionPending,
    errorMessage,
    init,
    selectJob,
    submitJob,
    resumeSelected,
    cancelSelected,
    dismissError,
  }
}
