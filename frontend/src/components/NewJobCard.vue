<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref } from 'vue'
import type { CreateJobPayload } from '../types'

defineProps<{ loading: boolean }>()
const emit = defineEmits<{
  submit: [payload: CreateJobPayload]
}>()

const courseUrl = ref('')
const force = ref(false)
const showAdvanced = ref(false)
const localError = ref<string | null>(null)
const showGuide = ref(false)
const guideTrigger = ref<HTMLElement | null>(null)
const guidePopover = ref<HTMLElement | null>(null)
const guideVideo = ref<HTMLVideoElement | null>(null)

function submit() {
  const value = courseUrl.value.trim()
  if (!value) {
    localError.value = 'لطفاً لینک دوره را وارد کنید.'
    return
  }
  localError.value = null
  emit('submit', {
    course_url: value,
    force: force.value,
  })
}

function replayGuide() {
  const video = guideVideo.value
  if (!video) return
  video.currentTime = 0
  void video.play()
}

function onDocumentClick(event: MouseEvent) {
  if (!showGuide.value) return
  const target = event.target as Node | null
  if (!target) return
  if (guideTrigger.value?.contains(target) || guidePopover.value?.contains(target)) return
  showGuide.value = false
}

function onDocumentKeydown(event: KeyboardEvent) {
  if (event.key === 'Escape' && showGuide.value) {
    showGuide.value = false
    guideTrigger.value?.focus()
  }
}

onMounted(() => {
  document.addEventListener('click', onDocumentClick)
  document.addEventListener('keydown', onDocumentKeydown)
})

onBeforeUnmount(() => {
  document.removeEventListener('click', onDocumentClick)
  document.removeEventListener('keydown', onDocumentKeydown)
})
</script>

