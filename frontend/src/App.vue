<script setup lang="ts">
import { onMounted } from 'vue'
import AppHeader from './components/AppHeader.vue'
import ErrorToast from './components/ErrorToast.vue'
import JobPanel from './components/JobPanel.vue'
import JobSidebar from './components/JobSidebar.vue'
import NewJobCard from './components/NewJobCard.vue'
import { useJobs } from './composables/useJobs'

const {
  jobs,
  selectedId,
  detail,
  loadingJobs,
  selecting,
  creating,
  actionPending,
  exporting,
  errorMessage,
  init,
  selectJob,
  submitJob,
  resumeSelected,
  startSelected,
  cancelSelected,
  removeCourse,
  exportSelected,
  dismissError,
} = useJobs()

onMounted(() => {
  void init()
})
</script>

<template>
  <div class="relative min-h-screen overflow-hidden bg-[#060915] text-slate-100">
    <div class="pointer-events-none absolute inset-0 bg-noise"></div>
    <div class="pointer-events-none absolute inset-0 grid-lines"></div>
    <div
      class="pointer-events-none absolute -top-40 left-1/2 h-[520px] w-[860px] -translate-x-1/2 rounded-full bg-indigo-600/20 blur-[140px]"
    ></div>
    <div
      class="pointer-events-none absolute bottom-[-220px] right-[-120px] h-[460px] w-[460px] rounded-full bg-fuchsia-600/10 blur-[130px]"
    ></div>

    <div class="relative z-10 mx-auto flex min-h-screen w-full max-w-7xl flex-col px-4 pb-10 pt-6 sm:px-6 lg:px-8">
      <AppHeader :job-count="jobs.length" />

      <main class="mt-7 flex-1 space-y-7">
        <NewJobCard :loading="creating" @submit="submitJob" />

        <div class="grid grid-cols-1 items-start gap-6 lg:grid-cols-[320px_minmax(0,1fr)]">
          <JobSidebar
            :jobs="jobs"
            :selected-id="selectedId"
            :loading="loadingJobs"
            :action-pending="actionPending"
            @select="selectJob"
            @remove="removeCourse"
          />

          <div class="min-w-0">
            <JobPanel
              v-if="detail"
              :key="detail.id"
              :job="detail"
              :action-pending="actionPending"
              :exporting="exporting"
              @resume="resumeSelected"
              @start="startSelected"
              @cancel="cancelSelected"
              @export-links="exportSelected"
            />

            <div
              v-else-if="selecting"
              class="glass-card flex min-h-[320px] flex-col items-center justify-center rounded-3xl px-6 py-14 text-center"
            >
              <svg class="h-8 w-8 animate-spin text-indigo-300" viewBox="0 0 24 24" fill="none" aria-hidden="true">
                <circle class="opacity-20" cx="12" cy="12" r="10" stroke="currentColor" stroke-width="4" />
                <path class="opacity-80" fill="currentColor" d="M4 12a8 8 0 0 1 8-8v4a4 4 0 0 0-4 4H4z" />
              </svg>
              <p class="mt-4 text-sm text-slate-300">در حال بارگذاری وضعیت دانلود…</p>
            </div>

            <div
              v-else
              class="glass-card flex min-h-[320px] flex-col items-center justify-center rounded-3xl px-6 py-14 text-center"
            >
              <div class="relative flex h-16 w-16 items-center justify-center rounded-3xl bg-gradient-to-br from-indigo-500/20 to-fuchsia-500/15 text-indigo-200">
                <div class="absolute inset-0 rounded-3xl ring-1 ring-white/10"></div>
                <svg
                  class="h-7 w-7"
                  viewBox="0 0 24 24"
                  fill="none"
                  stroke="currentColor"
                  stroke-width="1.8"
                  stroke-linecap="round"
                  stroke-linejoin="round"
                  aria-hidden="true"
                >
                  <path d="M12 4v11" />
                  <path d="m7.5 11 4.5 4.5 4.5-4.5" />
                  <path d="M5 19.5h14" />
                </svg>
              </div>
              <h3 class="mt-4 text-base font-bold text-white">آماده دانلود</h3>
              <p class="mt-2 max-w-sm text-xs leading-6 text-slate-400">
                لینک دوره‌ات را در کادر بالا وارد کن تا فهرست ویدیوها نمایش داده شود. می‌توانی وضعیت زنده
                هر ویدیو، سرعت، حجم و گزارش‌ها را همین‌جا دنبال کنی.
              </p>
            </div>
          </div>
        </div>
      </main>

      <footer class="mt-10 flex flex-wrap items-center justify-between gap-2 border-t border-white/[0.06] pt-5 text-[11px] text-slate-500">
        <span>مکتب‌خونه دانلود • همه‌چیز به‌صورت محلی روی سیستم شما اجرا می‌شود</span>
        <span class="inline-flex items-center gap-1.5">
          <span class="h-1.5 w-1.5 rounded-full bg-indigo-400"></span>
          دانلود با کیفیت اصلی • ذخیره‌سازی MP4
        </span>
      </footer>
    </div>

    <ErrorToast v-if="errorMessage" :message="errorMessage" @close="dismissError" />
  </div>
</template>
