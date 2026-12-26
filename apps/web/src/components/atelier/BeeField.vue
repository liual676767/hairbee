<script setup lang="ts">
import { useId } from "vue";
defineOptions({ inheritAttrs: false });
const props = withDefaults(
  defineProps<{
    label: string;
    disabled?: boolean;
    error?: string;
    type?:
      | "text"
      | "password"
      | "email"
      | "tel"
      | "date"
      | "radio"
      | "checkbox"
      | "select";
    options?: { value: string; label: string; disabled?: boolean }[];
  }>(),
  { type: "text", options: () => [] },
);
const model = defineModel<string | string[] | boolean>();
const id = useId();
</script>
<template>
  <fieldset
    v-if="type === 'radio' || type === 'checkbox'"
    class="bee-field"
    :aria-describedby="error ? id : undefined"
  >
    <legend>{{ label }}</legend>
    <label v-for="option in options" :key="option.value">
      <input
        v-if="type === 'radio'"
        v-model="model"
        type="radio"
        v-bind="$attrs"
        :value="option.value"
        :disabled="option.disabled || disabled"
      />
      <input
        v-else
        v-model="model"
        type="checkbox"
        v-bind="$attrs"
        :value="option.value"
        :disabled="option.disabled || disabled"
      />
      {{ option.label }}
    </label>
    <small v-if="error" :id="id" role="alert">{{ error }}</small>
  </fieldset>
  <label v-else class="bee-field"
    >{{ label }}
    <select
      v-if="type === 'select'"
      v-bind="$attrs"
      :disabled="disabled"
      v-model="model"
      :aria-invalid="!!error"
      :aria-describedby="error ? id : undefined"
    >
      <option
        v-for="option in options"
        :key="option.value"
        :value="option.value"
        :disabled="option.disabled"
      >
        {{ option.label }}
      </option>
    </select>
    <input
      v-else
      v-bind="$attrs"
      :disabled="disabled"
      v-model="model"
      :type="props.type"
      :aria-invalid="!!error"
      :aria-describedby="error ? id : undefined"
    />
    <small v-if="error" :id="id" role="alert">{{ error }}</small>
  </label>
</template>
<style scoped>
.bee-field {
  display: grid;
  gap: 6px;
  min-width: 0;
  border: 0;
  padding: 0;
  margin: 0;
  font: 500 14px/1.5 var(--font-sans);
  color: var(--bee-ink);
  overflow-wrap: anywhere;
}
legend {
  padding: 0;
}
label:not(.bee-field) {
  display: flex;
  align-items: center;
  gap: 10px;
  min-height: 44px;
  cursor: pointer;
}
input,
select {
  font: 400 16px var(--font-sans);
  color: inherit;
  accent-color: var(--bee-bronze);
}
label.bee-field :is(input, select) {
  width: 100%;
  min-width: 0;
  min-height: 48px;
  background: white;
  border: 1px solid #aa998b;
  border-radius: var(--bee-radius);
  padding: 10px 12px;
  transition: border-color var(--bee-fast);
}
fieldset input {
  width: 20px;
  height: 20px;
  flex: none;
  appearance: auto;
}
:focus-visible {
  outline: 2px solid var(--bee-bronze);
  outline-offset: 2px;
}
:disabled {
  opacity: 0.55;
  cursor: not-allowed;
}
small,
[aria-invalid="true"] {
  color: #963929;
  border-color: currentColor !important;
}
</style>
