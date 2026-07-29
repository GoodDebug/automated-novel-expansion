const BASE = ''

// 聊天接口

export function chatStream(message, sessionId = 'default') {
  const url = `${BASE}/api/chat/stream?message=${encodeURIComponent(message)}&session_id=${sessionId}`
  return new EventSource(url)
}

// 历史记录接口

export async function chatHistory(sessionId = 'default') {
  const res = await fetch(`${BASE}/api/chat/history?session_id=${sessionId}`)
  return res.json()
}


// 上传接口

export async function uploadFiles(bookName, files) {
  const form = new FormData()
  form.append('book_name', bookName)
  for (const f of files) form.append('files', f, f.name)
  const res = await fetch(`${BASE}/api/ingest/upload`, { method: 'POST', body: form })
  return res.json()
}

// 列表接口

export async function listBooks() {
  const res = await fetch(`${BASE}/api/ingest/books`)
  return res.json()
}

// 小说爬虫接口

export async function novelChapters(novelUrl) {
  const res = await fetch(`${BASE}/api/crawler/novel/chapters`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ novel_url: novelUrl }),
  })
  return res.json()
}

export async function novelCrawl(chapters, baseUrl = '') {
  const res = await fetch(`${BASE}/api/crawler/novel/crawl`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ chapters, base_url: baseUrl }),
  })
  return res.json()
}

// 爬虫接口

export async function crawlSingle(url, mode = 'dynamic') {
  const res = await fetch(`${BASE}/api/crawler/fetch`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ url, mode }),
  })
  return res.json()
}

export async function crawlBatch(urls, mode = 'dynamic') {
  const res = await fetch(`${BASE}/api/crawler/batch`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ urls, mode }),
  })
  return res.json()
}
