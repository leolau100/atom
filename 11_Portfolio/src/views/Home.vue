<template>
  <div id="top">
    <!-- Hero -->
    <section class="hero">
      <h1>{{ about.name }}</h1>
      <p class="slogan">{{ about.slogan }}</p>
      <p class="bio">{{ about.bio }}</p>
    </section>

    <!-- 产品列表 -->
    <section id="products" class="block">
      <h2 class="block-title">产品</h2>
      <div class="grid">
        <component
          :is="p.url ? 'a' : 'div'"
          v-for="p in visibleProducts"
          :key="p.name"
          class="card"
          :class="{ 'card-no-link': !p.url }"
          :style="{ '--tc': typeColors[p.type] || 'var(--accent2)' }"
          :href="p.url || undefined"
          :target="p.url ? '_blank' : undefined"
          rel="noopener"
        >
          <div class="card-head">
            <span class="card-name-wrap">
              <span v-if="p.icon" class="card-icon">
                <!-- 微信双气泡 -->
                <svg v-if="p.icon === 'wechat'" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true">
                  <path d="M9.4 3.6c-3.9 0-7 2.6-7 5.8 0 1.8 1 3.4 2.6 4.5l-.7 2.2 2.5-1.3c.8.2 1.7.4 2.6.4h.4c-.2-.5-.3-1-.3-1.6 0-3.1 2.9-5.6 6.5-5.6h.3c-.6-2.5-3.4-4.4-6.9-4.4Zm-2.5 3a1 1 0 1 1 0 2 1 1 0 0 1 0-2Zm5 0a1 1 0 1 1 0 2 1 1 0 0 1 0-2Z"/>
                  <path d="M15.6 9.9c-3.2 0-5.9 2.2-5.9 4.9s2.7 4.9 5.9 4.9c.7 0 1.4-.1 2-.3l2.2 1.2-.6-2c1.4-.9 2.3-2.3 2.3-3.8 0-2.7-2.7-4.9-5.9-4.9Zm-1.8 2.3a.9.9 0 1 1 0 1.8.9.9 0 0 1 0-1.8Zm3.6 0a.9.9 0 1 1 0 1.8.9.9 0 0 1 0-1.8Z"/>
                </svg>
                <!-- Markdown 编辑器 -->
                <svg v-else-if="p.icon === 'markdown'" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true">
                  <rect x="2.5" y="5" width="19" height="14" rx="2.5"/>
                  <path d="M6 15.5v-7l3 3.5 3-3.5v7" stroke-linejoin="round"/>
                  <path d="M16.5 8.5v6.2m0 0-2.1-2.1m2.1 2.1 2.1-2.1" stroke-linecap="round" stroke-linejoin="round"/>
                </svg>
                <!-- 游戏手柄 -->
                <svg v-else-if="p.icon === 'gamepad'" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true">
                  <path d="M7.2 7.5h9.6a4.6 4.6 0 0 1 4.5 5.6l-.7 3.1a2.4 2.4 0 0 1-4.3.9l-1.5-2H9.2l-1.5 2a2.4 2.4 0 0 1-4.3-.9l-.7-3.1a4.6 4.6 0 0 1 4.5-5.6Z" stroke-linejoin="round"/>
                  <path d="M8.6 10.6v3.2m-1.6-1.6h3.2" stroke-linecap="round"/>
                  <circle cx="15.3" cy="11" r="1" fill="currentColor" stroke="none"/>
                  <circle cx="17.5" cy="13.2" r="1" fill="currentColor" stroke="none"/>
                </svg>
              </span>
              <span class="card-name">{{ p.name }}</span>
            </span>
            <div class="card-badges">
              <span v-if="p.type" class="type-badge">{{ p.type }}</span>
              <span class="badge" :class="p.status === '已上线' ? 'on' : 'wip'">{{ p.status }}</span>
            </div>
          </div>
          <p class="card-tagline">{{ p.tagline }}</p>
          <p class="card-desc">{{ p.description }}</p>
          <div class="tags">
            <span v-for="t in p.tags" :key="t" class="tag">{{ t }}</span>
          </div>
          <div class="card-links">
            <span class="card-date">发布于 {{ p.published }}</span>
            <span v-if="p.url" class="lk">访问 ↗</span>
            <span v-else class="card-soon">即将开放 ↗</span>
            <a v-if="p.github" :href="p.github" target="_blank" rel="noopener" @click.stop>GitHub ↗</a>
            <a v-if="p.article" :href="p.article" target="_blank" rel="noopener" @click.stop>公众号文章 ↗</a>
            <button v-if="p.community" class="community-btn" type="button" @click.stop.prevent="openCommunity(p.community)">加入社群</button>
          </div>
        </component>
      </div>
    </section>

    <!-- 开发原则 -->
    <section id="principles" class="block">
      <h2 class="block-title">产品 / 开发原则</h2>
      <div class="principles">
        <div v-for="pr in principles" :key="pr.no" class="principle">
          <span class="pr-no">{{ String(pr.no).padStart(2, '0') }}</span>
          <div>
            <h3>{{ pr.title }}</h3>
            <p>{{ pr.desc }}</p>
          </div>
        </div>
      </div>
    </section>

    <!-- 博客 / 动态 -->
    <section id="blog" class="block">
      <h2 class="block-title">动态</h2>
      <ul class="posts">
        <li v-for="post in posts" :key="post.title" class="post">
          <span class="post-date">{{ post.date }}</span>
          <div>
            <h3>
              <a v-if="post.url" :href="post.url" target="_blank" rel="noopener" class="post-link">{{ post.title }} ↗</a>
              <template v-else>{{ post.title }}</template>
            </h3>
            <p>{{ post.excerpt }}</p>
          </div>
        </li>
      </ul>
    </section>

    <!-- 关于 / 联系 -->
    <section id="about" class="block">
      <h2 class="block-title">关于 / 联系</h2>
      <div class="about">
        <p>{{ about.bio }}</p>
        <div class="qr-card qr-clickable" @click="openQr({ img: about.wechatQr, title: '加我好友', tip: about.wechatTip, note: null })">
          <div class="qr-img">
            <img :src="about.wechatQr" alt="微信二维码"
                 @error="$event.target.style.opacity=0; $event.target.nextElementSibling.style.display='flex'">
            <span class="qr-ph">图片加载失败</span>
          </div>
          <span class="qr-tip">{{ about.wechatTip }}</span>
        </div>
      </div>
    </section>

    <!-- 支持 / 赞助 -->
    <section id="coffee" class="block">
      <h2 class="block-title">{{ coffee.title }}</h2>
      <div class="coffee">
        <p class="coffee-desc">{{ coffee.desc }}</p>
        <div class="coffee-codes">
          <div v-for="m in coffee.methods" :key="m.label" class="qr-card qr-clickable" @click="openQr({ img: m.img, title: m.label, tip: '扫码请我喝杯咖啡 ☕', note: null })">
            <div class="qr-img">
              <img :src="m.img" :alt="m.label"
                   @error="$event.target.style.opacity=0; $event.target.nextElementSibling.style.display='flex'">
              <span class="qr-ph">图片加载失败</span>
            </div>
            <span class="qr-tip">{{ m.label }}</span>
          </div>
        </div>
      </div>
    </section>

    <!-- 二维码弹窗 -->
    <Teleport to="body">
      <Transition name="modal">
        <div v-if="qrModal" class="modal-mask" @click.self="closeQrModal">
          <div class="modal-card" role="dialog" aria-modal="true">
            <button class="modal-close" type="button" aria-label="关闭" @click="closeQrModal">×</button>
            <h3 class="modal-title">{{ qrModal.title }}</h3>
            <p class="modal-tip">{{ qrModal.tip }}</p>
            <div class="modal-qr">
              <img :src="qrModal.img" alt="二维码"
                   @error="$event.target.style.opacity=0; $event.target.nextElementSibling.style.display='flex'">
              <span class="qr-ph">图片加载失败</span>
            </div>
            <p v-if="qrModal.note" class="modal-note">备注：<strong>{{ qrModal.note }}</strong></p>
          </div>
        </div>
      </Transition>
    </Teleport>
  </div>
