<script setup>
import { ref } from "vue";
import BeeField from "@/components/atelier/BeeField.vue";
import BeeState from "@/components/atelier/BeeState.vue";
import BeeAction from "@/components/atelier/BeeAction.vue";
import BeeImage from "@/components/atelier/BeeImage.vue";
import BeeConfirm from "@/components/atelier/BeeConfirm.vue";
import { useMotionEnvironment, useCount, vReveal } from "@/composables/motion";
useMotionEnvironment();
const options = [
  { label: "甲", value: "a" },
  { label: "乙", value: "b" },
];
const name = ref(""),
  day = ref(""),
  one = ref(""),
  many = ref([]),
  pick = ref("a"),
  open = ref(false),
  result = ref(""),
  target = ref(0);
const count = useCount(() => target.value);
</script>
<template>
  <form
    class="bee-form"
    style="max-width: 480px; margin: auto; padding: 20px"
    @submit.prevent="open = true"
  >
    <BeeField label="测试输入" v-model="name" required />
    <BeeField label="日期" v-model="day" type="date" />
    <BeeField label="单选" v-model="one" type="radio" :options="options" />
    <BeeField label="多选" v-model="many" type="checkbox" :options="options" />
    <BeeField label="下拉" v-model="pick" type="select" :options="options" />
    <output>{{
      [name, day, one, many.join(""), pick, result].join("|")
    }}</output>
    <BeeAction type="submit">检查</BeeAction>
    <BeeConfirm
      v-model="open"
      title="确认测试"
      message="仅测试交互，不保存数据。"
      @confirm="result = 'ok'"
      @cancel="result = 'cancel'"
    />
    <BeeState
      kind="error"
      text="测试错误反馈"
      action="重试"
      @action="target = 26"
    />
    <div v-reveal>{{ count }}</div>
    <BeeImage src="/fixture.webp" alt="重试测试" :width="300" :height="200" />
  </form>
</template>
