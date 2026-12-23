import { reactive } from "vue";

export type ToastTone = "default" | "success" | "warn";

interface ToastItem {
  id: number;
  text: string;
  tone: ToastTone;
}

const state = reactive<{ items: ToastItem[] }>({ items: [] });
let seed = 0;

export const toast = (text: string, tone: ToastTone = "default", duration = 2100): void => {
  const id = ++seed;
  state.items.push({ id, text, tone });
  window.setTimeout(() => {
    const index = state.items.findIndex((item) => item.id === id);
    if (index >= 0) state.items.splice(index, 1);
  }, duration);
};

export const useToast = () => ({
  toasts: state.items,
  toast,
});
