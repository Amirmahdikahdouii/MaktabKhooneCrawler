<script setup lang="ts">
import { computed, nextTick, ref, watch } from 'vue'
import { translateError } from '../errors'
import {
  faNumber,
  faPercent,
  formatBytes,
  formatClock,
  formatDuration,
  formatSpeed,
  formatTimeOnly,
  jobStatusMeta,
  logLevelClass,
  progressGradient,
  videoStatusMeta,
} from '../format'
import type { JobDetail, VideoItem } from '../types'

const props = defineProps<{
  job: JobDetail
  actionPending: boolean
  exporting: boolean
}>()

const emit = defineEmits<{
  resume: []; cancel: []; start: [videoIds: number[]]; exportLinks: [videoId?: number]
}>()

const chosen = ref<number[]>([])
const dragging = ref<number | null>(null)
const byId = computed(() => new Map(props.job.videos.map((video) => [video.id, video])))
const plan = computed(() => chosen.value.map((id) => byId.value.get(id)!))
const chosenSet = computed(() => new Set(chosen.value))
const ranks = computed(() => new Map(props.job.download_video_ids?.map((id, index) => [id, index + 1])))

function toggleVideo(id: number) {
  chosen.value = chosenSet.value.has(id) ? chosen.value.filter((item) => item !== id) : [...chosen.value, id]
}

function moveVideo(fromId: number, toId: number) {
  const from = chosen.value.indexOf(fromId)
  const to = chosen.value.indexOf(toId)
  if (from < 0 || to < 0 || from === to || props.actionPending) return
  const next = [...chosen.value]
  next.splice(from, 1)
  next.splice(to, 0, fromId)
  chosen.value = next
}

function dragStart(event: DragEvent, id: number) {
  if (props.actionPending) return event.preventDefault()
  dragging.value = id
  event.dataTransfer?.setData('text/plain', String(id))
  if (event.dataTransfer) event.dataTransfer.effectAllowed = 'move'
}

function dropVideo(id: number) {
  if (dragging.value !== null) moveVideo(dragging.value, id)
  dragging.value = null
}

const logsOpen = ref(true)
const logsBox = ref<HTMLElement | null>(null)

const statusMeta = computed(() => jobStatusMeta(props.job.status))
const canResume = computed(() =>
  ['interrupted', 'failed', 'canceled'].includes(props.job.status),
)
const isActive = computed(() => ['running', 'queued'].includes(props.job.status))
watch(isActive, (active) => {
  if (active) chosen.value = []
})
const progressWidth = computed(() => {
  const value = Math.max(0, Math.min(100, props.job.progress || 0))
  if (value === 0 && isActive.value) return 2
  return value
})

interface VideoGroup {
  key: string
  order: number
  title: string
  videos: VideoItem[]
  done: number
}

const groups = computed<VideoGroup[]>(() => {
  const map = new Map<string, VideoGroup>()
  const videos = [...(props.job.videos || [])].sort((a, b) => a.position - b.position)
  for (const video of videos) {
    const key = `${video.chapter_order}-${video.chapter_title}`
    let group = map.get(key)
    if (!group) {
      group = {
        key,
        order: video.chapter_order,
        title: video.chapter_title,
        videos: [],
        done: 0,
      }
      map.set(key, group)
    }
    group.videos.push(video)
    if (['done', 'skipped'].includes(video.status)) group.done += 1
  }
  return [...map.values()].sort((a, b) => a.order - b.order)
})

function chapterLabel(order: number): string {
  return (order + 1).toLocaleString('fa-IR', {
    minimumIntegerDigits: 2,
    useGrouping: false,
  })
}