<template>
  <section class="relative overflow-hidden rounded-[2rem] glass-card px-5 py-8 sm:px-8 sm:py-10">
    <div
      class="pointer-events-none absolute -left-24 -top-28 h-72 w-72 rounded-full bg-fuchsia-500/20 blur-3xl"
    ></div>
    <div
      class="pointer-events-none absolute -bottom-36 -right-16 h-80 w-80 rounded-full bg-cyan-400/15 blur-3xl"
    ></div>

    <div class="relative mx-auto max-w-3xl text-center">
      <span
        class="inline-flex items-center gap-2 rounded-full border border-indigo-400/25 bg-indigo-500/10 px-3.5 py-1.5 text-xs font-medium text-indigo-200"
      >
        <span class="h-1.5 w-1.5 animate-pulse rounded-full bg-indigo-300"></span>
        دانلودر دوره‌های ویدیویی مکتب‌خونه
      </span>

      <h1 class="mt-5 text-2xl font-extrabold leading-[1.5] text-white sm:text-4xl sm:leading-[1.45]">
        دوره‌های مکتب‌خونه را
        <span class="text-gradient">زیبا، سریع و مطمئن</span>
        دانلود کن
      </h1>
      <p class="mx-auto mt-3 max-w-2xl text-sm leading-7 text-slate-300 sm:text-base sm:leading-8">
        لینک دوره را وارد کن، ویدیوها و ترتیبشان را انتخاب کن، سپس دانلود را شروع کن. هر وقت
        خواستی دانلود را از همان‌جا که متوقف شده ادامه بده.
      </p>

      <form class="relative mt-7" @submit.prevent="submit">
        <div
          class="flex flex-col gap-2 rounded-2xl border border-white/10 bg-slate-950/60 p-2 shadow-inner shadow-black/40 transition focus-within:border-indigo-400/50 focus-within:ring-2 focus-within:ring-indigo-500/20 sm:flex-row sm:items-center"
        >
          <div class="flex flex-1 items-center gap-2.5 px-2.5">
            <svg
              class="h-5 w-5 shrink-0 text-slate-500"
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              stroke-width="2"
              stroke-linecap="round"
              stroke-linejoin="round"
              aria-hidden="true"
            >
              <path d="M10 13a5 5 0 0 0 7.54.54l3-3a5 5 0 0 0-7.07-7.07l-1.72 1.71" />
              <path d="M14 11a5 5 0 0 0-7.54-.54l-3 3a5 5 0 0 0 7.07 7.07l1.71-1.71" />
            </svg>
            <label for="course-url" class="sr-only">لینک دوره</label>
            <input
              id="course-url"
              v-model="courseUrl"
              type="text"
              inputmode="url"
              dir="ltr"
              autocomplete="off"
              placeholder="https://maktabkhooneh.org/course/..."
              class="h-12 w-full bg-transparent text-left text-sm text-slate-100 outline-none placeholder:text-slate-500 sm:text-[15px]"
              :disabled="loading"
            />
            <button
              ref="guideTrigger"
              type="button"
              class="inline-flex h-8 w-8 shrink-0 items-center justify-center rounded-full border border-white/10 bg-white/[0.04] text-slate-300 transition hover:border-indigo-400/40 hover:bg-indigo-500/10 hover:text-white focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-indigo-300"
              aria-label="راهنمای کپی لینک دوره"
              aria-controls="course-link-guide"
              :aria-expanded="showGuide"
              title="راهنمای کپی لینک دوره"
              @click="showGuide = !showGuide"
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
                <circle cx="12" cy="12" r="9" />
                <path d="M9.8 9.2a2.4 2.4 0 1 1 3.8 1.9c-.9.6-1.6 1.1-1.6 2.4" />
                <path d="M12 16.8h.01" />
              </svg>
            </button>
          </div>
          <button
            type="submit"
            class="btn-primary inline-flex h-12 shrink-0 items-center justify-center gap-2 rounded-xl px-6 text-sm font-bold text-white disabled:cursor-not-allowed disabled:opacity-60"
            :disabled="loading"
          >
            <svg
              v-if="loading"
              class="h-4 w-4 animate-spin"
              viewBox="0 0 24 24"
              fill="none"
              aria-hidden="true"
            >
              <circle class="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" stroke-width="4" />
              <path class="opacity-80" fill="currentColor" d="M4 12a8 8 0 0 1 8-8v4a4 4 0 0 0-4 4H4z" />
            </svg>
            <svg
              v-else
              class="h-4.5 w-4.5"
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
            {{ loading ? 'در حال بررسی دوره…' : 'استخراج ویدیوها' }}
          </button>
        </div>

        <Transition
          enter-active-class="transition duration-200 ease-out"
          enter-from-class="translate-y-1 opacity-0"
          leave-active-class="transition duration-150 ease-in"
          leave-to-class="translate-y-1 opacity-0"
        >
          <div
            v-if="showGuide"
            id="course-link-guide"
            ref="guidePopover"
            role="dialog"
            aria-label="راهنمای کپی لینک دوره"
            class="absolute left-1/2 top-full z-30 mt-3 w-[min(92vw,640px)] -translate-x-1/2 rounded-2xl border border-indigo-400/20 bg-[#0a1020]/98 p-4 text-right shadow-2xl shadow-black/60 backdrop-blur-xl"
          >
            <div class="overflow-hidden rounded-xl border border-white/10 bg-black/50">
              <video
                ref="guideVideo"
                src="/guides/copy-course-link.mp4"
                autoplay
                muted
                loop
                playsinline
                class="aspect-video w-full"
              ></video>
            </div>
            <div class="mt-3 flex items-center justify-between gap-3">
              <p class="text-sm font-bold text-white">کپی لینک درست دوره</p>
              <button
                type="button"
                class="inline-flex items-center gap-1.5 rounded-lg border border-white/10 bg-white/[0.04] px-2.5 py-1.5 text-[11px] text-slate-300 transition hover:border-indigo-400/40 hover:text-white"
                @click="replayGuide"
              >
                <svg
                  class="h-3.5 w-3.5"
                  viewBox="0 0 24 24"
                  fill="none"
                  stroke="currentColor"
                  stroke-width="2"
                  stroke-linecap="round"
                  stroke-linejoin="round"
                  aria-hidden="true"
                >
                  <path d="M3 12a9 9 0 1 0 3-6.7" />
                  <path d="M3 5v4h4" />
                </svg>
                پخش دوباره
              </button>
            </div>
            <ol class="mt-3 space-y-2 text-xs leading-6 text-slate-300">
              <li>۱. صفحه دوره را در مکتب‌خونه باز کنید.</li>
              <li>۲. آدرس کامل صفحه را از نوار آدرس مرورگر کپی کنید.</li>
              <li>
                ۳. لینک باید به شکل زیر باشد و به <span dir="ltr" class="font-mono text-cyan-200">mk</span> و
                شماره دوره ختم شود:
              </li>
            </ol>
            <p
              dir="ltr"
              class="mt-2 overflow-x-auto rounded-lg border border-white/10 bg-black/40 px-3 py-2 text-left font-mono text-[11px] text-cyan-200"
            >
              https://maktabkhooneh.org/course/course-name-mk1234/
            </p>
          </div>
        </Transition>

        <p v-if="localError" class="mt-2 text-xs text-rose-300">{{ localError }}</p>

        <div class="mt-4 flex flex-wrap items-center justify-center gap-2 text-xs text-slate-400">
          <span class="inline-flex items-center gap-1.5 rounded-full border border-white/10 bg-white/[0.03] px-3 py-1.5">
            <span class="h-1.5 w-1.5 rounded-full bg-cyan-300"></span>
            ادامه از محل قطع
          </span>
          <span class="inline-flex items-center gap-1.5 rounded-full border border-white/10 bg-white/[0.03] px-3 py-1.5">
            <span class="h-1.5 w-1.5 rounded-full bg-violet-300"></span>
            کیفیت اصلی تا ۱۰۸۰p
          </span>
          <span class="inline-flex items-center gap-1.5 rounded-full border border-white/10 bg-white/[0.03] px-3 py-1.5">
            <span class="h-1.5 w-1.5 rounded-full bg-emerald-300"></span>
            گزارش زنده و لحظه‌ای
          </span>
          <button
            type="button"
            class="inline-flex items-center gap-1 rounded-full border border-white/10 bg-white/[0.03] px-3 py-1.5 text-slate-300 transition hover:border-indigo-400/40 hover:text-white"
            :aria-expanded="showAdvanced"
            @click="showAdvanced = !showAdvanced"
          >
            <svg
              class="h-3.5 w-3.5 transition-transform"
              :class="{ 'rotate-180': showAdvanced }"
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
            تنظیمات پیشرفته
          </button>
        </div>

        <Transition
          enter-active-class="transition duration-200 ease-out"
          enter-from-class="translate-y-1 opacity-0"
          leave-active-class="transition duration-150 ease-in"
          leave-to-class="translate-y-1 opacity-0"
        >
          <div
            v-if="showAdvanced"
            class="mx-auto mt-4 max-w-xl rounded-2xl border border-white/10 bg-slate-950/45 p-4 text-right"
          >
            <div class="flex items-center justify-between gap-4">
              <div>
                <p class="text-sm font-medium text-slate-200">دانلود ترتیبی ویدیوها</p>
                <p class="mt-1 text-xs leading-6 text-slate-400">
                  ویدیوها یکی پس از دیگری دانلود می‌شوند و هر بار فقط یک دوره فعال است.
                </p>
              </div>
            </div>

            <label class="mt-4 flex cursor-pointer items-start gap-3 border-t border-white/5 pt-4">
              <input
                v-model="force"
                type="checkbox"
                class="mt-1 h-4 w-4 shrink-0 accent-fuchsia-500"
              />
              <span>
                <span class="block text-sm font-medium text-slate-200">
                  دانلود مجدد ویدیوهای موجود
                </span>
                <span class="mt-0.5 block text-xs leading-6 text-slate-400">
                  اگر فعال باشد، فایل‌های قبلی همین دوره دوباره دانلود می‌شوند.
                </span>
              </span>
            </label>
          </div>
        </Transition>
      </form>
    </div>
  </section>
</template>
