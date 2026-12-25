# -*- coding: utf-8 -*-
"""
原生屏幕区域截图 / GIF 动图录制小工具（无浏览器、无顶部共享横幅、无需切页面）

使用方式：
  双击运行（或 pythonw screen-capture-native.pyw），屏幕右侧出现悬浮小面板：
    📷  截图     —— 拖拽框选任意区域，松开即保存 PNG 到「下载」目录
    🎞  动图     —— 拖拽框选区域后开始录制，点「停止并保存」得到 GIF
    ✕  退出
  面板可按住空白处拖动；录制中按 Esc 也可紧急停止并保存。

依赖：Python 3.8+，Pillow（pip install pillow）。仅支持 Windows。
"""
import os
import sys
import time
import ctypes
from datetime import datetime
from pathlib import Path

# ---------- DPI：保证框选坐标与真实像素 1:1 ----------
try:
    ctypes.windll.shcore.SetProcessDpiAwareness(2)   # Per-Monitor
except Exception:
    try:
        ctypes.windll.user32.SetProcessDPIAware()
    except Exception:
        pass

try:
    from PIL import Image, ImageGrab
except ImportError:
    ctypes.windll.user32.MessageBoxW(
        0, '缺少 Pillow 库，请先执行：  pip install pillow', '无法启动', 0x10)
    sys.exit(1)

import tkinter as tk

# ---------- 可调参数 ----------
FPS       = 12          # 动图帧率
MAX_SIDE  = 640         # 动图最长边(px)
MAX_SEC   = 60          # 最长录制秒数
TRANS     = '#01fe02'   # 透明魔法色（不会用到的颜色）
INK       = '#eafff9'
BG_DARK   = '#1c2c28'
MINT      = '#35e6bd'

OUT_DIR = Path.home() / 'Downloads'


def now_name(ext):
    return datetime.now().strftime('截图_%Y-%m-%d_%H-%M-%S.' + ext if ext == 'png'
                                   else '动图_%Y-%m-%d_%H-%M-%S.' + ext)


def click_through(win):
    """让窗口点击穿透（录制边框不挡鼠标操作）"""
    u = ctypes.windll.user32
    hwnd = u.GetParent(win.winfo_id()) or win.winfo_id()
    GWL_EXSTYLE, WS_EX_LAYERED, WS_EX_TRANSPARENT = -20, 0x00080000, 0x00000020
    style = u.GetWindowLongW(hwnd, GWL_EXSTYLE)
    u.SetWindowLongW(hwnd, GWL_EXSTYLE, style | WS_EX_LAYERED | WS_EX_TRANSPARENT)


def grab(bbox):
    """兼容旧版 Pillow（无 all_screens 参数）"""
    try:
        return ImageGrab.grab(bbox=bbox, all_screens=True)
    except TypeError:
        return ImageGrab.grab(bbox=bbox)


