import { prefersReducedMotion } from "../composables/motion";

const COLORS = ["#3ddcff", "#62e8a8", "#ffbf5f", "#a78bfa", "#e8f1ff"];

// A short burst of confetti from a point (an element, or {x, y} in viewport
// pixels). Plain DOM + the Web Animations API: no library, no canvas, and it
// cleans up after itself. Purely decorative, so it's hidden from assistive tech
// and skipped entirely when the user asked for reduced motion.
export function confettiBurst(origin, { count = 44 } = {}) {
  if (prefersReducedMotion()) return;

  let x, y;
  if (origin instanceof Element) {
    const box = origin.getBoundingClientRect();
    x = box.left + box.width / 2;
    y = box.top + box.height / 2;
  } else {
    ({ x, y } = origin);
  }

  const layer = document.createElement("div");
  layer.setAttribute("aria-hidden", "true");
  layer.style.cssText = "position:fixed;inset:0;pointer-events:none;overflow:hidden;z-index:60";
  document.body.appendChild(layer);

  let remaining = count;
  for (let i = 0; i < count; i++) {
    const piece = document.createElement("i");
    const size = 5 + Math.random() * 6;
    piece.style.cssText = `position:absolute;left:${x}px;top:${y}px;width:${size}px;height:${size * 0.55}px;background:${COLORS[i % COLORS.length]};border-radius:1px`;
    layer.appendChild(piece);

    const angle = -Math.PI / 2 + (Math.random() - 0.5) * Math.PI * 0.95; // mostly upwards
    const speed = 160 + Math.random() * 260;
    const dx = Math.cos(angle) * speed;
    const peak = Math.sin(angle) * speed; // negative = up
    const spin = (Math.random() - 0.5) * 900;
    const fall = 260 + Math.random() * 220;

    const animation = piece.animate(
      [
        { transform: "translate(0,0) rotate(0deg)", opacity: 1 },
        { transform: `translate(${dx * 0.55}px, ${peak * 0.7}px) rotate(${spin * 0.5}deg)`, opacity: 1, offset: 0.4 },
        { transform: `translate(${dx}px, ${peak * 0.35 + fall}px) rotate(${spin}deg)`, opacity: 0 },
      ],
      { duration: 1100 + Math.random() * 700, easing: "cubic-bezier(0.25, 0.6, 0.4, 1)", fill: "forwards" }
    );
    animation.onfinish = () => {
      if (--remaining === 0) layer.remove();
    };
  }
}
