<script setup lang="ts">
// One rendered body (`10` P32; MSG-10). The renderer returns Vue nodes, never HTML, so nothing here is `v-html`.
import { computed, h } from "vue";

import { renderBody } from "../render";

const props = defineProps<{ source: string }>();
const Rendered = computed(() => () => h("div", { class: "body markdown" }, renderBody(props.source)));
</script>

<template>
  <component :is="Rendered" />
</template>
