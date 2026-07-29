<template>
  <div class="ingest-view">
    <div class="ingest-card">
      <h2>📂 文档入库</h2>
      <p class="desc">将本地 TXT 小说文件导入 Milvus 向量库，供对话时 RAG 检索使用。</p>

      <div class="form-group">
        <label>书籍名称</label>
        <input v-model="bookName" class="form-input" placeholder="如：斗破苍穹" />
      </div>

      <div class="form-group">
        <label>选择文件</label>
        <FileSelector :files="selectedFiles" @change="onFilesChange" />
      </div>

      <button class="btn-primary" :disabled="!canIngest" @click="startIngest">
        {{ ingesting ? '⏳ 入库中...' : '📥 开始入库' }}
      </button>

      <p v-if="error" class="error">{{ error }}</p>
      <p v-if="success" class="success">{{ success }}</p>
    </div>

    <div class="ingest-card">
      <h3>📋 已入库书籍</h3>
      <div v-if="!books.length" class="empty">暂无入库记录</div>
      <div v-for="b in books" :key="b.id" class="book-item">
        <span>{{ b.name }}</span>
        <span class="book-meta">{{ b.chunks }} 条 Chunk</span>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import FileSelector from '../components/FileSelector.vue'
import { uploadFiles, listBooks } from '../api'

const bookName = ref('')
const selectedFiles = ref([])
const books = ref([])
const ingesting = ref(false)
const error = ref('')
const success = ref('')

const canIngest = computed(() => bookName.value.trim() && selectedFiles.value.length && !ingesting.value)

function onFilesChange(files) { selectedFiles.value = files }

const BATCH_SIZE = 50

async function startIngest() {
  error.value = ''; success.value = ''
  ingesting.value = true

  const files = selectedFiles.value
  console.log(`📤 入库启动: book_name=${bookName.value}, 文件总数=${files.length}, 每批${BATCH_SIZE}个`)
  let totalOk = 0

  for (let i = 0; i < files.length; i += BATCH_SIZE) {
    const batch = files.slice(i, i + BATCH_SIZE)
    console.log(`📦 第${Math.floor(i / BATCH_SIZE) + 1}批: ${i + 1}~${Math.min(i + BATCH_SIZE, files.length)} (${batch.length}个文件)`)
    try {
      const res = await uploadFiles(bookName.value.trim(), batch)
      console.log(`  响应:`, res)
      if (res.success) totalOk += batch.length
      else error.value = res.error || '入库失败'
    } catch (e) {
      console.error(`❌ 第${Math.floor(i / BATCH_SIZE) + 1}批失败:`, e)
      error.value = '第 ' + (i + 1) + ' 批上传失败：' + (e.message || '')
    }
  }

  success.value = `入库完成：${totalOk}/${files.length} 文件`
  console.log(`🏁 入库结束: ${totalOk}/${files.length} 成功`)
  ingesting.value = false
}

async function loadBooks() {
  try { books.value = await listBooks() || [] } catch { books.value = [] }
}

onMounted(loadBooks)
</script>

<style scoped>
.ingest-view { display: flex; flex-direction: column; gap: 16px; padding: 16px; max-width: 640px; margin: 0 auto; width: 100%; overflow-y: auto; }
.ingest-card { background: #fff; border-radius: 12px; padding: 20px; border: 1px solid #e8e8e8; }
.ingest-card h2 { margin-bottom: 4px; }
.ingest-card h3 { margin-bottom: 12px; }
.desc { color: #888; font-size: 13px; margin-bottom: 16px; }
.form-group { margin-bottom: 12px; }
.form-group label { display: block; font-size: 13px; color: #555; margin-bottom: 4px; font-weight: 600; }
.form-input { width: 100%; padding: 10px 12px; border: 1px solid #d0d0d0; border-radius: 8px; font-size: 14px; outline: none; }
.form-input:focus { border-color: #1a73e8; }
.btn-primary { width: 100%; padding: 10px; background: #1a73e8; color: #fff; border: none; border-radius: 8px; font-size: 15px; cursor: pointer; margin-top: 4px; }
.btn-primary:disabled { opacity: .4; cursor: not-allowed; }
.btn-primary:hover:not(:disabled) { opacity: .85; }
.error { color: #d93025; font-size: 13px; margin-top: 8px; }
.success { color: #188038; font-size: 13px; margin-top: 8px; }
.empty { color: #aaa; font-size: 14px; padding: 12px 0; }
.book-item { display: flex; justify-content: space-between; padding: 8px 0; border-bottom: 1px solid #f0f0f0; font-size: 14px; }
.book-item:last-child { border-bottom: none; }
.book-meta { color: #888; font-size: 13px; }
</style>
