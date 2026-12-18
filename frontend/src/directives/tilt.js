import { canHover, prefersReducedMotion } from "../composables/motion";

const MAX_DEG = 7;

// v-tilt: the element leans towards the pointer in 3D, with a soft light that
// follows it. Only on devices that can really hover, and never with
// "reduce motion" on. The element needs `transform-style`-free CSS; the
// rotation and the light position are CSS variables set here and read by the
// `.tilt` rule in components that use it.
export default {
  mounted(el) {
    el.classList.add("tilt");
    let frame = 0;

    function move(event) {
      if (!canHover() || prefersReducedMotion()) return;
      cancelAnimationFrame(frame);
      frame = requestAnimationFrame(() => {
        const box = el.getBoundingClientRect();
        const x = (event.clientX - box.left) / box.width; // 0 … 1
        const y = (event.clientY - box.top) / box.height;
        el.style.setProperty("--ry", `${(x - 0.5) * 2 * MAX_DEG}deg`);
        el.style.setProperty("--rx", `${(0.5 - y) * 2 * MAX_DEG}deg`);
        el.style.setProperty("--mx", `${x * 100}%`);
        el.style.setProperty("--my", `${y * 100}%`);
        el.dataset.tilting = "true";
      });
    }

    function leave() {
      cancelAnimationFrame(frame);
      el.style.setProperty("--rx", "0deg");
      el.style.setProperty("--ry", "0deg");
      delete el.dataset.tilting;
    }

    el.addEventListener("pointermove", move);
    el.addEventListener("pointerleave", leave);
    el._tiltCleanup = () => {
      cancelAnimationFrame(frame);
      el.removeEventListener("pointermove", move);
      el.removeEventListener("pointerleave", leave);
    };
  },
  unmounted(el) {
    el._tiltCleanup?.();
  },
};
