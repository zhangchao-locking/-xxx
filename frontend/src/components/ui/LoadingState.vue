<script setup lang="ts">
defineProps<{ text?: string }>()
</script>

<template>
  <p class="ui-msg-loading"><slot>{{ text || '加载中…' }}</slot></p>
</template>