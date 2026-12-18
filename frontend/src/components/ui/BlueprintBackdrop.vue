<script setup>
// Decorative drafting-sheet furniture that lives in the side margins of wide screens:
// a zoned border, a vertical flow schematic of the real order pipeline, ASCII notes and a title block.
// Purely visual (aria-hidden); hidden below 1400px where the margins are too narrow to hold it.
const ZONES_X = ["1", "2", "3", "4", "5", "6", "7", "8"];
const ZONES_Y = ["A", "B", "C", "D", "E"];

const REEL = [" .----------.", " | (o)  (o) |", " |  '----'  |", " '----------'"].join("\n");

const NOTES = `GENERAL NOTES
1. ALL PRICES
   INCL. VAT.
2. PLANS DO NOT
   RENEW BY
   THEMSELVES.
3. AN UNPAID
   ORDER CAN BE
   CANCELLED.`;
</script>

<template>
  <div class="backdrop" aria-hidden="true">
    <!-- zoned border, like the edge of a drawing sheet -->
    <div class="frame">
      <div class="zones-x"><span v-for="z in ZONES_X" :key="z">{{ z }}</span></div>
      <div class="zones-y"><span v-for="z in ZONES_Y" :key="z">{{ z }}</span></div>
    </div>

    <!-- left margin: the order pipeline as a flow schematic -->
    <svg class="flow" viewBox="0 0 120 470" preserveAspectRatio="xMidYMin meet">
      <defs>
        <marker id="bp-arrow" viewBox="0 0 8 8" refX="7" refY="4" markerWidth="6" markerHeight="6" orient="auto">
          <path d="M0 0 8 4 0 8z" fill="currentColor" />
        </marker>
      </defs>
      <g fill="none" stroke="currentColor" stroke-width="1">
        <!-- connectors -->
        <g class="wire" marker-end="url(#bp-arrow)">
          <path d="M60 52V82" />
          <path d="M60 112V142" />
          <path d="M60 232V262" />
          <path d="M60 292V322" />
        </g>
        <!-- nodes -->
        <rect x="22" y="22" width="76" height="30" rx="4" />
        <rect x="22" y="82" width="76" height="30" rx="4" />
        <path d="M60 142 98 187 60 232 22 187z" />
        <rect x="22" y="262" width="76" height="30" rx="4" />
        <rect x="22" y="322" width="76" height="30" rx="4" />
        <!-- failure branch -->
        <path class="wire" d="M98 187H112V418H98" marker-end="url(#bp-arrow)" />
        <rect x="22" y="404" width="76" height="28" rx="4" stroke-dasharray="3 3" />
        <!-- dimension line on the left -->
        <path d="M10 22V352M6 22h8M6 352h8" stroke-opacity="0.6" />
      </g>
      <g fill="currentColor" font-family="JetBrains Mono Variable, monospace" font-size="7.5" text-anchor="middle">
        <text x="60" y="41">WEBHOOK</text>
        <text x="60" y="101">API · ORDER</text>
        <text x="60" y="190">PAID ?</text>
        <text x="60" y="281">n8n FLOW</text>
        <text x="60" y="341">E-MAIL</text>
        <text x="60" y="421">ERROR WF</text>
      </g>
      <g fill="currentColor" font-family="JetBrains Mono Variable, monospace" font-size="6" fill-opacity="0.7">
        <text x="26" y="18">N01</text>
        <text x="26" y="78">N02</text>
        <text x="26" y="138">N03</text>
        <text x="26" y="258">N04</text>
        <text x="26" y="318">N05</text>
        <text x="26" y="400">N06</text>
        <text x="64" y="248" fill-opacity="0.8">yes</text>
        <text x="100" y="183" text-anchor="start" fill-opacity="0.8">no</text>
        <text x="8" y="190" transform="rotate(-90 8 190)" text-anchor="middle">330</text>
      </g>
    </svg>

    <!-- right margin: ASCII art and notes -->
    <div class="ascii">
      <pre>{{ REEL }}</pre>
      <pre class="notes">{{ NOTES }}</pre>
    </div>

    <!-- title block, bottom right -->
    <div class="title-block">
      <div><b>LOOPCASTS BV</b></div>
      <div>ORDER FLOW</div>
      <div>SHEET 01/01</div>
      <div>SCALE 1:1 · REV C</div>
    </div>
  </div>
</template>

<style scoped>
.backdrop {
  display: none;
  position: fixed;
  inset: 0;
  z-index: -1;
  pointer-events: none;
  color: var(--color-accent);
  font-family: var(--font-mono);
}

@media (min-width: 1400px) {
  .backdrop {
    display: block;
  }
}

/* the margin available beside the widest (max-w-6xl) layout */
.flow,
.ascii,
.title-block {
  position: fixed;
  width: calc((100vw - 72rem) / 2 - 2rem);
}

.frame {
  position: fixed;
  inset: 10px;
  border: 1px solid rgb(61 220 255 / 0.16);
  border-radius: 4px;
}

.zones-x,
.zones-y {
  position: absolute;
  display: flex;
  justify-content: space-around;
  font-size: 9px;
  color: rgb(61 220 255 / 0.4);
}

.zones-x {
  inset: 3px 0 auto 0;
}

.zones-y {
  inset: 0 auto 0 4px;
  flex-direction: column;
}

.flow {
  left: 1.1rem;
  top: 110px;
  height: 65vh;
  opacity: 0.4;
}

.wire {
  stroke-dasharray: 4 4;
  animation: bp-flow 2.4s linear infinite;
}

@keyframes bp-flow {
  to {
    stroke-dashoffset: -16;
  }
}

.ascii {
  right: 1.1rem;
  top: 110px;
  opacity: 0.4;
  white-space: pre;
}

.ascii pre {
  margin: 0;
  font-family: inherit;
  font-size: 9px;
  line-height: 1.35;
}

.notes {
  margin-top: 2.5rem !important;
  color: var(--color-ink-soft);
}

.title-block {
  right: 1.1rem;
  bottom: 1.6rem;
  border: 1px solid rgb(61 220 255 / 0.3);
  padding: 6px 8px;
  font-size: 8px;
  line-height: 1.6;
  opacity: 0.5;
  white-space: nowrap;
}

@media (prefers-reduced-motion: reduce) {
  .wire {
    animation: none;
  }
}
</style>
