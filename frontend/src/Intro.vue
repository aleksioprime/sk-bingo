<script setup lang="ts">
import type { Content } from "./common";
defineProps<{ labels: Content["labels"] }>();
</script>
<template>
  <div class="intro">
    <div class="over">{{ labels.occasion }}</div>
    <h1>{{ labels.heading }}</h1>
    <p>{{ labels.subtitle }}</p>
  </div>
</template>