class CaptureApp:
    def __init__(self):
        self.root = tk.Tk()
        self.root.withdraw()                       # 主根窗口隐藏，只做事件宿主
        self.panel = None
        self.rec = None                            # 录制状态 dict
        self.build_panel()

    # ================= 悬浮面板 =================
    def build_panel(self):
        p = tk.Toplevel(self.root)
        p.overrideredirect(True)
        p.attributes('-topmost', True)
        p.attributes('-transparentcolor', TRANS)
        p.configure(bg=TRANS)

        body = tk.Frame(p, bg=BG_DARK, highlightbackground=MINT, highlightthickness=1)
        body.pack(padx=6, pady=6)

        def btn(text, cmd, fg=INK):
            b = tk.Label(body, text=text, bg='#2c403b', fg=fg, font=('Microsoft YaHei UI', 13),
                         width=3, height=1, cursor='hand2')
            b.pack(pady=4, padx=4)
            b.bind('<Button-1>', lambda e: cmd())
            b.bind('<Enter>', lambda e: b.configure(bg='#3a554d'))
            b.bind('<Leave>', lambda e: b.configure(bg='#2c403b'))
            return b

        btn('📷', self.capture_png)
        btn('🎞', self.capture_gif)
        btn('✕', self.quit, fg='#ff9a8c')

        # 面板可拖动
        drag = {}
        for w in (body, p):
            w.bind('<Button-1>', lambda e: drag.update(x=e.x_root, y=e.y_root, px=p.winfo_x(), py=p.winfo_y()), add='+')
            w.bind('<B1-Motion>', lambda e: p.geometry('+%d+%d' % (drag['px'] + e.x_root - drag['x'],
                                                                   drag['py'] + e.y_root - drag['y'])), add='+')
        self.panel = p
        sw, sh = p.winfo_screenwidth(), p.winfo_screenheight()
        p.geometry('+%d+%d' % (sw - 80, int(sh * 0.35)))

    def toast(self, msg, ms=3200):
        t = tk.Toplevel(self.root)
        t.overrideredirect(True)
        t.attributes('-topmost', True)
        tk.Label(t, text=msg, bg=BG_DARK, fg=INK, font=('Microsoft YaHei UI', 10),
                 padx=18, pady=10, highlightbackground=MINT, highlightthickness=1).pack()
        t.update_idletasks()
        w, h = t.winfo_width(), t.winfo_height()
        t.geometry('+%d+%d' % ((t.winfo_screenwidth() - w) // 2, t.winfo_screenheight() - h - 90))
        t.after(ms, t.destroy)

    # ================= 框选 =================
    def select_region(self, done):
        if self.panel:
            self.panel.withdraw()
        self.root.after(180, lambda: self._select_go(done))   # 等面板真正消失，避免入画

    def _select_go(self, done):
        ov = tk.Toplevel(self.root)
        ov.attributes('-fullscreen', True, '-topmost', True, '-transparentcolor', TRANS)
        ov.configure(bg=TRANS)
        cv = tk.Canvas(ov, bg=TRANS, highlightthickness=0, cursor='crosshair')
        cv.pack(fill='both', expand=True)
        tip = tk.Label(ov, text='拖拽框选区域，松开即完成 ｜ Esc 取消', bg=BG_DARK, fg=INK,
                       font=('Microsoft YaHei UI', 10), padx=14, pady=7)
        tip.place(relx=0.5, y=40, anchor='center')
        state = {}

        def press(e):
            state['x0'], state['y0'] = e.x_root, e.y_root
            state['id'] = cv.create_rectangle(e.x, e.y, e.x, e.y, outline=MINT, width=3)
            state['txt'] = cv.create_text(e.x + 6, e.y + 16, text='', anchor='w',
                                          fill=MINT, font=('Consolas', 11, 'bold'))

        def move(e):
            if 'x0' not in state:
                return
            x1, y1 = min(state['x0'], e.x_root), min(state['y0'], e.y_root)
            x2, y2 = max(state['x0'], e.x_root), max(state['y0'], e.y_root)
            cv.coords(state['id'], x1 - ov.winfo_rootx(), y1 - ov.winfo_rooty(),
                      x2 - ov.winfo_rootx(), y2 - ov.winfo_rooty())
            cv.coords(state['txt'], x1 - ov.winfo_rootx() + 6, y1 - ov.winfo_rooty() + 16)
            cv.itemconfigure(state['txt'], text='%d × %d' % (x2 - x1, y2 - y1))
            state.update(x1=x1, y1=y1, x2=x2, y2=y2)

        def release(e):
            move(e)
            ov.destroy()
            r = state.get('x1'), state.get('y1'), state.get('x2'), state.get('y2')
            if None not in r and r[2] - r[0] >= 8 and r[3] - r[1] >= 8:
                done(*r)
            else:
                self.show_panel()

        def cancel(e):
            ov.destroy()
            self.show_panel()

        cv.bind('<ButtonPress-1>', press)
        cv.bind('<B1-Motion>', move)
        cv.bind('<ButtonRelease-1>', release)
        ov.bind('<Escape>', cancel)

    def show_panel(self):
        if self.panel:
            self.panel.deiconify()

    # ================= PNG 截图 =================
    def capture_png(self):
        self.select_region(self._grab_png)

    def _grab_png(self, x1, y1, x2, y2):
        try:
            img = grab((x1, y1, x2, y2))
            path = OUT_DIR / now_name('png')
            img.save(str(path))
            self.toast('✅ 已保存 %s' % path.name)
        except Exception as e:
            self.toast('❌ 截图失败：%s' % e, 4000)
        self.show_panel()

    # ================= GIF 录制 =================
    def capture_gif(self):
        self.select_region(self._start_rec)

    def _start_rec(self, x1, y1, x2, y2):
        # 选区边框（点击穿透，不挡操作）
        border = tk.Toplevel(self.root)
        border.overrideredirect(True)
        border.attributes('-topmost', True, '-transparentcolor', TRANS)
        border.geometry('%dx%d+%d+%d' % (x2 - x1 + 8, y2 - y1 + 8, x1 - 4, y1 - 4))
        cv = tk.Canvas(border, bg=TRANS, highlightthickness=0)
        cv.pack(fill='both', expand=True)
        cv.create_rectangle(4, 4, x2 - x1 + 3, y2 - y1 + 3, outline=MINT, width=3)
        border.update_idletasks()
        click_through(border)

        # 控制条
        ctl = tk.Toplevel(self.root)
        ctl.overrideredirect(True)
        ctl.attributes('-topmost', True)
        bar = tk.Frame(ctl, bg=BG_DARK, highlightbackground=MINT, highlightthickness=1)
        bar.pack()
        lbl = tk.Label(bar, text='● 0.0s / 0 帧', bg=BG_DARK, fg='#ff9a8c',
                       font=('Microsoft YaHei UI', 10), padx=14, pady=8)
        lbl.pack(side='left')
        tk.Label(bar, text=' 停止并保存 ', bg='#2c403b', fg=INK, cursor='hand2',
                 font=('Microsoft YaHei UI', 10)).pack(side='left', padx=4, pady=4)
        stop_l = bar.winfo_children()[1]
        tk.Label(bar, text=' 放弃 ', bg='#3a3a3a', fg='#cccccc', cursor='hand2',
                 font=('Microsoft YaHei UI', 10)).pack(side='left', padx=(0, 6), pady=4)
        drop_l = bar.winfo_children()[2]
        ctl.update_idletasks()
        cy = y2 + 14
        if cy + 50 > ctl.winfo_screenheight():
            cy = max(0, y1 - 54)
        ctl.geometry('+%d+%d' % (x1, cy))

        ow, oh = self._out_size(x2 - x1, y2 - y1)
        self.rec = dict(bbox=(x1, y1, x2, y2), frames=[], t0=time.time(),
                        border=border, ctl=ctl, lbl=lbl,
                        ow=ow, oh=oh, stop=False, dropped=False)
        stop_l.bind('<Button-1>', lambda e: self.stop_rec(save=True))
        drop_l.bind('<Button-1>', lambda e: self.stop_rec(save=False))
        self.root.bind('<Escape>', lambda e: self.stop_rec(save=True))
        self._tick()

    @staticmethod
    def _out_size(w, h):
        k = min(1.0, MAX_SIDE / max(w, h))
        return max(2, round(w * k)), max(2, round(h * k))

    def _tick(self):
        r = self.rec
        if not r or r['stop']:
            return
        x1, y1, x2, y2 = r['bbox']
        try:
            img = grab((x1, y1, x2, y2))
            if (r['ow'], r['oh']) != img.size:
                img = img.resize((r['ow'], r['oh']))
            r['frames'].append(img.convert('P', palette=Image.ADAPTIVE, colors=256))
        except Exception:
            pass
        el = time.time() - r['t0']
        r['lbl'].configure(text='● %.1fs / %d 帧' % (el, len(r['frames'])))
        if el >= MAX_SEC:
            self.stop_rec(save=True)
            return
        # 按真实帧率排下一次，减少漂移
        delay = max(5, int((r['t0'] + (len(r['frames'])) / FPS - time.time()) * 1000))
        r['after'] = self.root.after(delay, self._tick)

    def stop_rec(self, save=True):
        r = self.rec
        if not r or r['stop']:
            return
        r['stop'] = True
        if r.get('after'):
            self.root.after_cancel(r['after'])
        self.root.unbind('<Escape>')
        try:
            r['border'].destroy()
            r['ctl'].destroy()
        except Exception:
            pass
        frames = r['frames']
        self.rec = None
        if not save:
            self.toast('已放弃录制')
            self.show_panel()
            return
        if len(frames) < 2:
            self.toast('录制太短（至少 1 秒），未保存', 4000)
            self.show_panel()
            return
        try:
            path = OUT_DIR / now_name('gif')
            frames[0].save(str(path), save_all=True, append_images=frames[1:],
                           duration=round(1000 / FPS), loop=0, optimize=False)
            kb = path.stat().st_size / 1024
            self.toast('✅ 已保存 %s（%d 帧，%.0f KB）' % (path.name, len(frames), kb), 4500)
        except Exception as e:
            self.toast('❌ 生成 GIF 失败：%s' % e, 5000)
        self.show_panel()

    def quit(self):
        self.root.destroy()

    def run(self):
        self.root.mainloop()


if __name__ == '__main__':
    CaptureApp().run()
