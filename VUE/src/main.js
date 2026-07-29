import { createApp } from 'vue'
import { createRouter, createWebHistory } from 'vue-router'
import App from './App.vue'
import ChatView from './views/ChatView.vue'
import IngestView from './views/IngestView.vue'
import CrawlerView from './views/CrawlerView.vue'

const routes = [
  { path: '/chat', component: ChatView, meta: { title: '对话' } },
  { path: '/ingest', component: IngestView, meta: { title: '入库' } },
  { path: '/crawler', component: CrawlerView, meta: { title: '爬虫' } },
]

const router = createRouter({ history: createWebHistory(), routes })
const app = createApp(App)
app.use(router)
app.mount('#app')