</template>

<script setup>
import { computed, ref, onMounted, onUnmounted } from 'vue'
import { products, principles, posts, about, coffee } from '@/data/products.js'
const visibleProducts = computed(() => products.filter(p => !p.hidden))
// 产品类型 → 主题色（顶部色条 + 类型标签共用）
const typeColors = {
  '在线工具': '#0ea5c4',
  '微信公众号': '#07c160',
  '微信小游戏': '#f59e0b',
  '文档站': '#6366f1',
}

// 二维码弹窗：{ img, title, tip, note }，note 有值时显示红色备注行（加入社群场景）
const qrModal = ref(null)
const openCommunity = (note) => {
  qrModal.value = { img: about.wechatQr, title: '加入社群', tip: '扫码添加作者微信加入社群', note }
}
const openQr = (payload) => { qrModal.value = payload }
const closeQrModal = () => { qrModal.value = null }
const onEsc = (e) => { if (e.key === 'Escape') closeQrModal() }
onMounted(() => window.addEventListener('keydown', onEsc))
onUnmounted(() => window.removeEventListener('keydown', onEsc))
</script>

<style scoped>
.hero { padding: 72px 0 32px; text-align: center; }
.hero h1 {
  font-size: 52px;
  margin: 0 0 10px;
  letter-spacing: -1px;
  background: linear-gradient(100deg, #14202e 18%, var(--accent2) 55%, var(--accent) 92%);
  -webkit-background-clip: text;
  background-clip: text;
  -webkit-text-fill-color: transparent;
}
.slogan { color: var(--accent2); font-weight: 600; margin: 0 0 14px; font-size: 18px; }
.bio { color: var(--fg-dim); max-width: 720px; margin: 0 auto; font-size: 16px; }

.block { padding: 52px 0; border-top: 1px solid var(--border); }
.block-title {
  font-size: 26px;
  margin: 0 0 32px;
  position: relative;
  padding-left: 16px;
}
.block-title::before {
  content: '';
  position: absolute;
  left: 0; top: 4px; bottom: 4px;
  width: 5px; border-radius: 3px;
  background: linear-gradient(var(--accent2), var(--accent));
}

/* 产品卡片（白卡 + 科技点缀） */
.grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(320px, 1fr)); gap: 24px; }
.card {
  display: block;
  position: relative;
  overflow: hidden;
  background: var(--bg-soft);
  border: 1px solid var(--border);
  border-radius: var(--radius);
  padding: 28px;
  box-shadow: var(--shadow);
  transition: transform 0.2s, box-shadow 0.2s, border-color 0.2s;
}
/* 顶部类型色条 */
.card::before {
  content: '';
  position: absolute;
  top: 0; left: 0; right: 0;
  height: 4px;
  background: var(--tc, var(--accent2));
}
.card:hover { transform: translateY(-4px); border-color: rgba(14, 165, 196, 0.5); box-shadow: 0 14px 36px rgba(14, 165, 196, 0.18); }
.card-head { display: flex; align-items: center; justify-content: space-between; flex-wrap: wrap; gap: 10px 12px; }
.card-name-wrap { display: flex; align-items: center; gap: 9px; min-width: 0; }
.card-icon {
  flex: none;
  width: 32px; height: 32px;
  border-radius: 9px;
  background: color-mix(in srgb, var(--tc, var(--accent2)) 10%, transparent);
  color: var(--tc, var(--accent2));
  display: flex; align-items: center; justify-content: center;
}
.card-icon svg { width: 19px; height: 19px; }
.card-name { font-weight: 700; font-size: 17px; white-space: nowrap; }
.card-badges { display: flex; align-items: center; gap: 6px; flex: none; }
.type-badge {
  font-size: 11px; font-weight: 600; letter-spacing: 0.3px;
  padding: 3px 9px; border-radius: 999px; line-height: 1.4;
  color: var(--tc, var(--accent2));
  background: color-mix(in srgb, var(--tc, var(--accent2)) 12%, transparent);
  border: 1px solid color-mix(in srgb, var(--tc, var(--accent2)) 28%, transparent);
  white-space: nowrap;
}
.badge { font-size: 12px; padding: 3px 10px; border-radius: 999px; white-space: nowrap; }
.badge.on { background: rgba(7, 160, 80, 0.12); color: #067a3c; }
.badge.wip { background: rgba(20, 32, 46, 0.06); color: var(--fg-dim); }
.card-tagline { color: var(--accent2); margin: 12px 0 8px; font-size: 15px; font-weight: 500; }
.card-desc {
  color: var(--fg-dim);
  font-size: 15px;
  margin: 0 0 18px;
  display: -webkit-box;
  -webkit-line-clamp: 2;
  line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
  min-height: calc(15px * 1.8 * 2);
}
.tags { display: flex; flex-wrap: wrap; gap: 8px; margin-bottom: 18px; }
.tag { font-size: 12px; color: var(--fg-dim); background: rgba(14, 165, 196, 0.08); padding: 3px 10px; border-radius: 6px; }
.card-links { display: flex; align-items: center; gap: 18px; font-size: 14px; color: var(--accent2); }
.card-links .lk { color: var(--fg); }
.card-no-link { cursor: default; }
.card-soon { color: var(--fg-dim); opacity: 0.75; }
.card-links a:hover { text-decoration: underline; }
.card-date { margin-right: auto; font-size: 13px; color: var(--fg-dim); }

/* 加入社群按钮 */
.community-btn {
  font-size: 14px; font-weight: 600;
  color: var(--fg); cursor: pointer;
  background: color-mix(in srgb, var(--tc, var(--accent2)) 10%, transparent);
  border: 1px solid color-mix(in srgb, var(--tc, var(--accent2)) 30%, transparent);
  border-radius: 8px; padding: 3px 12px;
  transition: background 0.2s, border-color 0.2s, transform 0.15s;
}
.community-btn:hover {
  background: color-mix(in srgb, var(--tc, var(--accent2)) 18%, transparent);
  border-color: color-mix(in srgb, var(--tc, var(--accent2)) 55%, transparent);
  transform: translateY(-1px);
}

/* 加入社群 弹窗（Teleport 到 body，scoped 属性仍生效） */
.modal-mask {
  position: fixed; inset: 0; z-index: 999;
  background: rgba(20, 32, 46, 0.5);
  backdrop-filter: blur(4px);
  display: flex; align-items: center; justify-content: center;
  padding: 20px;
}
.modal-card {
  position: relative;
  width: 100%; max-width: 520px;
  max-height: calc(100vh - 40px);
  overflow-y: auto;
  background: var(--bg-soft);
  border: 1px solid var(--border);
  border-radius: var(--radius);
  box-shadow: 0 24px 64px rgba(10, 25, 40, 0.28);
  padding: 30px 28px 26px;
  text-align: center;
}
.modal-close {
  position: absolute; top: 8px; right: 10px;
  width: 30px; height: 30px; line-height: 1;
  font-size: 20px; color: var(--fg-dim);
  background: transparent; border: none; cursor: pointer;
  border-radius: 8px;
}
.modal-close:hover { background: rgba(20, 32, 46, 0.06); color: var(--fg); }
.modal-title { margin: 0 0 6px; font-size: 20px; }
.modal-tip { margin: 0 0 16px; font-size: 14px; color: var(--fg-dim); }
.modal-qr {
  /* 让图片按原图比例自然撑开，尽量大展示；受卡片宽度与视口高度约束 */
  width: fit-content;
  max-width: 100%;
  margin: 0 auto 14px;
  border-radius: 14px;
  background: #f3f6fa;
  border: 1px solid var(--border);
  position: relative;
  overflow: hidden;
  line-height: 0;
}
.modal-qr img { display: block; width: auto; height: auto; max-width: 100%; max-height: calc(100vh - 240px); max-height: calc(100dvh - 240px); }
.modal-qr .qr-ph { display: none; position: absolute; inset: 0; align-items: center; justify-content: center; color: var(--fg-dim); font-size: 13px; }
.modal-note {
  margin: 0; font-size: 15px; color: var(--fg-dim);
}
.modal-note strong {
  color: #e2593c;
  font-size: 17px; letter-spacing: 1px;
}

/* 弹窗过渡动画 */
.modal-enter-active, .modal-leave-active { transition: opacity 0.22s ease; }
.modal-enter-active .modal-card, .modal-leave-active .modal-card { transition: transform 0.22s ease; }
.modal-enter-from, .modal-leave-to { opacity: 0; }
.modal-enter-from .modal-card, .modal-leave-to .modal-card { transform: scale(0.92); }

/* 原则 */
.principles { display: grid; grid-template-columns: repeat(auto-fill, minmax(340px, 1fr)); gap: 28px 40px; }
.principle { display: flex; gap: 18px; align-items: flex-start; }
.pr-no {
  font-size: 32px; font-weight: 800; line-height: 1; min-width: 48px;
  background: linear-gradient(var(--accent2), var(--accent));
  -webkit-background-clip: text; background-clip: text; -webkit-text-fill-color: transparent;
}
.principle h3 { margin: 0 0 6px; font-size: 18px; }
.principle p { margin: 0; color: var(--fg-dim); font-size: 15px; }

/* 动态 */
.posts { list-style: none; padding: 0; margin: 0; display: grid; gap: 22px; }
.post { display: flex; gap: 24px; align-items: flex-start; padding-bottom: 22px; border-bottom: 1px solid var(--border); }
.post:last-child { border-bottom: none; padding-bottom: 0; }
.post-date { color: var(--accent2); font-size: 14px; min-width: 100px; padding-top: 4px; }
.post h3 { margin: 0 0 6px; font-size: 18px; }
.post-link { color: inherit; text-decoration: none; transition: color 0.2s; }
.post-link:hover { color: var(--accent2); text-decoration: underline; }
.post p { margin: 0; color: var(--fg-dim); font-size: 15px; }

/* 关于 */
.about p { color: var(--fg-dim); max-width: 720px; font-size: 16px; }
.about .qr-card { width: 300px; margin-top: 24px; }

/* 二维码卡片（关于区 + 咖啡区共用） */
.qr-card {
  background: var(--bg-soft);
  border: 1px solid var(--border);
  border-radius: var(--radius);
  box-shadow: var(--shadow);
  padding: 16px;
  text-align: center;
}
.qr-img {
  position: relative;
  width: 100%;
  aspect-ratio: 2 / 3;
  border-radius: 12px;
  background: #f3f6fa;
  overflow: hidden;
  display: flex;
  align-items: center;
  justify-content: center;
}
.qr-img img { width: 100%; height: 100%; object-fit: contain; display: block; }
.qr-ph {
  position: absolute; inset: 0;
  display: none;
  align-items: center; justify-content: center;
  color: var(--fg-dim); font-size: 13px;
}
.qr-tip { display: block; margin-top: 10px; font-size: 13px; color: var(--fg-dim); }
.qr-clickable { cursor: pointer; transition: border-color 0.2s, box-shadow 0.2s, transform 0.2s; }
.qr-clickable:hover { border-color: rgba(14, 165, 196, 0.5); box-shadow: 0 14px 36px rgba(14, 165, 196, 0.18); transform: translateY(-2px); }

/* 支持 / 咖啡 */
.coffee-desc { color: var(--fg-dim); font-size: 16px; max-width: 720px; margin: 0 0 28px; }
.coffee-codes { display: flex; flex-wrap: wrap; gap: 24px; }
.coffee-codes .qr-card { width: 280px; }

@media (max-width: 640px) {
  .about .qr-card { width: 260px; }
  .coffee-codes { justify-content: center; }
}
</style>
