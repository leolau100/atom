/* 截图助手 · 设置页脚本（MV3 扩展页禁止内联脚本，必须独立文件） */
'use strict';

/* 网格渐变（mesh / 极光），与 content.js 保持一致 */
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
let set = Object.assign({}, DEFAULTS);

const hexRgb = hex => {
  let h = hex.replace('#', '');
  if (h.length === 3) h = h.split('').map(c => c + c).join('');
  const n = parseInt(h, 16);
  return [(n >> 16) & 255, (n >> 8) & 255, n & 255];
};
const hslToHex = (h, s, l) => {
  s /= 100; l /= 100;
  const k = n => (n + h / 30) % 12;
  const a = s * Math.min(l, 1 - l);
  const f = n => { const c = l - a * Math.max(-1, Math.min(k(n) - 3, Math.min(9 - k(n), 1))); return Math.round(255 * c).toString(16).padStart(2, '0'); };
  return '#' + f(0) + f(8) + f(4);
};
// canvas 上绘制 mesh（与 content.js 一致）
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
// 用 CSS 多 radial-gradient 近似预览色板
const meshCss = m => m.b.map(([c, x, y]) => `radial-gradient(circle at ${(x * 100).toFixed(0)}% ${(y * 100).toFixed(0)}%, ${c} 0%, transparent 58%)`).join(', ') + `, ${m.base}`;
// 随机生成一张撞色 mesh（与 content.js 一致）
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

const $ = s => document.querySelector(s);
const swWrap = $('#swatches');

// 生成 mesh 色板
MESH.forEach((g, i) => {
  const d = document.createElement('div');
  d.className = 'sw';
  d.style.background = meshCss(g);
  d.innerHTML = `<span class="nm">${g.n}</span>`;
  d.onclick = () => { set.bgMode = 'fixed'; set.bgIndex = i; $('#random').checked = false; sync(); save(); };
  swWrap.appendChild(d);
});

function sync() {
  [...swWrap.children].forEach((el, i) => el.classList.toggle('sel', set.bgMode === 'fixed' && set.bgIndex === i));
  $('#random').checked = set.bgMode === 'random';
  [...$('#borderSeg').children].forEach(b => b.classList.toggle('on', b.dataset.v === set.border));
  [...$('#radiusSeg').children].forEach(b => b.classList.toggle('on', b.dataset.v === set.radius));
  [...$('#dockSeg').children].forEach(b => b.classList.toggle('on', b.dataset.v === set.dock));
  const quality = [1920, 1280, 960].includes(Number(set.gifMaxSide)) ? Number(set.gifMaxSide) : 0;
  [...$('#gifQualitySeg').children].forEach(b => b.classList.toggle('on', Number(b.dataset.v) === quality));
  const pads = getPadding({ width: 440, height: 280 }, set);
  document.querySelectorAll('#paddingGrid input').forEach(input => { input.value = pads[input.dataset.side]; });
  $('#padAuto').disabled = !set.padding;
  $('#padAuto').textContent = set.padding ? '恢复自动边距' : '当前为自动边距';
  renderPreview();
}

$('#random').onchange = e => { set.bgMode = e.target.checked ? 'random' : 'fixed'; sync(); save(); };
$('#borderSeg').onclick = e => { const b = e.target.closest('button'); if (b) { set.border = b.dataset.v; sync(); save(); } };
$('#radiusSeg').onclick = e => { const b = e.target.closest('button'); if (b) { set.radius = b.dataset.v; sync(); save(); } };
$('#dockSeg').onclick = e => { const b = e.target.closest('button'); if (b) { set.dock = b.dataset.v; sync(); save(); } };
$('#gifQualitySeg').onclick = e => { const b = e.target.closest('button'); if (b) { set.gifMaxSide = Number(b.dataset.v); sync(); save(); } };
$('#paddingGrid').onchange = e => {
  const input = e.target.closest('input[data-side]'); if (!input) return;
  const pads = getPadding({ width: 440, height: 280 }, set);
  set.padding = { top: pads.top, right: pads.right, bottom: pads.bottom, left: pads.left };
  set.padding[input.dataset.side] = clampPad(input.value);
  sync(); save();
};
$('#padAuto').onclick = () => { set.padding = null; sync(); save(); };

