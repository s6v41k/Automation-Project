import { ref } from "vue";

const reducedQuery = window.matchMedia("(prefers-reduced-motion: reduce)");
const hoverQuery = window.matchMedia("(hover: hover) and (pointer: fine)");

// Read at the moment of use, not once at startup: the user can flip the OS
// setting while the page is open.
export const prefersReducedMotion = () => reducedQuery.matches;
export const canHover = () => hoverQuery.matches;

// Replays the shake animation on an element every time shake() is called.
// Usage: const { el: formEl, shake } = useShake();  <form ref="formEl"> … shake()
export function useShake() {
  const el = ref(null);
  function shake() {
    const node = el.value;
    if (!node || prefersReducedMotion()) return;
    node.classList.remove("animate-shake");
    void node.offsetWidth; // restart the animation if it's already playing
    node.classList.add("animate-shake");
  }
  return { el, shake };
}
