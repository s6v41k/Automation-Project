<script setup>
import { ref } from "vue";
import Icon from "./Icon.vue";

// Label + password field + a show/hide toggle whose eye icon swaps with a
// little spin. Showing the password is also a real usability and accessibility
// win: typos are the main reason people fail to sign up or log in.
defineProps({
  id: { type: String, required: true },
  label: { type: String, required: true },
  modelValue: { type: String, default: "" },
  autocomplete: { type: String, default: "current-password" },
  hint: { type: String, default: "" },
  required: { type: Boolean, default: true },
  minlength: { type: [Number, String], default: undefined },
  maxlength: { type: [Number, String], default: undefined },
});
defineEmits(["update:modelValue"]);

const visible = ref(false);
</script>

<template>
  <div>
    <label :for="id" class="label">{{ label }}</label>
    <div class="relative mt-1">
      <input
        :id="id"
        :type="visible ? 'text' : 'password'"
        :value="modelValue"
        :required="required"
        :autocomplete="autocomplete"
        :minlength="minlength"
        :maxlength="maxlength"
        :aria-describedby="hint ? `${id}-hint` : undefined"
        class="input pr-11"
        @input="$emit('update:modelValue', $event.target.value)"
      />
      <button
        type="button"
        :aria-label="visible ? $t('auth.hide') : $t('auth.show')"
        :aria-pressed="visible"
        class="absolute inset-y-0 right-0 flex w-11 items-center justify-center rounded-r-md text-muted transition-colors hover:text-accent"
        @click="visible = !visible"
      >
        <Transition name="icon" mode="out-in">
          <Icon v-if="visible" key="off" name="eye-off" class="h-5 w-5" />
          <Icon v-else key="on" name="eye" class="h-5 w-5" />
        </Transition>
      </button>
    </div>
    <p v-if="hint" :id="`${id}-hint`" class="hint">{{ hint }}</p>
  </div>
</template>

<style scoped>
.icon-enter-active,
.icon-leave-active {
  transition: opacity 0.14s ease, transform 0.14s ease;
}
.icon-enter-from {
  opacity: 0;
  transform: rotate(-70deg) scale(0.6);
}
.icon-leave-to {
  opacity: 0;
  transform: rotate(70deg) scale(0.6);
}
</style>