/* ---------- 合成逻辑（与 content.js 保持一致） ---------- */
function roundRectPath(ctx, x, y, w, h, r) {
  if (r <= 0) { ctx.rect(x, y, w, h); return; }
  ctx.moveTo(x + r, y);
  ctx.arcTo(x + w, y, x + w, y + h, r);
  ctx.arcTo(x + w, y + h, x, y + h, r);
  ctx.arcTo(x, y + h, x, y, r);
  ctx.arcTo(x, y, x + w, y, r);
  ctx.closePath();
}
function makeShot() {
  const w = 440, h = 280, c = document.createElement('canvas');
  c.width = w; c.height = h;
  const x = c.getContext('2d');
  x.fillStyle = '#ffffff'; x.fillRect(0, 0, w, h);
  x.fillStyle = '#f4ede7'; x.fillRect(0, 0, w, 44);
  x.fillStyle = '#ff7e5f'; x.beginPath(); x.arc(24, 22, 7, 0, 7); x.fill();
  x.fillStyle = '#ffd166'; x.beginPath(); x.arc(46, 22, 7, 0, 7); x.fill();
  x.fillStyle = '#7fdcc0'; x.beginPath(); x.arc(68, 22, 7, 0, 7); x.fill();
  x.fillStyle = '#e6dccf'; x.fillRect(110, 15, 200, 14);
  x.fillStyle = '#faf5f0'; x.fillRect(0, 44, 96, h - 44);
  for (let i = 0; i < 5; i++) { x.fillStyle = '#ece2d6'; x.fillRect(14, 66 + i * 34, 68, 12); }
  x.fillStyle = '#ffe8d6'; roundRectPath(x, 116, 64, 140, 84, 10); x.fill();
  x.fillStyle = '#d8ecff'; roundRectPath(x, 268, 64, 140, 84, 10); x.fill();
  x.fillStyle = '#e6dccf'; x.fillRect(116, 168, 292, 14);
  x.fillStyle = '#ece2d6'; x.fillRect(116, 194, 240, 12);
  x.fillRect(116, 216, 200, 12);
  x.fillStyle = '#ff7e5f'; roundRectPath(x, 116, 240, 90, 24, 12); x.fill();
  return c;
}
let randMeshObj = randMesh();
function renderPreview() {
  const shot = makeShot();
  const pads = getPadding(shot, set);
  const pad = (pads.top + pads.right + pads.bottom + pads.left) / 4;
  const pv = $('#pv'), ctx = pv.getContext('2d');
  pv.width = shot.width + pads.left + pads.right; pv.height = shot.height + pads.top + pads.bottom;
  const outerR = set.radius === 'square' ? 0 : Math.round(Math.min(pv.width, pv.height) * 0.035);
  ctx.clearRect(0, 0, pv.width, pv.height);
  ctx.save();
  if (outerR > 0) { ctx.beginPath(); roundRectPath(ctx, 0, 0, pv.width, pv.height, outerR); ctx.clip(); }
  const m = set.bgMode === 'random' ? randMeshObj : MESH[set.bgIndex % MESH.length];
  paintMesh(ctx, pv.width, pv.height, m);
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
  $('#pvTip').textContent = set.bgMode === 'random'
    ? '随机模式（每次从四角高饱和色团中生成撞色网格）'
    : `默认背景：${MESH[set.bgIndex % MESH.length].n}`;
}
setInterval(() => { if (set.bgMode === 'random') { randMeshObj = randMesh(); renderPreview(); } }, 1600);

/* ---------- 存取 ---------- */
function save() {
  try { chrome.storage.local.set({ scSettings: set }, () => flash('✅ 已保存，下次截图或录制生效')); }
  catch (e) { localStorage.setItem('scSettings', JSON.stringify(set)); flash('✅ 已保存（本地）'); }
}
function load() {
  return new Promise(res => {
    try {
      chrome.storage.local.get(['scSettings'], r => res(Object.assign({}, DEFAULTS, (r && r.scSettings) || {})));
    } catch (e) {
      try { res(Object.assign({}, DEFAULTS, JSON.parse(localStorage.getItem('scSettings') || '{}'))); }
      catch (_) { res(Object.assign({}, DEFAULTS)); }
    }
  });
}
let tmr;
function flash(msg) {
  const t = $('#toast'); t.textContent = msg; t.classList.add('show');
  clearTimeout(tmr); tmr = setTimeout(() => t.classList.remove('show'), 1800);
}

load().then(s => { set = s; sync(); });
