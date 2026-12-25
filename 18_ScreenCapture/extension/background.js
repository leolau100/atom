/* 区域截图助手 - 后台服务（MV3 Service Worker）
 * 职责：1) 工具栏图标点击 → 通知当前标签页切换面板
 *       2) 代理 captureVisibleTab（该 API 只能在扩展上下文调用，content script 无权限）
 */

// 点击工具栏图标
chrome.action.onClicked.addListener(tab => {
  if (tab == null || tab.id == null) return;
  chrome.tabs.sendMessage(tab.id, { msg: 'sc-toggle' }).catch(() => {
    // chrome:// 等受限页面注入不了 content script，静默忽略
  });
});

// 处理 content script 的截图请求
chrome.runtime.onMessage.addListener((req, sender, sendResponse) => {
  if (req && req.msg === 'sc-capture') {
    const winId = sender.tab ? sender.tab.windowId : undefined;
    chrome.tabs.captureVisibleTab(winId, { format: 'png' })
      .then(dataUrl => sendResponse({ ok: true, dataUrl }))
      .catch(e => sendResponse({ ok: false, err: String(e && e.message || e) }));
    return true; // 异步响应
  }
  if (req && req.msg === 'sc-open-settings') {
    chrome.tabs.create({ url: chrome.runtime.getURL('settings.html') });
  }
});
