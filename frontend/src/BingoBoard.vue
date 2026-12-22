<script setup lang="ts">
import { layout, colors, num, type Content } from "./common";
const props = defineProps<{
  data: Content;
  marked: (index: number) => boolean;
}>();
defineEmits<{ pick: [index: number] }>();
const { starts } = layout(props.data);
</script>
<template>
  <div class="board">
    <div
      v-for="(round, l) in data.R"
      :key="l"
      class="row"
      :style="{
        ...colors(l),
        '--cols': Math.min(4, round.q.length),
        '--lines': Math.ceil(round.q.length / 4),
      }"
    >
      <div class="label">
        <span>{{ round.bonus ? "БОНУС" : "РАУНД " + num(l) }}</span>{{
          round.title
        }}
      </div>
      <button
        v-for="(_, k) in round.q"
        :key="k"
        :class="{ done: marked(starts[l] + k) }"
        @click="$emit('pick', starts[l] + k)"
      >
        <b>{{ num(starts[l] + k) }}{{ marked(starts[l] + k) ? " ✓" : "" }}</b
        >{{ data.short[starts[l] + k] }}
      </button>
    </div>
  </div>
</template>
