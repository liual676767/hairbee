import { ref, watch, onScopeDispose, type Directive } from "vue";
const media = matchMedia("(prefers-reduced-motion: reduce)");
const device = navigator as Navigator & {
  deviceMemory?: number;
  connection?: { saveData?: boolean };
};
export const constrained =
  (device.deviceMemory ?? 8) <= 4 ||
  navigator.hardwareConcurrency <= 4 ||
  !!device.connection?.saveData;
export const lite = ref(media.matches || constrained);
export const hidden = ref(document.hidden);

export function useMotionEnvironment() {
  const root = document.documentElement;
  const sync = () => {
    lite.value = media.matches || constrained;
    hidden.value = document.hidden;
    root.dataset.motion = lite.value ? "lite" : "full";
    root.toggleAttribute("data-paused", hidden.value);
  };
  const viewport = window.visualViewport;
  const resize = () => {
    const editing = document.activeElement?.matches(
      'textarea,input,[contenteditable="true"]',
    );
    const inset =
      viewport && editing && viewport.scale === 1
        ? innerHeight - viewport.height - viewport.offsetTop
        : 0;
    root.style.setProperty("--bee-keyboard", Math.max(0, inset) + "px");
    root.toggleAttribute("data-keyboard", inset > 90);
  };
  const controller = new AbortController();
  const options = { signal: controller.signal };
  document.addEventListener("visibilitychange", sync, options);
  media.addEventListener("change", sync, options);
  viewport?.addEventListener("resize", resize, options);
  viewport?.addEventListener("scroll", resize, options);
  document.addEventListener("focusin", resize, options);
  document.addEventListener("focusout", resize, options);
  sync();
  resize();
  onScopeDispose(() => {
    controller.abort();
    delete root.dataset.motion;
    delete root.dataset.paused;
    delete root.dataset.keyboard;
    root.style.removeProperty("--bee-keyboard");
  });
}

export function useCount(
  value: () => number,
  duration: () => number = () => 700,
) {
  const display = ref(0);
  watch(
    [value, lite, hidden, duration],
    ([target, reduced, paused, ms], _, cleanup) => {
      if (paused) return;
      if (reduced || ms <= 0) {
        display.value = target;
        return;
      }
      const start = performance.now(),
        from = display.value;
      let frame = 0;
      function tick(now: number) {
        const t = Math.min(1, Math.max(0, (now - start) / ms));
        display.value =
          t === 1
            ? target
            : Math.round(from + (target - from) * (1 - (1 - t) ** 3));
        if (t < 1) frame = requestAnimationFrame(tick);
      }
      frame = requestAnimationFrame(tick);
      cleanup(() => cancelAnimationFrame(frame));
    },
    { immediate: true },
  );
  return display;
}

const reveals = new WeakMap<HTMLElement, IntersectionObserver>();
export const vReveal: Directive<HTMLElement> = {
  mounted(el) {
    if (lite.value || !window.IntersectionObserver) return;
    const observer = new IntersectionObserver((entries) => {
      if (entries.some((entry) => entry.isIntersecting)) {
        el.classList.remove("bee-wait");
        observer.disconnect();
        reveals.delete(el);
      }
    });
    el.classList.add("bee-reveal", "bee-wait");
    reveals.set(el, observer);
    observer.observe(el);
  },
  unmounted(el) {
    reveals.get(el)?.disconnect();
    reveals.delete(el);
  },
};
