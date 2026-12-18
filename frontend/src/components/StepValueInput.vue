<template>
  <input type="text" inputmode="decimal" :value="text" :title="text"
    :style="text.length > 8 ? { minWidth: Math.min(360, text.length * 7 + 20) + 'px' } : undefined"
    @input="$emit('update:modelValue', parseStepValue($event.target.value))">
</template>

<script setup>
import { computed } from 'vue'
import { formatStepValue, parseStepValue } from '../utils/freeComboEditor'

const props = defineProps({
  modelValue: { type: [Number, String, Array, Object], default: '' },
  channels: { type: Boolean, default: false },
})
defineEmits(['update:modelValue'])
const text = computed(() => formatStepValue(props.modelValue, props.channels))
</script>
