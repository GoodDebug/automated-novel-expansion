<template>
  <div class="app-container">
    <nav class="nav-bar">
      <router-link to="/chat" class="nav-link" active-class="active">💬 对话</router-link>
      <router-link to="/ingest" class="nav-link" active-class="active">📂 入库</router-link>
      <router-link to="/crawler" class="nav-link" active-class="active">🕷 爬虫</router-link>
    </nav>
    <main class="main-content">
      <router-view />
    </main>
  </div>
</template>

<style>
* { margin: 0; padding: 0; box-sizing: border-box; }
body { font-family: -apple-system, 'Segoe UI', 'Noto Sans SC', sans-serif; background: #f5f5f5; color: #333; }
.app-container { display: flex; flex-direction: column; height: 100vh; }
.nav-bar {
  display: flex; gap: 4px; padding: 8px 16px; background: #fff;
  border-bottom: 1px solid #e0e0e0; flex-shrink: 0;
}
.nav-link {
  padding: 6px 16px; text-decoration: none; color: #666;
  border-radius: 6px; font-size: 14px; transition: all .15s;
}
.nav-link:hover { background: #f0f0f0; }
.nav-link.active { background: #e8f0fe; color: #1a73e8; font-weight: 600; }
.main-content { flex: 1; overflow: hidden; display: flex; flex-direction: column; }
</style>