function videoSubtitle(video: VideoItem): string {
  if (video.status === 'downloading') {
    const parts = [faPercent(video.progress), formatBytes(video.downloaded_bytes)]
    if (video.speed_bps) parts.push(formatSpeed(video.speed_bps))
    return parts.join(' • ')
  }
  if (video.status === 'done' || video.status === 'skipped') {
    return formatBytes(video.total_bytes || video.downloaded_bytes)
  }
  if (video.status === 'failed') {
    return translateError(video.error_code, video.error || 'دانلود این ویدیو با خطا مواجه شد')
  }
  if (video.status === 'canceled') return 'دانلود این ویدیو لغو شد'
  return 'در انتظار شروع'
}

async function scrollLogsToBottom() {
  await nextTick()
  const el = logsBox.value
  if (el) el.scrollTop = el.scrollHeight
}

watch(
  () => props.job.logs.length,
  () => {
    if (logsOpen.value) void scrollLogsToBottom()
  },
)

watch(
  () => props.job.id,
  () => {
    if (logsOpen.value) void scrollLogsToBottom()
  },
)

function toggleLogs() {
  logsOpen.value = !logsOpen.value
  if (logsOpen.value) void scrollLogsToBottom()
}
</script>

<template>
  <section class="glass-card relative overflow-hidden rounded-3xl">
    <div
      class="pointer-events-none absolute -right-24 -top-24 h-64 w-64 rounded-full bg-indigo-500/10 blur-3xl"
    ></div>

    <div class="relative border-b border-white/[0.07] px-5 py-5 sm:px-6">
      <div class="flex flex-wrap items-start justify-between gap-4">
        <div class="min-w-0 flex-1">
          <div class="flex flex-wrap items-center gap-2">
            <span
              class="inline-flex items-center gap-1.5 rounded-full border px-2.5 py-1 text-[11px] font-medium"
              :class="statusMeta.chip"
            >
              <span class="h-1.5 w-1.5 rounded-full" :class="statusMeta.dot"></span>
              {{ statusMeta.label }}
            </span>
            <span
              class="rounded-full border border-white/10 bg-white/[0.04] px-2.5 py-1 text-[11px] text-slate-400"
            >
              دوره {{ faNumber(job.course_id, 0) }}
            </span>
          </div>
          <h2 class="mt-3 text-xl font-extrabold leading-9 text-white sm:text-2xl">
            {{ job.course_title }}
          </h2>
          <p
            dir="auto"
            class="mt-1.5 truncate text-left text-[11px] text-slate-500"
            :title="job.output_dir"
          >
            <span class="ml-1 inline-block align-middle text-slate-500">مسیر ذخیره:</span>
            <span class="font-mono text-slate-400">{{ job.output_dir }}</span>
          </p>
        </div>

        <div class="flex flex-wrap items-center gap-2">
          <button
            type="button"
            class="rounded-xl border border-white/10 px-3 py-2 text-xs text-indigo-200 hover:bg-white/10 disabled:opacity-50"
            :disabled="exporting"
            @click="emit('exportLinks')"
          >
            {{ exporting ? 'در حال دریافت لینک‌ها…' : 'خروجی همه لینک‌ها' }}
          </button>
          <button
            v-if="isActive"
            type="button"
            class="inline-flex h-10 items-center gap-2 rounded-xl border border-rose-400/25 bg-rose-500/10 px-4 text-xs font-bold text-rose-200 transition hover:border-rose-400/45 hover:bg-rose-500/15 disabled:cursor-not-allowed disabled:opacity-50"
            :disabled="actionPending"
            @click="emit('cancel')"
          >
            <svg
              class="h-4 w-4"
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              stroke-width="2"
              stroke-linecap="round"
              stroke-linejoin="round"
              aria-hidden="true"
            >
              <rect x="6" y="6" width="12" height="12" rx="2" />
            </svg>
            {{ job.status === 'queued' ? 'لغو' : 'توقف دانلود' }}
          </button>
          <button
            v-if="canResume"
            type="button"
            class="btn-primary inline-flex h-10 items-center gap-2 rounded-xl px-4 text-xs font-bold text-white disabled:cursor-not-allowed disabled:opacity-60"
            :disabled="actionPending"
            @click="emit('resume')"
          >
            <svg
              class="h-4 w-4"
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              stroke-width="2.2"
              stroke-linecap="round"
              stroke-linejoin="round"
              aria-hidden="true"
            >
              <path d="M8 5.5v13l10-6.5-10-6.5z" />
            </svg>
            ادامه دانلود
          </button>
        </div>
      </div>

      <div
        v-if="job.status === 'interrupted'"
        class="mt-4 flex items-start gap-2.5 rounded-2xl border border-amber-400/20 bg-amber-500/[0.08] px-3.5 py-3 text-xs leading-6 text-amber-100"
      >
        <svg
          class="mt-0.5 h-4 w-4 shrink-0"
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          stroke-width="2"
          stroke-linecap="round"
          stroke-linejoin="round"
          aria-hidden="true"
        >
          <circle cx="12" cy="12" r="9" />
          <path d="M12 8v5M12 16h.01" />
        </svg>
        <span>
          این دانلود پس از راه‌اندازی مجدد سرور متوقف شده است. با زدن «ادامه دانلود»، ویدیوهای
          تکمیل‌شده رد شده و بقیه از همان‌جا که مانده بود ادامه پیدا می‌کنند.
        </span>
      </div>

      <div
        v-if="job.error"
        class="mt-4 flex items-start gap-2.5 rounded-2xl border border-rose-400/20 bg-rose-500/[0.08] px-3.5 py-3 text-xs leading-6 text-rose-100"
      >
        <svg
          class="mt-0.5 h-4 w-4 shrink-0"
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          stroke-width="2"
          stroke-linecap="round"
          stroke-linejoin="round"
          aria-hidden="true"
        >
          <path d="M12 9v4M12 17h.01" />
          <path d="M10.3 4.3 2.8 17.5A1.7 1.7 0 0 0 4.3 20h15.4a1.7 1.7 0 0 0 1.5-2.5L13.7 4.3a2 2 0 0 0-3.4 0z" />
        </svg>
        <span>{{ job.error }}</span>
      </div>

      <div v-if="job.status !== 'ready'" class="mt-6">
        <div class="mb-2 flex items-end justify-between gap-3">
          <div>
            <p class="text-sm font-bold text-slate-100">پیشرفت کلی</p>
            <p class="mt-0.5 text-[11px] text-slate-400">
              {{ faNumber(job.completed_videos, 0) }} از {{ faNumber(job.total_videos, 0) }}
              ویدیو آماده شده
            </p>
          </div>
          <span class="text-2xl font-extrabold text-gradient">{{ faPercent(job.progress) }}</span>
        </div>
        <div class="relative h-3 overflow-hidden rounded-full bg-white/[0.06]">
          <div
            class="relative h-full rounded-full bg-gradient-to-l transition-[width] duration-700 ease-out"
            :class="progressGradient(job.status)"
            :style="{ width: `${progressWidth}%` }"
          >
            <div
              v-if="isActive"
              class="progress-shimmer absolute inset-0 rounded-full opacity-70"
            ></div>
          </div>
        </div>
      </div>

      <div v-if="job.status !== 'ready'" class="mt-6 grid grid-cols-2 gap-3 xl:grid-cols-4">
        <div class="glass-soft rounded-2xl px-4 py-3.5">
          <p class="text-[11px] text-slate-400">ویدیوهای آماده</p>
          <p class="mt-1.5 text-lg font-extrabold text-white">
            {{ faNumber(job.completed_videos, 0) }}
            <span class="text-sm font-medium text-slate-500">/ {{ faNumber(job.total_videos, 0) }}</span>
          </p>
          <p class="mt-1 text-[10px] text-slate-500">
            {{ faNumber(job.downloaded_videos, 0) }} دانلود شده
            <span v-if="job.skipped_videos > 0">
              • {{ faNumber(job.skipped_videos, 0) }} از قبل موجود
            </span>
          </p>
        </div>
        <div class="glass-soft rounded-2xl px-4 py-3.5">
          <p class="text-[11px] text-slate-400">حجم دانلود شده</p>
          <p class="mt-1.5 text-lg font-extrabold text-white">
            {{ formatBytes(job.downloaded_bytes) }}
          </p>
          <p class="mt-1 text-[10px] text-slate-500">
            {{ job.total_bytes ? `از ${formatBytes(job.total_bytes)}` : 'حجم کل هنوز مشخص نیست' }}
          </p>
        </div>
        <div class="glass-soft rounded-2xl px-4 py-3.5">
          <p class="text-[11px] text-slate-400">سرعت لحظه‌ای</p>
          <p class="mt-1.5 text-lg font-extrabold text-white">
            {{ formatSpeed(job.speed_bps) }}
          </p>
          <p class="mt-1 text-[10px] text-slate-500">
            {{
              isActive
                ? `${faNumber(job.downloading_videos, 0)} ویدیو در حال دانلود`
                : 'در حال حاضر متوقف است'
            }}
          </p>
        </div>
        <div class="glass-soft rounded-2xl px-4 py-3.5">
          <p class="text-[11px] text-slate-400">زمان ثبت</p>
          <p class="mt-1.5 text-lg font-extrabold text-white">
            {{ formatClock(job.created_at) }}
          </p>
          <p class="mt-1 text-[10px] text-slate-500">
            {{ job.finished_at ? `پایان: ${formatClock(job.finished_at)}` : 'در جریان' }}
          </p>
        </div>
      </div>
    </div>

    <div class="relative px-5 py-5 sm:px-6">
      <fieldset v-if="!isActive" :disabled="actionPending" class="mb-5 rounded-2xl border border-indigo-400/20 bg-indigo-500/5 p-4">
        <legend class="px-2 text-sm font-bold text-indigo-100">برنامه دانلود</legend>
        <p class="mb-3 text-xs leading-6 text-slate-300">
          ویدیوها را از فهرست پایین انتخاب کن. برای تغییر ترتیب، آن‌ها را بکش و رها کن یا از دکمه‌های بالا و پایین استفاده کن.
        </p>
        <ol v-if="plan.length" role="list" aria-label="ترتیب دانلود" class="mb-3 space-y-1.5">
          <li
            v-for="(video, index) in plan"
            :key="video.id"
            draggable="true"
            class="flex flex-wrap items-center gap-2 rounded-lg border border-white/10 bg-slate-950/50 px-2 py-1.5 text-xs"
            :class="dragging === video.id ? 'opacity-50' : 'cursor-grab'"
            @dragstart="dragStart($event, video.id)"
            @dragend="dragging = null"
            @dragover.prevent
            @drop.prevent="dropVideo(video.id)"
          >
            <span aria-hidden="true" class="text-indigo-300">⠿ {{ faNumber(index + 1, 0) }}</span>
            <span class="min-w-0 flex-1 break-words">{{ video.lesson_title }} <span class="text-slate-400">· {{ video.chapter_title }}</span></span>
            <button type="button" :disabled="index === 0" :aria-label="`بالاتر: ${video.lesson_title}`" class="px-2 py-1 text-indigo-200 disabled:opacity-30" @click="moveVideo(video.id, chosen[index - 1])">↑</button>
            <button type="button" :disabled="index === plan.length - 1" :aria-label="`پایین‌تر: ${video.lesson_title}`" class="px-2 py-1 text-indigo-200 disabled:opacity-30" @click="moveVideo(video.id, chosen[index + 1])">↓</button>
          </li>
        </ol>
        <div class="flex flex-wrap items-center gap-2">
          <button type="button" class="btn-primary rounded-xl px-4 py-2 text-xs font-bold text-white disabled:opacity-50" :disabled="!plan.length" @click="emit('start', [...chosen])">
            دانلود ویدیوهای انتخاب‌شده
          </button>
          <button type="button" class="rounded-lg px-2 py-2 text-xs text-indigo-200 hover:bg-white/10" @click="chosen = [...chosen, ...job.videos.filter(video => !chosenSet.has(video.id)).map(video => video.id)]">انتخاب همه</button>
          <button v-if="plan.length" type="button" class="rounded-lg px-2 py-2 text-xs text-slate-300 hover:bg-white/10" @click="chosen = []">پاک کردن انتخاب‌ها</button>
        </div>
      </fieldset>
      <div class="mb-3 flex items-center justify-between">
        <h3 class="text-sm font-bold text-white">ویدیوهای دوره</h3>
        <span class="text-[11px] text-slate-500">
          {{ faNumber(groups.length, 0) }} فصل
        </span>
      </div>

      <div v-if="groups.length === 0" class="rounded-2xl border border-dashed border-white/10 px-4 py-8 text-center text-xs text-slate-400">
        ویدیویی برای این دوره ثبت نشده است.
      </div>

      <div v-else class="space-y-4">
        <div
          v-for="group in groups"
          :key="group.key"
          class="overflow-hidden rounded-2xl border border-white/[0.07] bg-slate-950/30"
        >
          <div
            class="flex items-center justify-between gap-3 border-b border-white/[0.06] bg-white/[0.025] px-4 py-3"
          >
            <div class="flex min-w-0 items-center gap-2.5">
              <span
                class="flex h-7 min-w-9 shrink-0 items-center justify-center rounded-lg bg-indigo-500/15 px-2 text-[11px] font-bold text-indigo-200"
              >
                فصل {{ chapterLabel(group.order) }}
              </span>
              <p class="truncate text-[13px] font-bold text-slate-200">{{ group.title }}</p>
            </div>
            <span class="shrink-0 text-[11px] text-slate-400">
              {{ faNumber(group.done, 0) }} / {{ faNumber(group.videos.length, 0) }}
            </span>
          </div>

          <ul class="divide-y divide-white/[0.05]">
            <li v-for="video in group.videos" :key="video.id" class="px-4 py-3.5">
              <div class="flex items-start gap-3">
                <input
                  v-if="!isActive"
                  type="checkbox"
                  class="mt-1.5 h-4 w-4 shrink-0 accent-indigo-500"
                  :aria-label="video.lesson_title"
                  :checked="chosenSet.has(video.id)"
                  :disabled="actionPending"
                  @change="toggleVideo(video.id)"
                />
                <span
                  class="mt-1.5 h-2 w-2 shrink-0 rounded-full"
                  :class="videoStatusMeta(video.status).dot"
                ></span>
                <div class="min-w-0 flex-1">
                  <div class="flex flex-wrap items-start justify-between gap-2">
                    <p class="min-w-0 flex-1 text-[13px] font-medium leading-6 text-slate-100">
                      {{ video.lesson_title }}
                    </p>
                    <span
                      class="inline-flex shrink-0 items-center rounded-full border px-2 py-0.5 text-[10px] font-medium"
                      :class="videoStatusMeta(video.status).chip"
                    >
                      {{ video.status === 'pending' && job.status === 'ready'
                        ? 'آماده انتخاب'
                        : video.status === 'pending' && job.download_video_ids && !ranks.has(video.id)
                          ? 'در این نوبت انتخاب نشده'
                          : videoStatusMeta(video.status).label }}
                    </span>
                  </div>

                  <div class="mt-1 flex flex-wrap items-center gap-x-3 gap-y-1 text-[11px] text-slate-400">
                    <span v-if="ranks.has(video.id)">نوبت {{ faNumber(ranks.get(video.id)!, 0) }}</span>
                    <button type="button" class="rounded px-1 py-1 text-indigo-200 hover:bg-white/10 disabled:opacity-50" :aria-label="`خروجی لینک: ${video.lesson_title}`" :disabled="exporting" @click="emit('exportLinks', video.id)">خروجی لینک</button>
                    <span class="inline-flex items-center gap-1">
                      <svg
                        class="h-3 w-3"
                        viewBox="0 0 24 24"
                        fill="none"
                        stroke="currentColor"
                        stroke-width="2"
                        stroke-linecap="round"
                        stroke-linejoin="round"
                        aria-hidden="true"
                      >
                        <circle cx="12" cy="12" r="9" />
                        <path d="M12 7v5l3 2" />
                      </svg>
                      {{ formatDuration(video.duration_seconds) }}
                    </span>
                    <span :class="video.status === 'failed' ? 'text-rose-300' : ''">
                      {{ videoSubtitle(video) }}
                    </span>
                  </div>

                  <div
                    v-if="video.status === 'downloading'"
                    class="mt-2 h-1.5 overflow-hidden rounded-full bg-white/[0.07]"
                  >
                    <div
                      class="h-full rounded-full bg-gradient-to-l from-indigo-400 via-violet-400 to-fuchsia-400 transition-[width] duration-500"
                      :style="{ width: `${Math.max(2, Math.min(100, video.progress || 0))}%` }"
                    ></div>
                  </div>
                </div>
              </div>
            </li>
          </ul>
        </div>
      </div>
    </div>

    <div class="relative border-t border-white/[0.07] px-5 py-5 sm:px-6">
      <div class="flex items-center justify-between gap-3">
        <div class="flex items-center gap-2">
          <span class="flex h-8 w-8 items-center justify-center rounded-xl bg-white/[0.05] text-slate-300">
            <svg
              class="h-4 w-4"
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              stroke-width="2"
              stroke-linecap="round"
              stroke-linejoin="round"
              aria-hidden="true"
            >
              <path d="M4 6h16M4 12h16M4 18h12" />
            </svg>
          </span>
          <h3 class="text-sm font-bold text-white">گزارش زنده</h3>
          <span class="rounded-full border border-white/10 bg-white/5 px-2 py-0.5 text-[10px] text-slate-400">
            {{ faNumber(job.logs.length, 0) }} خط
          </span>
        </div>
        <button
          type="button"
          class="inline-flex items-center gap-1 rounded-lg border border-white/10 bg-white/[0.03] px-2.5 py-1.5 text-[11px] text-slate-300 transition hover:border-white/20 hover:text-white"
          @click="toggleLogs"
        >
          {{ logsOpen ? 'بستن گزارش' : 'نمایش گزارش' }}
          <svg
            class="h-3.5 w-3.5 transition-transform"
            :class="{ 'rotate-180': logsOpen }"
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            stroke-width="2"
            stroke-linecap="round"
            stroke-linejoin="round"
            aria-hidden="true"
          >
            <path d="m6 9 6 6 6-6" />
          </svg>
        </button>
      </div>

      <div
        v-if="logsOpen"
        ref="logsBox"
        dir="ltr"
        class="scroll-thin mt-3 h-64 overflow-y-auto rounded-2xl border border-white/[0.06] bg-black/45 p-3.5 text-left font-mono text-[11px] leading-6"
      >
        <p v-if="job.logs.length === 0" class="text-slate-500">هنوز گزارشی ثبت نشده است…</p>
        <div v-for="line in job.logs" :key="line.id" class="flex items-start gap-2">
          <span class="shrink-0 text-slate-600">{{ formatTimeOnly(line.ts) }}</span>
          <span class="shrink-0" :class="logLevelClass(line.level)">
            {{ line.level === 'error' ? '✕' : line.level === 'warning' ? '!' : '›' }}
          </span>
          <span dir="auto" class="min-w-0 break-words text-slate-200" :class="logLevelClass(line.level)">
            {{ line.message }}
          </span>
        </div>
      </div>
    </div>
  </section>
</template>
