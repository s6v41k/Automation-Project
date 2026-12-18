<script setup>
// A real <input type="checkbox"> (keyboard, screen reader and form behaviour are
// all native) drawn as a blueprint box whose tick is drawn in when checked.
defineProps({
  id: { type: String, required: true },
  modelValue: { type: Boolean, default: false },
  required: { type: Boolean, default: false },
  disabled: { type: Boolean, default: false },
});
defineEmits(["update:modelValue", "change"]);
</script>

<template>
  <div class="flex items-start gap-3">
    <span class="relative mt-0.5 inline-flex h-5 w-5 shrink-0">
      <input
        :id="id"
        type="checkbox"
        :checked="modelValue"
        :required="required"
        :disabled="disabled"
        class="peer absolute inset-0 h-full w-full cursor-pointer appearance-none rounded border border-rule-strong bg-paper-deep transition checked:border-accent checked:bg-accent/15 hover:border-accent disabled:cursor-not-allowed disabled:opacity-50"
        @change="
          $emit('update:modelValue', $event.target.checked);
          $emit('change', $event);
        "
      />
      <svg
        class="tick-box pointer-events-none absolute inset-0 h-full w-full text-accent"
        viewBox="0 0 20 20"
        fill="none"
        aria-hidden="true"
      >
        <path
          class="tick-path"
          d="M5 10.5 8.5 14 15 6.5"
          stroke="currentColor"
          stroke-width="2.2"
          stroke-linecap="round"
          stroke-linejoin="round"
        />
      </svg>
    </span>
    <label :for="id" class="text-sm text-ink-soft"><slot /></label>
  </div>
</template>
