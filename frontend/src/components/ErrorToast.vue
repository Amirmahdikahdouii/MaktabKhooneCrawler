<script setup lang="ts">
defineProps<{ message: string }>()
const emit = defineEmits<{ close: [] }>()
</script>

<template>
  <div
    role="alert"
    class="fixed bottom-6 left-1/2 z-50 w-[min(92vw,460px)] -translate-x-1/2"
  >
    <div
      class="flex items-start gap-3 rounded-2xl border border-rose-400/30 bg-[#1a0d18]/95 px-4 py-3.5 text-right shadow-2xl shadow-rose-950/50 backdrop-blur-xl"
    >
      <span class="mt-0.5 flex h-7 w-7 shrink-0 items-center justify-center rounded-full bg-rose-500/15 text-rose-300">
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
          <path d="M12 8v5M12 16h.01" />
          <circle cx="12" cy="12" r="9" />
        </svg>
      </span>
      <p class="flex-1 text-xs leading-6 text-rose-100">{{ message }}</p>
      <button
        type="button"
        class="rounded-lg p-1 text-rose-300/70 transition hover:bg-white/5 hover:text-rose-100"
        aria-label="بستن پیام"
        @click="emit('close')"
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
          <path d="M6 6l12 12M18 6 6 18" />
        </svg>
      </button>
    </div>
  </div>
</template>
