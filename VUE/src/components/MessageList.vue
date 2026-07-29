<template>
  <div class="msg-list" ref="container">
    <div v-for="(msg, i) in messages" :key="i" class="msg-row" :class="msg.role">
      <div class="msg-label">{{ msg.role === 'user' ? '你' : '🤖 AI' }}</div>
      <div class="msg-content">
        <div v-if="msg.type === 'thinking'" class="thinking-text">{{ msg.content }}</div>
        <div v-else-if="msg.type === 'tool'" class="tool-text">🔧 {{ msg.content }}</div>
        <div v-else-if="msg.type === 'separator'" class="separator"><span>─── 回答 ───</span></div>
        <div v-else class="answer-text" v-html="renderMarkdown(msg.content)" />
      </div>
    </div>
    <div v-if="loading" class="msg-row ai"><div class="msg-label">🤖 AI</div><div class="msg-content"><span class="dot-pulse" /></div></div>
  </div>
</template>

<script setup>
import { ref, watch, nextTick } from 'vue'
import { marked } from 'marked'

const props = defineProps({ messages: Array, loading: Boolean })
const container = ref(null)

watch(() => props.messages.length, () => { nextTick(() => { if (container.value) container.value.scrollTop = container.value.scrollHeight }) })

function renderMarkdown(text) {
  return marked(text, { breaks: true }) || text
}
</script>

<style scoped>
.msg-list { flex: 1; overflow-y: auto; padding: 16px; display: flex; flex-direction: column; gap: 16px; }
.msg-row { display: flex; flex-direction: column; max-width: 85%; }
.msg-row.user { align-self: flex-end; }
.msg-row.ai { align-self: flex-start; }
.msg-label { font-size: 12px; color: #888; margin-bottom: 4px; }
.msg-content { padding: 10px 14px; border-radius: 12px; line-height: 1.6; font-size: 14px; overflow-wrap: break-word; }
.user .msg-content { background: #e8f0fe; color: #1a1a1a; }
.ai .msg-content { background: #fff; border: 1px solid #e8e8e8; }
.thinking-text { color: #888; font-style: italic; font-size: 13px; }
.tool-text { color: #e67e22; font-size: 13px; background: #fef9e7; padding: 6px 10px; border-radius: 8px; }
.separator { text-align: center; color: #bbb; font-size: 12px; margin: 4px 0; }
.separator span { background: #f5f5f5; padding: 0 12px; }
.answer-text :deep(p) { margin: .4em 0; }
.answer-text :deep(pre) { background: #f0f0f0; padding: 12px; border-radius: 8px; overflow-x: auto; font-size: 13px; }
.answer-text :deep(code) { background: #f0f0f0; padding: 2px 6px; border-radius: 4px; font-size: 13px; }
.answer-text :deep(pre code) { background: none; padding: 0; }
.dot-pulse { display: inline-block; width: 8px; height: 8px; background: #888; border-radius: 50%; animation: pulse 1.2s infinite; }
@keyframes pulse { 0%, 100% { opacity: .3; } 50% { opacity: 1; } }
</style>
