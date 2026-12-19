<script setup>
// A zoned border like the edge of a drawing sheet. Purely visual (aria-hidden), wide screens only.
const ZONES_X = ["1", "2", "3", "4", "5", "6", "7", "8"];
const ZONES_Y = ["A", "B", "C", "D", "E"];

</script>

<template>
  <div class="backdrop" aria-hidden="true">
    <!-- zoned border, like the edge of a drawing sheet -->
    <div class="frame">
      <div class="zones-x"><span v-for="z in ZONES_X" :key="z">{{ z }}</span></div>
      <div class="zones-y"><span v-for="z in ZONES_Y" :key="z">{{ z }}</span></div>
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

.frame {
  position: fixed;
  inset: 10px;
  border: 1px solid rgb(var(--glow) / 0.16);
  border-radius: 4px;
}

.zones-x,
.zones-y {
  position: absolute;
  display: flex;
  justify-content: space-around;
  font-size: 9px;
  color: rgb(var(--glow) / 0.4);
}

.zones-x {
  inset: 3px 0 auto 0;
}

.zones-y {
  inset: 0 auto 0 4px;
  flex-direction: column;
}
</style>
