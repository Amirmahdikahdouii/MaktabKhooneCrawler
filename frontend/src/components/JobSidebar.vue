<script setup lang="ts">
import { faPercent, formatClock, jobStatusMeta, progressGradient } from '../format'
import type { JobSummary } from '../types'

defineProps<{
  jobs: JobSummary[]
  selectedId: string | null
  loading: boolean
  actionPending: boolean
}>()

const emit = defineEmits<{ select: [jobId: string]; remove: [jobId: string] }>()
</script>

<template>
  <aside class="glass-card flex h-fit flex-col rounded-3xl p-4 lg:sticky lg:top-6">
    <div class="flex items-center justify-between px-1.5 pb-3">
      <div class="flex items-center gap-2">
        <span class="flex h-8 w-8 items-center justify-center rounded-xl bg-white/[0.06] text-indigo-200">
          <svg
            class="h-4.5 w-4.5"
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            stroke-width="2"
            stroke-linecap="round"
            stroke-linejoin="round"
            aria-hidden="true"
          >
            <path d="M4 6h16M4 12h16M4 18h10" />
          </svg>
        </span>
        <h3 class="text-sm font-bold text-white">دوره‌ها</h3>
      </div>
      <span
        class="rounded-full border border-white/10 bg-white/5 px-2.5 py-0.5 text-[11px] font-medium text-slate-300"
      >
        {{ jobs.length.toLocaleString('fa-IR') }}
      </span>
    </div>

    <div v-if="loading && jobs.length === 0" class="space-y-2.5">
      <div v-for="index in 3" :key="index" class="h-24 animate-pulse rounded-2xl bg-white/[0.04]"></div>
    </div>

    <div
      v-else-if="jobs.length === 0"
      class="rounded-2xl border border-dashed border-white/10 px-4 py-8 text-center"
    >
      <div class="mx-auto flex h-11 w-11 items-center justify-center rounded-2xl bg-white/[0.05] text-slate-400">
        <svg
          class="h-5 w-5"
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          stroke-width="1.8"
          stroke-linecap="round"
          stroke-linejoin="round"
          aria-hidden="true"
        >
          <path d="M4 6.5A2.5 2.5 0 0 1 6.5 4h11A2.5 2.5 0 0 1 20 6.5v11a2.5 2.5 0 0 1-2.5 2.5h-11A2.5 2.5 0 0 1 4 17.5z" />
          <path d="M9 10h6M9 14h4" />
        </svg>
      </div>
      <p class="mt-3 text-sm font-medium text-slate-300">هنوز دوره‌ای ثبت نشده</p>
      <p class="mt-1 text-xs leading-6 text-slate-500">
        لینک دوره را در بالا وارد کن تا فهرست ویدیوهای آن نمایش داده شود.
      </p>
    </div>

    <div v-else class="scroll-thin -mx-1 flex max-h-[540px] flex-col gap-2 overflow-y-auto px-1">
      <div v-for="job in jobs" :key="job.id" class="pb-1">
      <button
        type="button"
        class="group relative w-full overflow-hidden rounded-2xl border p-3.5 text-right transition"
        :class="
          selectedId === job.id
            ? 'border-indigo-400/40 bg-gradient-to-br from-indigo-500/[0.16] to-fuchsia-500/[0.07] shadow-lg shadow-indigo-950/40'
            : 'border-white/[0.07] bg-white/[0.025] hover:border-white/15 hover:bg-white/[0.045]'
        "
        @click="emit('select', job.id)"
      >
        <div class="flex items-start justify-between gap-2">
          <p class="line-clamp-2 flex-1 text-[13px] font-bold leading-6 text-slate-100">
            {{ job.course_title }}
          </p>
          <span
            class="mt-0.5 inline-flex shrink-0 items-center gap-1.5 rounded-full border px-2 py-0.5 text-[10px] font-medium"
            :class="jobStatusMeta(job.status).chip"
          >
            <span class="h-1.5 w-1.5 rounded-full" :class="jobStatusMeta(job.status).dot"></span>
            {{ jobStatusMeta(job.status).label }}
          </span>
        </div>

        <div class="mt-3 flex items-center justify-between text-[11px] text-slate-400">
          <span>
            {{ job.completed_videos.toLocaleString('fa-IR') }} از
            {{ job.total_videos.toLocaleString('fa-IR') }} ویدیو
          </span>
          <span class="font-bold text-slate-200">{{ faPercent(job.progress) }}</span>
        </div>
        <div class="mt-2 h-1.5 overflow-hidden rounded-full bg-white/[0.07]">
          <div
            class="h-full rounded-full bg-gradient-to-l transition-[width] duration-500"
            :class="progressGradient(job.status)"
            :style="{ width: `${Math.max(2, Math.min(100, job.progress || 0))}%` }"
          ></div>
        </div>

        <div class="mt-2.5 flex items-center justify-between text-[10px] text-slate-500">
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
            {{ formatClock(job.created_at) }}
          </span>
          <span v-if="job.failed_videos > 0" class="text-rose-300">
            {{ job.failed_videos.toLocaleString('fa-IR') }} خطا
          </span>
        </div>
      </button>
      <button
        v-if="!['queued', 'running'].includes(job.status)"
        type="button"
        class="mt-1 rounded-lg px-3 py-1.5 text-xs text-rose-300 hover:bg-rose-500/10 disabled:opacity-50"
        :disabled="actionPending"
        :aria-label="`حذف دوره: ${job.course_title}`"
        @click="emit('remove', job.id)"
      >
        حذف دوره
      </button>
      </div>
    </div>
  </aside>
</template>
