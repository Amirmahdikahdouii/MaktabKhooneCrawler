<script setup lang="ts">
defineProps<{ jobCount: number }>()
</script>

<template>
  <header class="flex items-center justify-between gap-4">
    <div class="flex items-center gap-3.5">
      <div
        class="relative flex h-12 w-12 items-center justify-center rounded-2xl bg-gradient-to-br from-indigo-500 via-violet-500 to-fuchsia-500 shadow-lg shadow-indigo-500/30"
      >
        <div class="absolute inset-0 rounded-2xl ring-1 ring-white/25"></div>
        <svg
          class="h-6 w-6 text-white"
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          stroke-width="2.2"
          stroke-linecap="round"
          stroke-linejoin="round"
          aria-hidden="true"
        >
          <path d="M12 4v11" />
          <path d="m7.5 11 4.5 4.5 4.5-4.5" />
          <path d="M5 19.5h14" />
        </svg>
      </div>
      <div>
        <div class="flex items-center gap-2">
          <h2 class="text-lg font-extrabold tracking-tight text-white sm:text-xl">مکتب‌خونه دانلود</h2>
          <span
            class="rounded-full border border-white/10 bg-white/5 px-2 py-0.5 text-[10px] font-medium text-slate-300"
          >
            نسخه ۱.۰
          </span>
        </div>
        <p class="mt-0.5 text-xs text-slate-400 sm:text-sm">
          دانلودر دوره‌های ویدیویی مکتب‌خونه
        </p>
      </div>
    </div>

    <div class="flex items-center gap-2">
      <span
        class="hidden items-center gap-2 rounded-full border border-emerald-400/20 bg-emerald-400/10 px-3 py-1.5 text-xs font-medium text-emerald-200 sm:inline-flex"
      >
        <span class="h-1.5 w-1.5 rounded-full bg-emerald-300 shadow-[0_0_10px_rgba(110,231,183,0.9)]"></span>
        متصل به سرور محلی
      </span>
      <span
        class="inline-flex items-center gap-1.5 rounded-full border border-white/10 bg-white/5 px-3 py-1.5 text-xs text-slate-300"
      >
        <svg
          class="h-3.5 w-3.5 text-slate-400"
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
        {{ jobCount.toLocaleString('fa-IR') }} دانلود
      </span>
    </div>
  </header>
</template>
