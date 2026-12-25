/* 区域截图助手 - 页面内脚本
 * 工具栏图标点击后：划出工具面板（截图 / 动图按钮 + 历史列表）
 * 静态截图走 chrome.tabs.captureVisibleTab：原生分辨率、无授权横幅；
 * 动图走 getDisplayMedia + Canvas + GIF 编码，支持全屏 / 区域与实时尺寸、文件大小。
 * 截取后按「设置页」的选择，为图片外侧合成网格（mesh）渐变背景衬底（14 种预设 / 随机撞色、边框、圆角）
 * 注意：captureVisibleTab 会把页面上可见的 DOM 一起截进去，
 *       因此每次截取前必须先隐藏面板/框选层，截完再恢复。
 */
(() => {
  'use strict';
  if (window.__scCapExt) { window.__scCapExt.toggle(); return; }

  const Z = 2147483647;
  const ACC = '#3767e8';          // 主强调色：工作台蓝
  const ACC2 = '#6d5ce7';         // 辅助强调色：柔和紫

  /* ---------- 网格渐变（mesh / 极光）：base 底色 + 四周高饱和色团柔和融合 ----------
     每项 { n:名称, base:底色, b:[[颜色, x, y, 半径], ...] }，x/y 为 0~1 相对坐标。
     与 settings.js 保持一致。 */
  const MESH = [
    { n: '极光',   base: '#0b1626', b: [['#17c3a6', .10, .12, .70], ['#2f7dff', .08, .92, .78], ['#8b5cf6', .92, .80, .74], ['#22d3ee', .90, .06, .66]] },
    { n: '蜜桃日落', base: '#2a1233', b: [['#ff9a5a', .12, .10, .72], ['#ff5f8f', .88, .18, .70], ['#a24bd6', .82, .92, .78], ['#ffcf6b', .16, .88, .64]] },
    { n: '深海蓝', base: '#041226', b: [['#0ea5e9', .10, .14, .74], ['#2563eb', .86, .10, .70], ['#06b6d4', .82, .90, .76], ['#1e3a8a', .12, .88, .72]] },
    { n: '紫罗兰', base: '#160a2e', b: [['#7c3aed', .12, .12, .74], ['#c026d3', .88, .20, .70], ['#4f46e5', .82, .90, .76], ['#a855f7', .14, .86, .68]] },
    { n: '翡翠森林', base: '#04211a', b: [['#10b981', .12, .12, .74], ['#22d3ee', .86, .16, .70], ['#65a30d', .82, .90, .76], ['#059669', .14, .88, .70]] },
    { n: '玫瑰金', base: '#2b1418', b: [['#fb7185', .12, .10, .72], ['#f59e0b', .88, .16, .70], ['#e11d48', .84, .92, .76], ['#fda4af', .14, .88, .66]] },
    { n: '霓虹夜', base: '#0a0618', b: [['#ff2bd1', .10, .12, .72], ['#00e5ff', .90, .16, .72], ['#7c3aed', .84, .92, .76], ['#ff8a00', .12, .88, .66]] },
    { n: '落日橙', base: '#2b1500', b: [['#ff7a00', .12, .10, .74], ['#ffb703', .88, .18, .70], ['#ff4d6d', .82, .92, .74], ['#e8590c', .14, .88, .70]] },
    { n: '青柠薄荷', base: '#0a2018', b: [['#a3e635', .12, .12, .72], ['#2dd4bf', .88, .16, .72], ['#34d399', .82, .90, .74], ['#22d3ee', .14, .88, .68]] },
    { n: '糖果',   base: '#2b0f24', b: [['#f472b6', .12, .10, .72], ['#60a5fa', .88, .14, .72], ['#facc15', .84, .92, .72], ['#a78bfa', .14, .88, .68]] },
    { n: '石墨冷灰', base: '#14171c', b: [['#4b5563', .12, .12, .74], ['#0ea5e9', .88, .18, .68], ['#64748b', .82, .90, .74], ['#334155', .14, .88, .70]] },
    { n: '薰衣草', base: '#1a1030', b: [['#a78bfa', .12, .10, .74], ['#f0abfc', .88, .16, .70], ['#818cf8', .82, .92, .76], ['#c4b5fd', .14, .88, .68]] },
    { n: '奶油粉', base: '#f7ece6', b: [['#ffd6e8', .12, .12, .74], ['#ffe0b8', .88, .16, .72], ['#fbcfe8', .82, .90, .74], ['#fef3c7', .14, .88, .70]] },
    { n: '淡雾蓝', base: '#eef3fb', b: [['#bfdbfe', .12, .10, .74], ['#c7d2fe', .88, .16, .72], ['#a5f3fc', .84, .92, .74], ['#e0e7ff', .14, .88, .70]] }
  ];
  const DEFAULTS = { bgMode: 'fixed', bgIndex: 0, border: 'shadow', radius: 'round', dock: 'right', padding: null, gifMaxSide: 0 };
  const GIF_FPS = 12, GIF_MAX_MS = 60000;
  let gifSession = null;

  /* ---------- 内置 GIF 编码器（与 HTML 版一致，纯 JS、无依赖） ---------- */
  function quantizeFrame(data, w, h) {
    const buckets = new Map();
    for (let i = 0; i < data.length; i += 4) {
      const r = data[i], g = data[i + 1], b = data[i + 2];
      const key = ((r >> 4) << 8) | ((g >> 4) << 4) | (b >> 4);
      let bk = buckets.get(key);
      if (!bk) { bk = [0, 0, 0, 0]; buckets.set(key, bk); }
      bk[0]++; bk[1] += r; bk[2] += g; bk[3] += b;
    }
    const list = [];
    buckets.forEach((bk, key) => list.push({ key, n: bk[0], r: bk[1] / bk[0], g: bk[2] / bk[0], b: bk[3] / bk[0] }));
    list.sort((a, b) => b.n - a.n);
    const top = list.slice(0, 256);
    const palette = new Uint8Array(256 * 3);
    const keyToIdx = new Map();
    top.forEach((e, idx) => {
      palette[idx * 3] = e.r | 0; palette[idx * 3 + 1] = e.g | 0; palette[idx * 3 + 2] = e.b | 0;
      keyToIdx.set(e.key, idx);
    });
    const indices = new Uint8Array(w * h);
    const nearCache = new Map();
    let p = 0;
    for (let i = 0; i < data.length; i += 4, p++) {
      const r = data[i], g = data[i + 1], b = data[i + 2];
      const key = ((r >> 4) << 8) | ((g >> 4) << 4) | (b >> 4);
      let idx = keyToIdx.get(key);
      if (idx === undefined) {
        idx = nearCache.get(key);
        if (idx === undefined) {
          let best = 0, bd = Infinity;
          for (let c = 0; c < top.length; c++) {
            const dr = palette[c * 3] - r, dg = palette[c * 3 + 1] - g, db = palette[c * 3 + 2] - b;
            const d = dr * dr + dg * dg + db * db;
            if (d < bd) { bd = d; best = c; }
          }
          idx = best; nearCache.set(key, idx);
        }
      }
      indices[p] = idx;
    }
    return { palette, indices };
  }

  // “延迟添加”保证码宽升级同步；CLEAR 必须先按 12 位写出再重置。
  function lzwEncode(minCodeSize, indices) {
    const clear = 1 << minCodeSize, eoi = clear + 1;
    let codeSize = minCodeSize + 1;
    let next = eoi + 1;
    let map = new Map();
    const out = [];
    let buf = 0, bits = 0;
    const put = code => {
      buf |= code << bits;
      bits += codeSize;
      while (bits >= 8) { out.push(buf & 0xff); buf >>= 8; bits -= 8; }
    };
    let pendingKey = -1;
    const flushPending = () => {
      if (pendingKey < 0) return false;
      if (next >= 4096) {
        put(clear);
        map = new Map();
        next = eoi + 1;
        codeSize = minCodeSize + 1;
        pendingKey = -1;
        return true;
      } else {
        map.set(pendingKey, next);
        next++;
        if (next === (1 << codeSize) && codeSize < 12) codeSize++;
        pendingKey = -1;
        return false;
      }
    };
    put(clear);
    let prev = indices[0];
    for (let i = 1; i < indices.length; i++) {
      const k = indices[i];
      const key = (prev << 8) | k;
      const found = map.get(key);
      if (found !== undefined) { prev = found; continue; }
      put(prev);
      const cleared = flushPending();
      if (!cleared) pendingKey = key;
      prev = k;
    }
    put(prev);
    flushPending();
    put(eoi);
    if (bits > 0) out.push(buf & 0xff);
    return Uint8Array.from(out);
  }

  function GifEncoder(width, height) {
    this.w = width; this.h = height;
    this.chunks = []; this.frameCount = 0;
  }
  GifEncoder.prototype.addFrame = function (rgba, delayMs) {
    const q = quantizeFrame(rgba, this.w, this.h);
    const lzw = lzwEncode(8, q.indices);
    const parts = [];
    if (this.frameCount === 0) {
      const header = new Uint8Array(6 + 7);
      'GIF89a'.split('').forEach((ch, i) => header[i] = ch.charCodeAt(0));
      header[6] = this.w & 255; header[7] = this.w >> 8;
      header[8] = this.h & 255; header[9] = this.h >> 8;
      header[10] = 0; header[11] = 0; header[12] = 0;
      parts.push(header);
      parts.push(Uint8Array.from([0x21, 0xFF, 0x0B,
        0x4E, 0x45, 0x54, 0x53, 0x43, 0x41, 0x50, 0x45, 0x32, 0x2E, 0x30,
        0x03, 0x01, 0x00, 0x00, 0x00]));
    }
    const delay = Math.max(2, Math.round(delayMs / 10));
    parts.push(Uint8Array.from([0x21, 0xF9, 0x04, 0x04, delay & 255, delay >> 8, 0x00, 0x00]));
    const img = new Uint8Array(10);
    img[0] = 0x2C;
    img[5] = this.w & 255; img[6] = this.w >> 8;
    img[7] = this.h & 255; img[8] = this.h >> 8;
    img[9] = 0x87;
    parts.push(img, q.palette);
    parts.push(Uint8Array.from([8]));
    for (let i = 0; i < lzw.length; i += 255) {
      const n = Math.min(255, lzw.length - i);
      const b = new Uint8Array(n + 1);
      b[0] = n; b.set(lzw.subarray(i, i + n), 1);
      parts.push(b);
    }
    parts.push(Uint8Array.from([0]));
    let len = 0;
    parts.forEach(pt => len += pt.length);
    const chunk = new Uint8Array(len);
    let off = 0;
    parts.forEach(pt => { chunk.set(pt, off); off += pt.length; });
    this.chunks.push(chunk);
    this.frameCount++;
  };
  GifEncoder.prototype.finish = function () {
    return new Blob(this.chunks.concat([Uint8Array.from([0x3B])]), { type: 'image/gif' });
  };

  /* ---------- Ant Design 线性图标（SVG 内嵌，零网络依赖，颜色跟随 currentColor） ---------- */
  const ICONS = {
    /* 区域截图：虚线框选区 + 拖拽光标，语义上与“全屏/展开”区分开 */
    select: '<rect x="150" y="150" width="724" height="724" rx="58" fill="none" stroke="currentColor" stroke-width="62" stroke-dasharray="128 92" stroke-linecap="round"/><path d="M505 456 L505 855 L630 750 L690 885 L756 855 L696 735 L825 720 Z" fill="currentColor" stroke="currentColor" stroke-width="30" stroke-linejoin="round"/>',
    crop: '<path d="M855 160.1l-189.2 23.5c-6.6.8-9.3 8.8-4.7 13.5l54.7 54.7-153.5 153.5a8.03 8.03 0 000 11.3l45.1 45.1c3.1 3.1 8.2 3.1 11.3 0l153.6-153.6 54.7 54.7a7.94 7.94 0 0013.5-4.7L863.9 169a7.9 7.9 0 00-8.9-8.9zM416.6 562.3a8.03 8.03 0 00-11.3 0L251.8 715.9l-54.7-54.7a7.94 7.94 0 00-13.5 4.7L160.1 855c-.6 5.2 3.7 9.5 8.9 8.9l189.2-23.5c6.6-.8 9.3-8.8 4.7-13.5l-54.7-54.7 153.6-153.6c3.1-3.1 3.1-8.2 0-11.3l-45.2-45z"/>',
    desktop: '<path d="M928 140H96c-17.7 0-32 14.3-32 32v496c0 17.7 14.3 32 32 32h380v112H304c-8.8 0-16 7.2-16 16v48c0 4.4 3.6 8 8 8h432c4.4 0 8-3.6 8-8v-48c0-8.8-7.2-16-16-16H548V700h380c17.7 0 32-14.3 32-32V172c0-17.7-14.3-32-32-32zm-40 488H136V212h752v416z"/>',
    delete: '<path d="M360 184h-8c4.4 0 8-3.6 8-8v8h304v-8c0 4.4 3.6 8 8 8h-8v72h72v-80c0-35.3-28.7-64-64-64H352c-35.3 0-64 28.7-64 64v80h72v-72zm504 72H160c-17.7 0-32 14.3-32 32v32c0 4.4 3.6 8 8 8h60.4l24.7 523c1.6 34.1 29.8 61 63.9 61h454c34.2 0 62.3-26.8 63.9-61l24.7-523H888c4.4 0 8-3.6 8-8v-32c0-17.7-14.3-32-32-32zM731.3 840H292.7l-24.2-512h487l-24.2 512z"/>',
    close: '<path fill-rule="evenodd" d="M799.86 166.31c.02 0 .04.02.08.06l57.69 57.7c.04.03.05.05.06.08a.12.12 0 010 .06c0 .03-.02.05-.06.09L569.93 512l287.7 287.7c.04.04.05.06.06.09a.12.12 0 010 .07c0 .02-.02.04-.06.08l-57.7 57.69c-.03.04-.05.05-.07.06a.12.12 0 01-.07 0c-.03 0-.05-.02-.09-.06L512 569.93l-287.7 287.7c-.04.04-.06.05-.09.06a.12.12 0 01-.07 0c-.02 0-.04-.02-.08-.06l-57.69-57.7c-.04-.03-.05-.05-.06-.07a.12.12 0 010-.07c0-.03.02-.05.06-.09L454.07 512l-287.7-287.7c-.04-.04-.05-.06-.06-.09a.12.12 0 010-.07c0-.02.02-.04.06-.08l57.7-57.69c.03-.04.05-.05.07-.06a.12.12 0 01.07 0c.03 0 .05.02.09.06L512 454.07l287.7-287.7c.04-.04.06-.05.09-.06a.12.12 0 01.07 0z"/>',
    download: '<path d="M505.7 661a8 8 0 0 0 12.6 0l112-141.7c4.1-5.2.4-12.9-6.3-12.9h-74.1V168c0-4.4-3.6-8-8-8h-60c-4.4 0-8 3.6-8 8v338.3H400c-6.7 0-10.4 7.7-6.3 12.9l112 141.8zM878 626h-60c-4.4 0-8 3.6-8 8v154H214V634c0-4.4-3.6-8-8-8h-60c-4.4 0-8 3.6-8 8v198c0 17.7 14.3 32 32 32h684c17.7 0 32-14.3 32-32V634c0-4.4-3.6-8-8-8z"/>',
    picture: '<path d="M928 160H96c-17.7 0-32 14.3-32 32v640c0 17.7 14.3 32 32 32h832c17.7 0 32-14.3 32-32V192c0-17.7-14.3-32-32-32zm-40 632H136v-39.9l138.5-164.3 150.1 178L658.1 489 888 761.6V792zm0-129.8L664.2 396.8c-3.2-3.8-9-3.8-12.2 0L424.6 666.4l-144-170.7c-3.2-3.8-9-3.8-12.2 0L136 652.7V232h752v430.2zM304 456a88 88 0 100-176 88 88 0 000 176zm0-116c15.5 0 28 12.5 28 28s-12.5 28-28 28-28-12.5-28-28 12.5-28 28-28z"/>',
    film: '<rect x="64" y="160" width="896" height="704" rx="64" fill="none" stroke="currentColor" stroke-width="64"/><path d="M256 160v704M768 160v704M64 352h192M64 672h192M768 352h192M768 672h192" fill="none" stroke="currentColor" stroke-width="64"/>',
    camera: '<path d="M864 248H728l-32.4-90.8a32.07 32.07 0 00-30.2-21.2H358.6c-13.5 0-25.6 8.5-30.1 21.2L296 248H160c-44.2 0-80 35.8-80 80v456c0 44.2 35.8 80 80 80h704c44.2 0 80-35.8 80-80V328c0-44.2-35.8-80-80-80zm8 536c0 4.4-3.6 8-8 8H160c-4.4 0-8-3.6-8-8V328c0-4.4 3.6-8 8-8h186.7l17.1-47.8 22.9-64.2h250.5l22.9 64.2 17.1 47.8H864c4.4 0 8 3.6 8 8v456zM512 384c-88.4 0-160 71.6-160 160s71.6 160 160 160 160-71.6 160-160-71.6-160-160-160zm0 256c-53 0-96-43-96-96s43-96 96-96 96 43 96 96-43 96-96 96z"/>',
    edit: '<path d="M257.7 752c2 0 4-.2 6-.5L431.9 722c2-.4 3.9-1.3 5.3-2.8l423.9-423.9a9.96 9.96 0 0 0 0-14.1L694.9 114.9c-1.9-1.9-4.4-2.9-7.1-2.9s-5.2 1-7.1 2.9L256.8 538.8c-1.5 1.5-2.4 3.3-2.8 5.3l-29.5 168.2a33.5 33.5 0 0 0 9.4 29.8c6.6 6.4 14.9 9.9 23.8 9.9zm67.4-174.4L687.8 215l73.3 73.3-362.7 362.6-88.9 15.7 15.6-89zM880 836H144c-17.7 0-32 14.3-32 32v36c0 4.4 3.6 8 8 8h784c4.4 0 8-3.6 8-8v-36c0-17.7-14.3-32-32-32z"/>',
    clock: '<path d="M512 64C264.6 64 64 264.6 64 512s200.6 448 448 448 448-200.6 448-448S759.4 64 512 64zm0 820c-205.4 0-372-166.6-372-372s166.6-372 372-372 372 166.6 372 372-166.6 372-372 372z"/><path d="M686.7 638.6L544.1 535.5V288c0-4.4-3.6-8-8-8H488c-4.4 0-8 3.6-8 8v275.4c0 2.6 1.2 5 3.3 6.5l165.4 120.6c3.6 2.6 8.6 1.8 11.2-1.7l28.6-39c2.6-3.7 1.8-8.7-1.8-11.2z"/>',
    setting: '<path d="M505.7 661a8 8 0 0012.6 0l112-141.7c4.1-5.2.4-12.9-6.3-12.9h-74.1V168c0-4.4-3.6-8-8-8h-60c-4.4 0-8 3.6-8 8v338.3H400c-6.7 0-10.4 7.7-6.3 12.9l112 141.8z"/>'
  };
  // 框选四角（区域截图）：四个 L 形角块，线粗 64/1024 与 Ant Design 线性图标一致
  ICONS.select = '<path d="M128 320V128h192v64H192v128h-64zM704 128h192v192h-64V192h-128v-64zM128 704h64v128h128v64H128V704zM896 704v192H704v-64h128v-128h64z"/>';
  // 齿轮（Material 24 网格，单独 viewBox）
  const GEAR = '<path d="M19.14 12.94c.04-.3.06-.61.06-.94 0-.32-.02-.64-.07-.94l2.03-1.58a.49.49 0 00.12-.61l-1.92-3.32a.49.49 0 00-.59-.22l-2.39.96c-.5-.38-1.03-.7-1.62-.94l-.36-2.54a.48.48 0 00-.48-.41h-3.84c-.24 0-.43.17-.47.41l-.36 2.54c-.59.24-1.13.57-1.62.94l-2.39-.96c-.24-.08-.5 0-.65.22L2.74 8.87c-.12.21-.08.47.12.61l2.03 1.58c-.05.3-.09.63-.09.94s.02.64.07.94l-2.03 1.58a.49.49 0 00-.12.61l1.92 3.32c.12.22.37.29.59.22l2.39-.96c.5.38 1.03.7 1.62.94l.36 2.54c.05.24.24.41.48.41h3.84c.24 0 .44-.17.47-.41l.36-2.54c.59-.24 1.13-.56 1.62-.94l2.39.96c.22.08.47 0 .59-.22l1.92-3.32c.12-.22.07-.47-.12-.61l-2.01-1.58zM12 15.6a3.6 3.6 0 110-7.2 3.6 3.6 0 010 7.2z"/>';
  const ic = (n, s = 16) => `<svg viewBox="0 0 1024 1024" width="${s}" height="${s}" fill="currentColor" style="vertical-align:-.125em;flex:none">${ICONS[n]}</svg>`;
  const gear = (s = 15) => `<svg viewBox="0 0 24 24" width="${s}" height="${s}" fill="currentColor" style="vertical-align:-.125em;flex:none">${GEAR}</svg>`;

  /* ---------- Shadow DOM 容器 ---------- */
  const host = document.createElement('div');
  host.style.cssText = `all:initial;position:fixed;z-index:${Z};top:0;left:0;width:0;height:0;`;
  const shadow = host.attachShadow({ mode: 'open' });
  (document.body || document.documentElement).appendChild(host);

  const style = document.createElement('style');
  style.textContent = `
    * { box-sizing: border-box; margin: 0; padding: 0; font-family: system-ui, "Microsoft YaHei", sans-serif; }
    .panel {
      position: fixed; display: flex; flex-direction: column;
      background: linear-gradient(160deg,#fbfdff 0%,#f5f8ff 58%,#f8f5ff 100%);
      transition: transform .25s ease; color: #273449;
    }
    /* 停靠位置：右（默认）/ 左 / 上 / 下 */
    .dock-right { top: 0; right: 0; width: 284px; height: 100vh; border-left: 1px solid #dbe6f5; box-shadow: -18px 0 48px rgba(51,65,85,.18); transform: translateX(110%); }
    .dock-left { top: 0; left: 0; width: 284px; height: 100vh; border-right: 1px solid #dbe6f5; box-shadow: 18px 0 48px rgba(51,65,85,.18); transform: translateX(-110%); }
    .dock-top { top: 0; left: 0; width: 100vw; max-height: 56vh; border-bottom: 1px solid #dbe6f5; box-shadow: 0 18px 48px rgba(51,65,85,.18); transform: translateY(-110%); }
    .dock-bottom { bottom: 0; left: 0; width: 100vw; max-height: 56vh; border-top: 1px solid #dbe6f5; box-shadow: 0 -18px 48px rgba(51,65,85,.18); transform: translateY(110%); }
    .panel.open { transform: none; }
    /* 上/下停靠：历史改为横向滑动条 */
    .dock-top .list, .dock-bottom .list { flex-direction: row; overflow-x: auto; overflow-y: hidden; padding: 6px 12px 14px; }
    .dock-top .item, .dock-bottom .item { width: 268px; flex: none; }
    .hdr { display: flex; justify-content: space-between; align-items: center; gap: 5px; padding: 14px 12px 11px; border-bottom: 1px solid #e9eef6; background: rgba(255,255,255,.7); }
    .hdr .logo { font-size: 14px; font-weight: 750; display: flex; align-items: center; gap: 7px; color: #273449; white-space: nowrap; }
    .hdr .logo .logo-img { width: 25px; height: 25px; flex: none; border-radius: 8px; box-shadow: 0 4px 10px rgba(55,103,232,.18); }
    .hdr .icon-btn { cursor: pointer; color: #8492a6; width: 27px; height: 27px; border-radius: 8px; display: inline-flex; align-items: center; justify-content: center; transition: color .15s,background .15s; }
    .hdr .icon-btn:hover { color: ${ACC}; background: #edf3ff; }
    .hdr .icon-btn.x:hover, .hdr .icon-btn.clr:hover { color: #e11d48; background: #fff1f2; }
    .hdr .spacer { flex: 1; }
    .btns { display: flex; gap: 10px; padding: 12px; align-items: stretch; }
    .ibtn {
      flex: 1; display: flex; align-items: center; justify-content: center; gap: 7px;
      height: 42px; border-radius: 13px; cursor: pointer;
      font-family: system-ui, "Microsoft YaHei", sans-serif; font-weight: 700; font-size: 14px; color: #475569;
      background: rgba(255,255,255,.9); border: 1px solid #dfe6f2;
      box-shadow: 0 5px 15px rgba(71,85,105,.06); transition: transform .15s,box-shadow .15s,border-color .15s;
    }
    .ibtn .i { display: inline-flex; }
    .ibtn:hover { transform: translateY(-2px); border-color: #b9cdf8; box-shadow: 0 10px 22px rgba(71,85,105,.1); }
    .ibtn.primary {
      background: linear-gradient(135deg,#3478f6,#5b5bd6); color: #fff;
      border: 1px solid transparent; box-shadow: 0 10px 24px rgba(55,103,232,.24);
    }
    .ibtn.primary:hover { box-shadow: 0 14px 28px rgba(55,103,232,.3); }
    .ibtn.primary .i svg { width: 18px; height: 18px; }
    /* 整页截图：右侧小方形纯图标按钮 */
    .ibtn.mini { flex: none; width: 42px; height: 42px; padding: 0; border-radius: 13px; font-size: 0; gap: 0; color: ${ACC}; background: #edf3ff; }
    .ibtn.mini .i svg { width: 20px; height: 20px; }
    .gif-wrap { position: relative; padding: 0 12px 10px; }
    .gif-open { width: 100%; height: 40px; display: flex; align-items: center; justify-content: center; gap: 7px; border-radius: 12px; border: 1px solid #dfe6f2; background: rgba(255,255,255,.9); color: #475569; cursor: pointer; font-size: 13px; font-weight: 700; transition: .15s; }
    .gif-open:hover, .gif-open.active { color: ${ACC}; border-color: #b9cdf8; background: #f2f6ff; }
    .gif-open .i { display: inline-flex; }
    .gif-open .caret { margin-left: auto; margin-right: 12px; color: #94a3b8; }
    .gif-open .i { margin-left: auto; }
    .gif-menu { position: absolute; left: 12px; right: 12px; bottom: calc(100% - 4px); display: none; padding: 6px; border-radius: 13px; background: rgba(255,255,255,.98); border: 1px solid #dfe6f2; box-shadow: 0 16px 38px rgba(51,65,85,.2); }
    .gif-menu.open { display: block; }
    .gif-menu button { width: 100%; display: flex; align-items: center; gap: 9px; padding: 10px; border: 0; border-radius: 9px; background: transparent; color: #475569; cursor: pointer; font-size: 12px; font-weight: 600; text-align: left; }
    .gif-menu button:hover { color: ${ACC}; background: #edf3ff; }
    .gif-ov { position: fixed; inset: 0; background: rgba(241,245,249,.72); backdrop-filter: blur(10px); color: #475569; user-select: none; overflow: hidden; }
    .gif-stage { position: absolute; overflow: hidden; border-radius: 20px; background: #0f172a; box-shadow: 0 0 0 1px rgba(255,255,255,.95),0 30px 80px rgba(71,85,105,.24),0 0 0 6px rgba(55,103,232,.08); }
    .gif-stage video { width: 100%; height: 100%; display: block; }
    .gif-mirror { position: absolute; left: 10px; top: 10px; display: flex; align-items: center; gap: 8px; padding: 6px 12px; border-radius: 999px; background: rgba(255,255,255,.94); border: 1px solid #dbe6f5; box-shadow: 0 6px 20px rgba(51,65,85,.14); font-size: 11px; font-weight: 600; pointer-events: none; }
    .gif-live { width: 8px; height: 8px; border-radius: 50%; background: #3b82f6; box-shadow: 0 0 0 3px #dbeafe; }
    .gif-sel { position: absolute; display: none; border: 2px solid ${ACC}; border-radius: 10px; background: rgba(55,103,232,.09); box-sizing: border-box; pointer-events: none; }
    .gif-size { position: absolute; left: 0; top: -29px; padding: 4px 9px; border-radius: 8px; background: ${ACC}; color: #fff; font: 700 11px Consolas,monospace; white-space: nowrap; }
    .gif-tip { position: fixed; left: 50%; top: 18px; transform: translateX(-50%); max-width: calc(100vw - 24px); padding: 11px 16px; border-radius: 14px; background: rgba(255,255,255,.96); border: 1px solid #dfe7f2; box-shadow: 0 16px 42px rgba(51,65,85,.18); font-size: 12px; font-weight: 600; white-space: nowrap; pointer-events: none; }
    .gif-tip strong { color: #273449; margin-right: 8px; }
    .gif-tip span { color: #8492a6; font-weight: 400; }
    .gif-bar { position: fixed; left: 50%; bottom: 22px; transform: translateX(-50%); display: none; align-items: center; gap: 10px; max-width: calc(100vw - 24px); padding: 10px 14px; border-radius: 16px; background: rgba(255,255,255,.97); border: 1px solid #dfe7f2; box-shadow: 0 18px 46px rgba(51,65,85,.2); white-space: nowrap; }
    .gif-status { min-width: 0; max-width: 560px; overflow: hidden; text-overflow: ellipsis; color: #526177; font: 600 12px Consolas,"Microsoft YaHei",sans-serif; }
    .gif-rec-btn { flex: none; padding: 8px 15px; border-radius: 999px; border: 1px solid #dbe4ef; background: #f1f5f9; color: #475569; cursor: pointer; font-size: 12px; font-weight: 700; }
    .gif-rec-btn.rec { border-color: transparent; background: linear-gradient(180deg,#ff7a66,#e8452f); color: #fff; }
    .gif-rec-btn.save { border-color: transparent; background: linear-gradient(135deg,#3478f6,#5b5bd6); color: #fff; }
    .gif-count { position: fixed; left: 50%; top: 50%; transform: translate(-50%,-50%); min-width: 180px; padding: 24px 30px; border-radius: 24px; background: rgba(255,255,255,.95); border: 1px solid #fff; box-shadow: 0 24px 70px rgba(51,65,85,.24); text-align: center; pointer-events: none; }
    .gif-count strong { display: block; color: ${ACC}; font-size: 72px; line-height: 1; }
    .gif-count span { display: block; margin-top: 12px; color: #526177; font-size: 13px; font-weight: 650; }
    @keyframes gif-pop { from { opacity: .25; transform: scale(.72); } to { opacity: 1; transform: scale(1); } }
    .gif-count strong { animation: gif-pop .35s ease-out; }
    .list { flex: 1; overflow-y: auto; padding: 6px 12px 16px; display: flex; flex-direction: column; gap: 10px; scrollbar-width: thin; scrollbar-color: #b9cdf8 transparent; }
    .list::-webkit-scrollbar { width: 6px; height: 6px; }
    .list::-webkit-scrollbar-track { background: transparent; margin: 4px 0; }
    .list::-webkit-scrollbar-thumb { background: #b9cdf8; border-radius: 999px; }
    .list::-webkit-scrollbar-thumb:hover { background: #8fb1ef; }
    .list::-webkit-scrollbar-corner { background: transparent; }
    .item { position: relative; display: flex; align-items: center; gap: 8px; padding: 8px; border-radius: 14px; background: linear-gradient(135deg,#fff,#f8faff); border: 1px solid #e2e9f3; box-shadow: 0 5px 16px rgba(71,85,105,.07); transition: border-color .15s,box-shadow .15s; }
    .item:hover { border-color: #b9cdf8; }
    /* 一、勾选框：最左侧与缩略图并排，不悬浮、不压图 */
    .item .chk { flex: none; width: 18px; height: 18px; border-radius: 6px; cursor: pointer;
                 border: 1.5px solid #b7c3d4; background: #fff; display: flex; align-items: center; justify-content: center;
                 font: 700 12px/1 system-ui; color: transparent; transition: all .12s; }
    .item .chk::after { content: '✓'; }
    .item .chk:hover { border-color: ${ACC}; }
    .item.checked .chk { background: linear-gradient(135deg,#3478f6,#6d5ce7); border-color: transparent; color: #fff; }
    .item .thumb { flex: none; }
    .item .thumb img { width: 72px; height: 72px; display: block; cursor: zoom-in; background: #f1f5f9; border-radius: 9px; object-fit: contain; border: 1px solid #e2e8f0; }
    .item .thumb img:hover { border-color: ${ACC}; box-shadow: 0 0 0 2px #dbe7ff; }
    /* 三、信息列：标题 / 时间·大小 / 操作，三行同一条左基线 */
    .item .info { flex: 1; min-width: 0; display: flex; flex-direction: column; gap: 4px; font-size: 11px; color: #8492a6; }
    .item .title { font-size: 12px; font-weight: 700; color: #273449; outline: none; width: 100%; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; border-bottom: 1px dashed transparent; }
    .item .title:hover { border-bottom-color: #b9cdf8; }
    .item .title:focus { border-bottom-color: ${ACC}; }
    .item .title:empty::before { content: '未命名（点击编辑）'; color: #94a3b8; font-weight: 400; }
    .item .meta { display: flex; flex-direction: column; align-items: flex-start; gap: 1px; font-family: Consolas,monospace; white-space: nowrap; overflow: hidden; }
    .item .meta-main { display: flex; align-items: center; gap: 4px; max-width: 100%; }
    .item .meta svg { flex: none; opacity: .65; }
    .item .meta .sep { opacity: .45; }
    .item .meta .dims { color: #64748b; font-size: 10px; letter-spacing: .02em; }
    /* 选中高亮用 inset 内描边：不占卡片外部空间，顶部卡片不会再被滚动容器切掉 */
    .item.checked { border-color: #c9d8fb; box-shadow: inset 0 0 0 2px #6d8ff0,0 5px 18px rgba(55,103,232,.13); }
    .dlall { position: relative; }
    .dlall .badge { position: absolute; right: -3px; top: -4px; min-width: 15px; height: 15px; padding: 0 3px; border-radius: 999px;
                    background: linear-gradient(135deg,#4f7df3,${ACC2}); color: #fff; font: 700 10px/15px system-ui; text-align: center; display: none; box-shadow: 0 2px 8px rgba(55,103,232,.3); }
    .dlall.has .badge { display: block; }
    .ops { display: flex; align-items: center; gap: 5px; }
    .ops span { cursor: pointer; font-size: 11px; display: inline-flex; align-items: center; gap: 3px; padding: 3px 7px; border-radius: 7px; transition: background .12s,color .12s; }
    .ops .dl { color: #315fc9; background: #eaf1ff; }
    .ops .dl:hover { color: #1d4ed8; background: #dbe8ff; }
    .ops .del { color: #8492a6; background: #f1f5f9; padding: 3px 6px; }
    .ops .del:hover { color: #e11d48; background: #fff1f2; }
    .empty { color: #94a3b8; text-align: center; padding: 24px 6px; font-size: 12px; line-height: 1.9; }
    .empty .e-ico { display: block; margin-bottom: 6px; opacity: .5; }
    .ov { position: fixed; inset: 0; background: rgba(15,23,42,.42); cursor: crosshair; user-select: none; }
    .band { position: absolute; display: none; border: 2px solid ${ACC}; background: rgba(55,103,232,.09);
            box-shadow: 0 0 0 9999px rgba(15,23,42,.46),0 0 22px rgba(55,103,232,.28); }
    .band .sz { position: absolute; left: 0; top: -26px; color: #fff; background: linear-gradient(135deg,${ACC},${ACC2}); font: 700 12px Consolas,monospace;
                padding: 3px 9px; border-radius: 999px; white-space: nowrap; }
    .hint { position: absolute; left: 50%; top: 18px; transform: translateX(-50%); background: rgba(255,255,255,.96);
            color: #475569; padding: 9px 18px; border-radius: 999px; border: 1px solid #dbe6f5;
            font: 13px system-ui,"Microsoft YaHei",sans-serif; white-space: nowrap; pointer-events: none; box-shadow: 0 12px 32px rgba(51,65,85,.18); }
    .toast { position: fixed; left: 50%; bottom: 60px; transform: translateX(-50%); background: rgba(255,255,255,.97); color: #334155;
             padding: 11px 22px; border-radius: 14px; border: 1px solid #dbe6f5; font: 13px/1.6 system-ui,"Microsoft YaHei",sans-serif;
             box-shadow: 0 14px 40px rgba(51,65,85,.18); }
    .lb { position: fixed; inset: 0; background: rgba(15,23,42,.82); display: flex; align-items: center; justify-content: center; cursor: zoom-out; }
    .lb img { max-width: 92vw; max-height: 92vh; border-radius: 14px; box-shadow: 0 30px 90px rgba(0,0,0,.4); }
  `;
  shadow.appendChild(style);

  /* ---------- 面板 ---------- */
  const panel = document.createElement('div');
  panel.className = 'panel dock-right';
  panel.innerHTML = `
    <div class="hdr">
      <span class="logo"><img class="logo-img" src="${chrome.runtime.getURL('icons/icon128.png')}" alt="">截图助手</span><span class="spacer"></span>
      <span class="icon-btn set" title="打开设置（截图外观 / 动图清晰度 / 面板位置）">${gear(16)}</span>
      <span class="icon-btn dlall" title="下载所选（先在条目左侧勾选）">${ic('download', 15)}<span class="badge">0</span></span>
      <span class="icon-btn clr" title="清空历史">${ic('delete', 15)}</span>
      <span class="icon-btn x" title="收起面板（再次点击工具栏图标可展开）">${ic('close', 15)}</span>
    </div>
    <div class="btns">
      <button class="ibtn primary cap-region" title="拖拽框选任意区域，松开即存"><span class="i">${ic('select', 18)}</span>区域截图</button>
      <button class="ibtn mini cap-full" title="整页截图：一键截取当前视口"><span class="i">${ic('desktop', 20)}</span></button>
    </div>
    <div class="gif-wrap">
      <button class="gif-open" title="录制全屏或区域动图"><span class="i">${ic('film', 18)}</span>录制动图<span class="caret">▾</span></button>
      <div class="gif-menu"><button data-mode="full">${ic('desktop', 16)}全屏录制</button><button data-mode="region">${ic('select', 16)}区域录制</button></div>
    </div>
    <div class="list"></div>
  `;
  shadow.appendChild(panel);
  const listEl = panel.querySelector('.list');

  /* ---------- 历史 ---------- */
  const history = [];
  const ts = () => {
    const d = new Date(), p = n => String(n).padStart(2, '0');
    return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}_${p(d.getHours())}-${p(d.getMinutes())}-${p(d.getSeconds())}`;
  };
  const fmtSize = b => b > 1048576 ? (b / 1048576).toFixed(1) + ' MB' : Math.round(b / 1024) + ' KB';
  const hm = () => {
    const d = new Date(), p = n => String(n).padStart(2, '0');
    return `${p(d.getHours())}:${p(d.getMinutes())}:${p(d.getSeconds())}`;
  };

  function downloadItem(h) {
    const ext = h.kind === 'gif' ? 'gif' : 'png';
    const fallback = ext === 'gif' ? '动图' : '截图';
    let base = (h.title || h.name || fallback).replace(/[\\/:*?"<>|]/g, '_').trim() || fallback;
    base = base.replace(/\.(png|gif)$/i, '');
    const a = document.createElement('a');
    a.href = h.url; a.download = base + '.' + ext; a.click();
  }
  function addHistory(blob, kind, width, height) {
    const label = kind === 'gif' ? '动图' : '截图';
    const item = { blob, kind, name: label + '_' + ts() + '.' + kind, size: blob.size, time: hm(), url: URL.createObjectURL(blob), title: label + ' ' + (history.length + 1), sel: false, width, height };
    history.unshift(item);
    render();
    listEl.scrollTop = 0;
    return item;
  }
  function updateDlAll() {
    const el = panel.querySelector('.dlall'); if (!el) return;
    const n = history.filter(h => h.sel).length;
    el.querySelector('.badge').textContent = n;
    el.classList.toggle('has', n > 0);
  }
  function render() {
    if (!history.length) {
      listEl.innerHTML = `<div class="empty"><span class="e-ico">${ic('picture', 34)}</span>还没有截图或动图<br>点上方按钮开始</div>`;
      updateDlAll();
      return;
    }
    listEl.innerHTML = '';
    history.forEach((h, i) => {
      const d = document.createElement('div');
      d.className = 'item' + (h.sel ? ' checked' : '');
      d.innerHTML = `<span class="chk" title="勾选 / 取消"></span>
        <span class="thumb"><img src="${h.url}" alt="${h.kind === 'gif' ? '动图' : '截图'}缩略图" title="点击全屏预览"></span>
        <div class="info"><span class="title" contenteditable="true" title="点击编辑标题">${h.title || ''}</span>
        <span class="meta"><span class="meta-main">${ic('clock', 12)}${h.time}<span class="sep">·</span>${fmtSize(h.size)}</span><span class="dims">${h.width && h.height ? `${h.width}×${h.height} px` : '读取尺寸…'}</span></span>
        <span class="ops"><span class="dl" title="下载">${ic('download', 13)}下载</span><span class="del" title="删除">${ic('close', 13)}</span></span></div>`;
      d.querySelector('img').onclick = () => {
        const lb = document.createElement('div');
        lb.className = 'lb';
        lb.innerHTML = `<img src="${h.url}">`;
        lb.onclick = () => lb.remove();
        shadow.appendChild(lb);
      };
      const te = d.querySelector('.title');
      te.addEventListener('blur', () => { h.title = te.textContent.trim(); });
      te.addEventListener('keydown', ev => { if (ev.key === 'Enter') { ev.preventDefault(); te.blur(); } });
      d.querySelector('.chk').onclick = () => { h.sel = !h.sel; d.classList.toggle('checked', h.sel); updateDlAll(); };
      d.querySelector('.dl').onclick = () => downloadItem(h);
      d.querySelector('.del').onclick = () => { URL.revokeObjectURL(h.url); history.splice(i, 1); render(); };
      listEl.appendChild(d);
    });
    updateDlAll();
  }
  render();

  panel.querySelector('.clr').onclick = () => {
    history.forEach(h => URL.revokeObjectURL(h.url));
    history.length = 0; render();
  };
  panel.querySelector('.set').onclick = () => {
    try { chrome.runtime.sendMessage({ msg: 'sc-open-settings' }); } catch (e) {}
  };
  panel.querySelector('.dlall').onclick = () => {
    const sel = history.filter(h => h.sel);
    if (!sel.length) { toast('请先在记录左侧勾选要下载的内容'); return; }
    sel.forEach((h, i) => setTimeout(() => downloadItem(h), i * 350));
    toast(`${ic('download', 14)} 开始下载 ${sel.length} 条记录`);
  };
  panel.querySelector('.x').onclick = () => setOpen(false);

  function toast(msg, ms = 3000) {
    const t = document.createElement('div');
    t.className = 'toast'; t.innerHTML = msg;
    shadow.appendChild(t);
    setTimeout(() => t.remove(), ms);
  }

  /* ---------- 面板开关 ---------- */
  let open = false;
  function setOpen(v) { open = v; panel.classList.toggle('open', v); }
  function toggle() {
    if (gifSession) { toast('动图录制中，请使用录制控制条'); return; }
    setOpen(!open);
  }

  /* ---------- 截图飞入历史动画：从截取位置缩位移到第一个缩略图槽位 ---------- */
  function flyToHistory(start, url) {
    const imgTarget = listEl.querySelector('.item img');
    if (!imgTarget) return;
    // 临时关闭过渡、置为展开态，读取该缩略图完全展开时的最终坐标（脚本内同步还原，不产生可见闪烁）
    const prevTrans = panel.style.transition, prevOpen = panel.classList.contains('open');
    panel.style.transition = 'none'; panel.classList.add('open'); void panel.offsetWidth;
    const tr = imgTarget.getBoundingClientRect();
    if (!prevOpen) panel.classList.remove('open');
    panel.style.transition = prevTrans; void panel.offsetWidth;
    imgTarget.style.opacity = '0';
    const ease = 'cubic-bezier(.5,.05,.2,1)';
    const f = document.createElement('div');
    f.style.cssText = `position:fixed;z-index:${Z};overflow:hidden;pointer-events:none;background:#fff url(${url}) center/cover no-repeat;
      left:${start.x}px;top:${start.y}px;width:${start.w}px;height:${start.h}px;border-radius:14px;
      box-shadow:0 24px 70px rgba(0,0,0,.4);
      transition:left .6s ${ease},top .6s ${ease},width .6s ${ease},height .6s ${ease},border-radius .6s ease,opacity .35s ease .45s;`;
    shadow.appendChild(f);
    requestAnimationFrame(() => requestAnimationFrame(() => {
      f.style.left = tr.left + 'px'; f.style.top = tr.top + 'px';
      f.style.width = tr.width + 'px'; f.style.height = tr.height + 'px';
      f.style.borderRadius = '8px'; f.style.opacity = '0';
    }));
    let ended = false;
    const finish = () => { if (ended) return; ended = true; f.remove(); imgTarget.style.opacity = ''; };
    f.addEventListener('transitionend', e => { if (e.propertyName === 'width') finish(); });
    setTimeout(finish, 780);   // 兜底：极小选区可能 width 不变不触发 transitionend
  }

  /* ---------- 面板停靠位置 ---------- */
  let dock = 'right';
  function applyDock() {
    panel.classList.remove('dock-right', 'dock-left', 'dock-top', 'dock-bottom');
    panel.classList.add('dock-' + (dock || 'right'));
  }

  /* ---------- 右键拖拽直接框选截图（面板打开时） ---------- */
  let rightSel = false, lastRightDragEnd = 0;
  function beginRightSelect(e0) {
    const ov = document.createElement('div');
    ov.className = 'ov'; ov.style.background = 'transparent';
    ov.innerHTML = `<div class="band"><span class="sz"></span></div>`;
    shadow.appendChild(ov);
    const band = ov.querySelector('.band'), sz = ov.querySelector('.sz');
    const s = { x0: e0.clientX, y0: e0.clientY, x1: e0.clientX, y1: e0.clientY, x2: e0.clientX, y2: e0.clientY };
    rightSel = true; let shown = false;
    const move = ev => {
      const x1 = Math.min(s.x0, ev.clientX), y1 = Math.min(s.y0, ev.clientY);
      const x2 = Math.max(s.x0, ev.clientX), y2 = Math.max(s.y0, ev.clientY);
      Object.assign(s, { x1, y1, x2, y2 });
      if (!shown && (x2 - x1 > 4 || y2 - y1 > 4)) { band.style.display = 'block'; shown = true; }
      if (shown) {
        band.style.left = x1 + 'px'; band.style.top = y1 + 'px';
        band.style.width = (x2 - x1) + 'px'; band.style.height = (y2 - y1) + 'px';
        sz.textContent = `${Math.round(x2 - x1)} × ${Math.round(y2 - y1)}`;
      }
    };
    const up = () => {
      cleanup();
      const rect = { x1: s.x1, y1: s.y1, x2: s.x2, y2: s.y2 };
      if (rect.x2 - rect.x1 >= 8 && rect.y2 - rect.y1 >= 8) { lastRightDragEnd = Date.now(); capture(rect); }
      rightSel = false;
    };
    const esc = ev => { if (ev.key === 'Escape') { cleanup(); rightSel = false; } };
    const cleanup = () => { ov.remove(); window.removeEventListener('mousemove', move); window.removeEventListener('mouseup', up); window.removeEventListener('keydown', esc, true); };
    window.addEventListener('mousemove', move);
    window.addEventListener('mouseup', up);
    window.addEventListener('keydown', esc, true);
  }
  function onDocRightDown(e) {
    if (!open || e.button !== 2) return;
    if (host.contains(e.target)) return;
    e.preventDefault();
    beginRightSelect(e);
  }
  function onDocContext(e) {
    if (rightSel || Date.now() - lastRightDragEnd < 350) e.preventDefault();
  }

  /* ---------- 框选 ---------- */
  function startSelect(done) {
    const ov = document.createElement('div');
    ov.className = 'ov';
    ov.innerHTML = `<div class="band"><span class="sz"></span></div><div class="hint">${ic('edit', 14)} 拖拽框选要截取的区域 ｜ Esc 取消</div>`;
    shadow.appendChild(ov);
    const band = ov.querySelector('.band'), sz = ov.querySelector('.sz');
    let s = null;

    const down = e => {
      if (e.button !== 0) return;
      s = { x0: e.clientX, y0: e.clientY };
      band.style.display = 'block';
      move(e); e.preventDefault();
    };
    const move = e => {
      if (!s) return;
      const x1 = Math.min(s.x0, e.clientX), y1 = Math.min(s.y0, e.clientY);
      const x2 = Math.max(s.x0, e.clientX), y2 = Math.max(s.y0, e.clientY);
      Object.assign(s, { x1, y1, x2, y2 });
      band.style.left = x1 + 'px'; band.style.top = y1 + 'px';
      band.style.width = (x2 - x1) + 'px'; band.style.height = (y2 - y1) + 'px';
      sz.textContent = `${Math.round(x2 - x1)} × ${Math.round(y2 - y1)}`;
    };
    const up = () => {
      cleanup();
      if (s && s.x2 - s.x1 >= 8 && s.y2 - s.y1 >= 8) done(s);
      else setOpen(true);
    };
    const esc = e => { if (e.key === 'Escape') { cleanup(); setOpen(true); } };
    const cleanup = () => {
      ov.remove();
      window.removeEventListener('mousemove', move);
      window.removeEventListener('mouseup', up);
      window.removeEventListener('keydown', esc, true);
    };
    ov.addEventListener('mousedown', down);
    window.addEventListener('mousemove', move);
    window.addEventListener('mouseup', up);
    window.addEventListener('keydown', esc, true);
  }

  /* ---------- 动图录制：屏幕共享镜像 + Canvas 取帧，控制 UI 不写入 GIF ---------- */
  function getGifMaxSide() {
    const n = Number(gifSession && gifSession.maxSide);
    return [1920, 1280, 960].includes(n) ? n : 0;
  }

  async function startGifCapture(mode) {
    if (gifSession) { toast('已有动图录制任务，请先结束当前任务'); return; }
    if (!navigator.mediaDevices || !navigator.mediaDevices.getDisplayMedia) {
      toast('当前页面不支持屏幕共享，无法录制动图', 4000); return;
    }
    const session = {
      mode, stream: null, ov: null, maxSide: 0, region: null, output: null,
      encoder: null, frames: 0, timer: null, countTimer: null, retryTimer: null,
      cleanups: [], saving: false, closed: false
    };
    gifSession = session;
    setOpen(false);
    let stream;
    try {
      stream = await navigator.mediaDevices.getDisplayMedia({ video: { frameRate: { ideal: 30 } }, audio: false });
    } catch (e) {
      if (gifSession === session) gifSession = null;
      setOpen(true);
      if (e.name !== 'NotAllowedError') toast('无法开始录制动图：' + (e.message || e), 4500);
      return;
    }
    if (gifSession !== session || session.closed) { stream.getTracks().forEach(t => t.stop()); return; }
    session.stream = stream;
    const settings = await loadSettings();
    session.maxSide = settings.gifMaxSide;
    if (session.closed || !stream.active) {
      stream.getTracks().forEach(t => t.stop());
      if (gifSession === session) gifSession = null;
      setOpen(true); return;
    }

    const ov = document.createElement('div');
    ov.className = 'gif-ov';
    const fullFrame = mode === 'full';
    ov.innerHTML = `<div class="gif-stage"><video autoplay muted playsinline></video>
      <div class="gif-mirror"><i class="gif-live"></i>实时镜像 · 控制条不会写入 GIF</div>
      <div class="gif-sel"><span class="gif-size"></span></div></div>
      <div class="gif-tip"><strong>${fullFrame ? '全屏录制' : '区域录制'}</strong><span>${fullFrame ? '3 秒倒计时后自动录制整个共享画面' : '在镜像中拖拽框选录制区域'} · Esc 取消</span></div>
      <div class="gif-bar"><span class="gif-status"></span></div>`;
    shadow.appendChild(ov);
    session.ov = ov;
    const stage = ov.querySelector('.gif-stage'), video = ov.querySelector('video');
    const sel = ov.querySelector('.gif-sel'), size = ov.querySelector('.gif-size');
    const tip = ov.querySelector('.gif-tip'), bar = ov.querySelector('.gif-bar');
    video.srcObject = stream;
    video.play().catch(() => {});

    const listen = (target, type, fn, options) => {
      target.addEventListener(type, fn, options);
      session.cleanups.push(() => target.removeEventListener(type, fn, options));
    };
    const layout = () => {
      const vw = video.videoWidth || window.innerWidth;
      const vh = video.videoHeight || window.innerHeight;
      const mx = Math.round(window.innerWidth * .06), my = Math.round(window.innerHeight * .09);
      const scale = Math.min(1, (window.innerWidth - mx * 2) / vw, (window.innerHeight - my * 2) / vh);
      const w = Math.round(vw * scale), h = Math.round(vh * scale);
      stage.style.left = (window.innerWidth - w) / 2 + 'px';
      stage.style.top = (window.innerHeight - h) / 2 + 'px';
      stage.style.width = w + 'px'; stage.style.height = h + 'px';
    };
    layout();
    listen(video, 'loadedmetadata', layout);
    listen(window, 'resize', layout);

    const outputSize = region => {
      const maxSide = getGifMaxSide();
      const scale = maxSide > 0 ? Math.min(1, maxSide / Math.max(region.w, region.h)) : 1;
      return { w: Math.max(2, Math.round(region.w * scale)), h: Math.max(2, Math.round(region.h * scale)) };
    };
    const sizeText = region => {
      const out = outputSize(region);
      const original = `${region.w}×${region.h}`;
      return out.w === region.w && out.h === region.h ? original + ' px' : `${original} → ${out.w}×${out.h} px`;
    };
    const addButton = (label, kind, handler) => {
      const b = document.createElement('button');
      b.className = 'gif-rec-btn ' + kind; b.textContent = label; b.onclick = handler;
      bar.appendChild(b); return b;
    };
    const setStatus = text => {
      let status = bar.querySelector('.gif-status');
      if (!status) { status = document.createElement('span'); status.className = 'gif-status'; bar.prepend(status); }
      status.textContent = text; status.title = text;
    };
    const clearTimers = () => {
      if (session.timer) { clearInterval(session.timer); session.timer = null; }
      if (session.countTimer) { clearInterval(session.countTimer); session.countTimer = null; }
      if (session.retryTimer) { clearTimeout(session.retryTimer); session.retryTimer = null; }
    };
    function cleanup() {
      if (session.closed) return;
      session.closed = true;
      clearTimers();
      session.cleanups.splice(0).forEach(fn => { try { fn(); } catch (e) {} });
      if (session.stream) session.stream.getTracks().forEach(t => t.stop());
      video.pause(); video.srcObject = null;
      ov.remove();
      if (gifSession === session) gifSession = null;
    }
    function finish(save) {
      if (session.closed || session.saving) return;
      if (save && session.encoder) {
        const enc = session.encoder, out = session.output;
        clearTimers();
        if (session.frames < 2) {
          toast('录制时间太短，未生成动图'); cleanup(); setOpen(true); return;
        }
        session.saving = true;
        bar.style.display = 'flex'; tip.style.display = 'none'; sel.style.display = 'none';
        bar.textContent = ''; setStatus('正在生成 GIF…');
        setTimeout(() => {
          if (session.closed) return;
          let item = null;
          try { item = addHistory(enc.finish(), 'gif', out.w, out.h); }
          catch (e) { toast('生成 GIF 失败：' + (e.message || e), 4500); }
          cleanup(); setOpen(true);
          if (item) toast(`${ic('film', 14)} 动图已存入历史 · ${out.w}×${out.h} px · ${fmtSize(item.size)}`);
        }, 30);
        return;
      }
      if (save && !session.encoder) toast('屏幕共享已结束');
      cleanup(); setOpen(true);
    }
    function startRecording(region) {
      if (session.closed || session.saving || session.encoder || session.timer) return;
      const out = outputSize(region), canvas = document.createElement('canvas');
      canvas.width = out.w; canvas.height = out.h;
      const ctx = canvas.getContext('2d', { willReadFrequently: true });
      const enc = new GifEncoder(out.w, out.h);
      session.region = region; session.output = out; session.encoder = enc; session.frames = 0;
      tip.style.display = 'none'; bar.style.display = 'flex'; bar.textContent = '';
      addButton('停止并保存', 'save', () => finish(true));
      addButton('放弃', '', () => finish(false));
      const started = Date.now(), interval = 1000 / GIF_FPS;
      session.timer = setInterval(() => {
        try {
          if (video.readyState >= 2) {
            ctx.drawImage(video, region.x, region.y, region.w, region.h, 0, 0, out.w, out.h);
            enc.addFrame(ctx.getImageData(0, 0, out.w, out.h).data, interval);
            session.frames++;
          }
        } catch (e) {
          toast('录制取帧失败：' + (e.message || e), 4500); cleanup(); setOpen(true); return;
        }
        const seconds = (Date.now() - started) / 1000;
        const bytes = enc.chunks.reduce((n, chunk) => n + chunk.length, 0);
        setStatus(`● ${seconds.toFixed(1)}s · ${session.frames} 帧 · ${out.w}×${out.h} px · ${fmtSize(bytes)}`);
        if (Date.now() - started >= GIF_MAX_MS) finish(true);
      }, interval);
    }
    function showControls(region, autoStart) {
      session.region = region;
      tip.style.display = 'none'; bar.style.display = 'flex'; bar.textContent = '';
      setStatus(`${fullFrame ? '全屏' : '选区'} · ${sizeText(region)}`);
      if (!autoStart) addButton('开始录制', 'rec', () => startRecording(region));
      addButton('取消', '', () => finish(false));
      if (!autoStart) return;

      const countdown = document.createElement('div');
      countdown.className = 'gif-count';
      countdown.innerHTML = '<strong>3</strong><span>即将开始全屏录制 · Esc 可取消</span>';
      ov.appendChild(countdown);
      session.cleanups.push(() => countdown.remove());
      const digit = countdown.querySelector('strong');
      let remaining = 3;
      const clearCountdown = () => {
        if (session.countTimer) { clearInterval(session.countTimer); session.countTimer = null; }
        countdown.remove();
      };
      setStatus(`准备录制 · 3 秒 · ${sizeText(region)}`);
      session.countTimer = setInterval(() => {
        if (session.closed || !session.stream) { clearCountdown(); return; }
        remaining--;
        if (remaining > 0) {
          digit.textContent = remaining;
          digit.style.animation = 'none'; void digit.offsetWidth; digit.style.animation = '';
          setStatus(`准备录制 · ${remaining} 秒 · ${sizeText(region)}`);
        } else {
          clearCountdown(); startRecording(region);
        }
      }, 1000);
    }

    if (fullFrame) {
      const goFull = () => {
        if (session.closed || session.region) return;
        if (!video.videoWidth || !video.videoHeight) { session.retryTimer = setTimeout(goFull, 80); return; }
        session.retryTimer = null;
        showControls({ x: 0, y: 0, w: video.videoWidth, h: video.videoHeight }, true);
      };
      goFull();
    } else {
      let drag = null;
      const clamp = (v, a, b) => Math.min(Math.max(v, a), b);
      const updateSelection = () => {
        const rect = stage.getBoundingClientRect();
        const x1 = clamp(Math.min(drag.x0, drag.x1), rect.left, rect.right);
        const y1 = clamp(Math.min(drag.y0, drag.y1), rect.top, rect.bottom);
        const x2 = clamp(Math.max(drag.x0, drag.x1), rect.left, rect.right);
        const y2 = clamp(Math.max(drag.y0, drag.y1), rect.top, rect.bottom);
        sel.style.left = x1 - rect.left + 'px'; sel.style.top = y1 - rect.top + 'px';
        sel.style.width = x2 - x1 + 'px'; sel.style.height = y2 - y1 + 'px';
        size.style.top = y1 - rect.top < 34 ? 'calc(100% + 8px)' : '-29px';
        const scale = (video.videoWidth || rect.width) / Math.max(1, rect.width);
        const region = {
          x: Math.round((x1 - rect.left) * scale), y: Math.round((y1 - rect.top) * scale),
          w: Math.round((x2 - x1) * scale), h: Math.round((y2 - y1) * scale)
        };
        size.textContent = sizeText(region);
        return region;
      };
      listen(ov, 'mousedown', e => {
        if (session.region || e.button !== 0 || e.target.closest('.gif-bar,.gif-tip')) return;
        drag = { x0: e.clientX, y0: e.clientY, x1: e.clientX, y1: e.clientY };
        sel.style.display = 'block'; updateSelection(); e.preventDefault();
      });
      listen(window, 'mousemove', e => {
        if (drag) { drag.x1 = e.clientX; drag.y1 = e.clientY; updateSelection(); }
      });
      listen(window, 'mouseup', e => {
        if (!drag || session.closed) return;
        drag.x1 = e.clientX; drag.y1 = e.clientY;
        const region = updateSelection(); drag = null;
        if (region.w < 8 || region.h < 8) { sel.style.display = 'none'; return; }
        showControls(region, false);
      });
    }

    listen(window, 'keydown', e => {
      if (e.key === 'Escape') { e.preventDefault(); finish(false); }
    }, true);
    const shareEnded = () => finish(true);
    const track = stream.getVideoTracks()[0];
    if (track) listen(track, 'ended', shareEnded);
    listen(stream, 'inactive', shareEnded);
  }

  /* ---------- 渐变衬底合成 ---------- */
  const mkCanvas = (w, h) => { const c = document.createElement('canvas'); c.width = w; c.height = h; return c; };
  function roundRectPath(ctx, x, y, w, h, r) {
    if (r <= 0) { ctx.rect(x, y, w, h); return; }
    ctx.moveTo(x + r, y);
    ctx.arcTo(x + w, y, x + w, y + h, r);
    ctx.arcTo(x + w, y + h, x, y + h, r);
    ctx.arcTo(x, y + h, x, y, r);
    ctx.arcTo(x, y, x + w, y, r);
    ctx.closePath();
  }
  const hslToHex = (h, s, l) => {
    s /= 100; l /= 100;
    const k = n => (n + h / 30) % 12;
    const a = s * Math.min(l, 1 - l);
    const f = n => { const c = l - a * Math.max(-1, Math.min(k(n) - 3, Math.min(9 - k(n), 1))); return Math.round(255 * c).toString(16).padStart(2, '0'); };
    return '#' + f(0) + f(8) + f(4);
  };
  const hexRgb = hex => {
    let h = hex.replace('#', '');
    if (h.length === 3) h = h.split('').map(c => c + c).join('');
    const n = parseInt(h, 16);
    return [(n >> 16) & 255, (n >> 8) & 255, n & 255];
  };
  // 在画布上绘制一个 mesh 渐变：先铺 base 底色，再将各高饱和色团径向柔和叠加
  function paintMesh(ctx, w, h, m) {
    ctx.fillStyle = m.base; ctx.fillRect(0, 0, w, h);
    const R = Math.max(w, h);
    for (const blob of m.b) {
      const [c, bx, by, br] = blob;
      const cx = bx * w, cy = by * h, rad = R * (br || .7);
      const [r, g, b] = hexRgb(c);
      const grd = ctx.createRadialGradient(cx, cy, 0, cx, cy, rad);
      grd.addColorStop(0, `rgba(${r},${g},${b},.95)`);
      grd.addColorStop(.55, `rgba(${r},${g},${b},.42)`);
      grd.addColorStop(1, `rgba(${r},${g},${b},0)`);
      ctx.fillStyle = grd; ctx.fillRect(0, 0, w, h);
    }
  }
  // 随机生成一张撞色 mesh：暗底为主 + 3~4 个高饱和色团随机位置
  function randMesh() {
    const dark = Math.random() < .78;
    const base = hslToHex(Math.floor(Math.random() * 360), dark ? 30 : 35, dark ? 8 + Math.random() * 6 : 88 - Math.random() * 4);
    const n = 3 + Math.floor(Math.random() * 2);
    const b = [];
    for (let i = 0; i < n; i++) {
      const col = hslToHex(Math.floor(Math.random() * 360), 70 + Math.random() * 25, dark ? 52 + Math.random() * 12 : 66 + Math.random() * 10);
      b.push([col, Math.random(), Math.random(), .60 + Math.random() * .22]);
    }
    return { n: '随机', base, b };
  }
  function clampPad(value) {
    const n = Number(value);
    return Number.isFinite(n) ? Math.max(0, Math.min(500, Math.round(n))) : 0;
  }
  function getPadding(shot, s) {
    const auto = Math.round(Math.max(20, Math.min(shot.width, shot.height) * 0.06));
    if (!s.padding || typeof s.padding !== 'object') return { top: auto, right: auto, bottom: auto, left: auto };
    return {
      top: s.padding.top == null ? auto : clampPad(s.padding.top),
      right: s.padding.right == null ? auto : clampPad(s.padding.right),
      bottom: s.padding.bottom == null ? auto : clampPad(s.padding.bottom),
      left: s.padding.left == null ? auto : clampPad(s.padding.left)
    };
  }
  function compose(shot, set) {
    const pads = getPadding(shot, set);
    const pad = (pads.top + pads.right + pads.bottom + pads.left) / 4;
    const out = mkCanvas(shot.width + pads.left + pads.right, shot.height + pads.top + pads.bottom);
    const ctx = out.getContext('2d');
    // 先把整张画布裁成圆角，圆角以外保持透明 → 导出图本身就是圆角卡片
    const outerR = set.radius === 'square' ? 0 : Math.round(Math.min(out.width, out.height) * 0.035);
    ctx.save();
    if (outerR > 0) { ctx.beginPath(); roundRectPath(ctx, 0, 0, out.width, out.height, outerR); ctx.clip(); }
    const m = set.bgMode === 'random' ? randMesh() : MESH[set.bgIndex % MESH.length];
    paintMesh(ctx, out.width, out.height, m);
    const r = set.radius === 'square' ? 0 : Math.round(Math.min(shot.width, shot.height) * 0.04);
    if (set.border === 'shadow') { ctx.shadowColor = 'rgba(70,45,20,.28)'; ctx.shadowBlur = pad * 0.6; ctx.shadowOffsetY = pad * 0.15; }
    ctx.beginPath(); roundRectPath(ctx, pads.left, pads.top, shot.width, shot.height, r); ctx.save(); ctx.clip();
    ctx.drawImage(shot, pads.left, pads.top);
    ctx.restore();
    if (set.border === 'line') {
      ctx.beginPath(); roundRectPath(ctx, pads.left, pads.top, shot.width, shot.height, r);
      ctx.lineWidth = Math.max(2, Math.round(pad * 0.1)); ctx.strokeStyle = 'rgba(255,255,255,.92)'; ctx.stroke();
    }
    ctx.restore();
    return out;
  }
  const loadSettings = () => new Promise(res => {
    try {
      chrome.storage.local.get(['scSettings'], r => res(Object.assign({}, DEFAULTS, (r && r.scSettings) || {})));
    } catch (e) { res(Object.assign({}, DEFAULTS)); }
  });

  /* ---------- 截取（先隐藏自身 UI，避免入画） ---------- */
  const sleep = ms => new Promise(r => setTimeout(r, ms));

  async function capture(selectRect) {
    setOpen(false);
    await sleep(160);  // 等面板滑出动画结束
    let resp;
    try {
      resp = await chrome.runtime.sendMessage({ msg: 'sc-capture' });
    } catch (e) {
      toast('❌ 截图失败：' + e.message, 4000); setOpen(true); return;
    }
    if (!resp || !resp.ok) { toast('❌ 截图失败：' + (resp && resp.err || '未知错误'), 4000); setOpen(true); return; }
    try {
      const img = await new Promise((res, rej) => {
        const im = new Image(); im.onload = () => res(im); im.onerror = rej; im.src = resp.dataUrl;
      });
      // 截图为设备像素，按宽比例换算（自动兼容 DPI / 缩放）
      const k = img.width / Math.max(1, window.innerWidth);
      const shot = mkCanvas(img.width, img.height);
      if (selectRect) {
        shot.width = Math.round((selectRect.x2 - selectRect.x1) * k);
        shot.height = Math.round((selectRect.y2 - selectRect.y1) * k);
        shot.getContext('2d').drawImage(img,
          Math.round(selectRect.x1 * k), Math.round(selectRect.y1 * k), shot.width, shot.height,
          0, 0, shot.width, shot.height);
      } else {
        shot.getContext('2d').drawImage(img, 0, 0);
      }
      const set = await loadSettings();
      if (set.dock && set.dock !== dock) { dock = set.dock; applyDock(); }
      const out = compose(shot, set);
      const blob = await new Promise(res => out.toBlob(res, 'image/png'));
      const item = addHistory(blob, 'png', out.width, out.height);
      const url = item.url;
      setOpen(true);
      const vw = window.innerWidth, vh = window.innerHeight;
      const s0 = selectRect
        ? { x: selectRect.x1, y: selectRect.y1, w: selectRect.x2 - selectRect.x1, h: selectRect.y2 - selectRect.y1 }
        : (() => { const w = Math.min(vw * 0.4, 480), h = w * 0.62; return { x: (vw - w) / 2, y: (vh - h) / 2, w, h }; })();
      flyToHistory(s0, url);
      toast(`${ic('picture', 14)} 已存入历史`);
    } catch (e) {
      toast('❌ 处理失败：' + e.message, 4000);
    }
    setOpen(true);
  }

  panel.querySelector('.cap-region').onclick = () => {
    setOpen(false);
    setTimeout(() => startSelect(r => capture(r)), 200);
  };
  panel.querySelector('.cap-full').onclick = () => capture(null);
  const gifWrap = panel.querySelector('.gif-wrap');
  const gifOpen = panel.querySelector('.gif-open');
  const gifMenu = panel.querySelector('.gif-menu');
  const closeGifMenu = () => { gifMenu.classList.remove('open'); gifOpen.classList.remove('active'); };
  gifOpen.onclick = e => {
    e.stopPropagation();
    const show = !gifMenu.classList.contains('open');
    gifMenu.classList.toggle('open', show); gifOpen.classList.toggle('active', show);
  };
  gifMenu.querySelectorAll('button[data-mode]').forEach(button => {
    button.onclick = e => { e.stopPropagation(); closeGifMenu(); startGifCapture(button.dataset.mode); };
  });
  document.addEventListener('click', e => { if (!e.composedPath().includes(gifWrap)) closeGifMenu(); });

  /* ---------- 对外接口 ---------- */
  window.__scCapExt = { toggle };
  chrome.runtime.onMessage.addListener(req => {
    if (req && req.msg === 'sc-toggle') toggle();
  });

  /* ---------- 启动时读取停靠位置 + 监听设置变更实时切换 ---------- */
  try {
    chrome.storage.onChanged.addListener((ch, area) => {
      if (area === 'local' && ch.scSettings) {
        const d = (ch.scSettings.newValue || {}).dock;
        if (d && d !== dock) { dock = d; applyDock(); }
      }
    });
  } catch (e) {}
  loadSettings().then(s => { dock = s.dock || 'right'; applyDock(); });

  /* ---------- 右键拖拽框选：面板打开时在页面按住右键拖拽即可直接截图 ---------- */
  document.addEventListener('mousedown', onDocRightDown, true);
  document.addEventListener('contextmenu', onDocContext, true);
})();
