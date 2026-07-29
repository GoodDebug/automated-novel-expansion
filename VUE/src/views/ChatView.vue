<template>
  <div class="chat-view">
    <MessageList :messages="messages" :loading="loading" />
    <ChatInput @send="handleSend" />
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import MessageList from '../components/MessageList.vue'
import ChatInput from '../components/ChatInput.vue'
import { chatStream, chatHistory } from '../api'

const messages = ref([])
const loading = ref(false)
let evtSource = null

onMounted(async () => {
  try {
    const history = await chatHistory()
    console.log('[ChatView] 📋 历史加载完成 | count=%d', history.length)
    for (const msg of history) {
      messages.value.push({ role: msg.role, type: 'text', content: msg.content })
    }
  } catch (e) {
    console.warn('[ChatView] ⚠️ 历史加载失败', e)
  }
})

function handleSend(text) {
  if (loading.value) {
    console.warn('[ChatView] ⚠️ 发送被阻止：loading 中')
    return
  }
  console.log('[ChatView] 🚀 用户发送消息 | text=%.80s', text)
  messages.value.push({ role: 'user', type: 'text', content: text })
  loading.value = true
  console.log('[ChatView] ⏳ loading=true')

  evtSource = chatStream(text)
  console.log('[ChatView] 🔗 SSE 连接已建立')
  let eventCount = 0

  evtSource.onmessage = (e) => {
    try {
      const data = JSON.parse(e.data)
      eventCount++
      if (data.type === 'done') {
        console.log('[ChatView] 🏁 SSE done | 总事件数=%d', eventCount)
        closeStream(); return
      }
      if (data.type === 'thinking') {
        const last = messages.value[messages.value.length - 1]
        const canAppend = last?.role === 'ai' && last.type === 'thinking'
        if (!canAppend) {
          messages.value.push({ role: 'ai', type: 'thinking', content: '' })
        }
        messages.value[messages.value.length - 1].content += data.content
      } else if (data.type === 'separator') {
        console.log('[ChatView] 🔹 separator 事件')
        messages.value.push({ role: 'ai', type: 'separator' })
      } else if (data.type === 'tool') {
        console.log('[ChatView] 🔧 tool 事件 | content=%s', data.content)
        messages.value.push({ role: 'ai', type: 'tool', content: data.content })
      } else if (data.type === 'answer') {
        const last = messages.value[messages.value.length - 1]
        const canAppend = last?.role === 'ai' && (last.type === 'text' || last.type === 'answer')
        if (!canAppend) {
          console.log('[ChatView] ✨ 开始接收 answer 流')
          messages.value.push({ role: 'ai', type: 'text', content: '' })
        }
        messages.value[messages.value.length - 1].content += data.content
      }
    } catch (parseErr) {
      console.warn('[ChatView] ⚠️ SSE 事件解析失败', parseErr, e.data?.slice(0, 100))
    }
  }

  evtSource.onerror = (err) => {
    console.error('[ChatView] ❌ SSE 连接异常', err)
    closeStream()
  }
}

function closeStream() {
  if (evtSource) {
    console.log('[ChatView] 🔌 关闭 SSE 连接')
    evtSource.close(); evtSource = null
  }
  loading.value = false
  console.log('[ChatView] ⏳ loading=false')
}
</script>

<style scoped>
.chat-view { display: flex; flex-direction: column; height: 100%; }
</style>
