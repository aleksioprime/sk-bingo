<script setup lang="ts">
import { ref, onMounted, onUnmounted } from "vue";
const bar = ref<HTMLElement>();
// The participant view stays mounted while results are visible. Only a
// visible bar should reserve space below the page, including wrapped rows.
const observer = new ResizeObserver(() => measure());
function measure() {
  const node = bar.value;
  if (!node || !node.offsetHeight) return;
  if (getComputedStyle(node).position === "fixed") {
    document.documentElement.style.setProperty(
      "--dock-height",
      node.offsetHeight + "px",
    );
  }
}
onMounted(() => observer.observe(bar.value!));
onUnmounted(() => observer.disconnect());
</script>
<template>
  <div ref="bar" class="dock"><slot /></div>
</template>
