export interface VideoItem {
  id: number
  job_id: string
  position: number
  unit_id: number
  chapter_title: string
  chapter_order: number
  lesson_title: string
  lesson_order: number
  duration_seconds: number
  output_path: string
  status: string
  progress: number
  downloaded_bytes: number
  total_bytes: number | null
  speed_bps: number | null
  error: string | null
  error_code: string | null
  created_at: string | null
  updated_at: string | null
}

export interface LogLine {
  id: number
  job_id: string
  ts: string | null
  level: string
  message: string
  unit_id: number | null
}

export interface JobSummary {
  id: string
  course_id: number
  course_title: string
  course_url: string
  output_dir: string
  status: string
  force: boolean
  download_video_ids: number[] | null
  error: string | null
  total_videos: number
  downloaded_videos: number
  skipped_videos: number
  failed_videos: number
  canceled_videos: number
  downloading_videos: number
  pending_videos: number
  completed_videos: number
  progress: number
  downloaded_bytes: number
  total_bytes: number | null
  speed_bps: number | null
  created_at: string | null
  started_at: string | null
  finished_at: string | null
  updated_at: string | null
}

export interface JobDetail extends JobSummary {
  videos: VideoItem[]
  logs: LogLine[]
}

export interface CreateJobPayload {
  course_url: string
  force?: boolean
}

export interface VideoLink {
  id: number
  title: string
  chapter: string
  kind: string
  url: string
}
