import ctypes
from ctypes import wintypes
import queue
import sys
import threading
import time
import tkinter as tk
import winreg

import hid
import pystray
from PIL import Image, ImageDraw
from battery import battery, headset_battery

DEVICES = {
    'KD65A': (30, battery),
    'V9 PRO': (20, headset_battery),
}

def status_lines(levels, preview=False):
    lines = []
    for name, (threshold, _) in DEVICES.items():
        level = levels[name]
        if preview or (level is not None and level < threshold):
            value = 'Нет ответа' if level is None else f'{level} %'
            lines.append(f'{name} · {value}')
    return lines

RUN_KEY = r'Software\Microsoft\Windows\CurrentVersion\Run'
def startup_enabled(item=None):
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as key:
            return winreg.QueryValueEx(key, 'KD65Battery')[0] == f'"{sys.executable}"'
    except FileNotFoundError:
        return False

def toggle_startup(icon, item):
    enabled = startup_enabled()
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as key:
        if enabled:
            winreg.DeleteValue(key, 'KD65Battery')
        else:
            winreg.SetValueEx(key, 'KD65Battery', 0, winreg.REG_SZ, f'"{sys.executable}"')

def main():
    kernel = ctypes.windll.kernel32
    mutex = kernel.CreateMutexW(None, False, 'Local\\KD65BatteryOverlay')
    if kernel.GetLastError() == 183:
        return
    user = ctypes.windll.user32
    user.SetProcessDPIAware()
    root = tk.Tk()
    root.withdraw()
    root.overrideredirect(True)
    root.attributes('-topmost', True)
    root.attributes('-alpha', 0.94)
    label = tk.Label(root, bg='#222733', fg='#fff0cf', padx=10, pady=5,
                     font=('Segoe UI', 10))
    label.pack()
    root.geometry("1x1+32000+32000")
    root.deiconify()
    root.update_idletasks()
    hwnd = user.GetParent(root.winfo_id())
    user.SetWindowLongW(hwnd, -20, user.GetWindowLongW(hwnd,-20) | 0x080800a0)
    image = Image.new('RGBA',(64,64))
    draw = ImageDraw.Draw(image)
    draw.rounded_rectangle((3,14,54,49),6,fill='#273341',outline='#e2e9ee',width=4)
    draw.rectangle((55,25,60,38),fill='#e2e9ee')
    draw.rectangle((10,21,27,42),fill='#ffc75c')
    events = queue.Queue()
    def preview(icon,item):
        events.put(('preview',None))
    tray = pystray.Icon('KD65Battery', image, 'Проверка заряда устройств', pystray.Menu(
        pystray.MenuItem('Показать заряд', preview, default=True),
        pystray.MenuItem('Запускать при входе в Windows', toggle_startup, checked=startup_enabled),
        pystray.MenuItem('Выход', lambda icon,item: events.put(('quit',None)))))
    tray.run_detached()
    levels = dict.fromkeys(DEVICES)
    preview_until = 0
    next_poll = dict.fromkeys(DEVICES, 0)
    busy = set()

    def read(name):
        try:
            value = DEVICES[name][1]()
        except (OSError, ValueError):
            value = None
        events.put(('reading', (name, value)))

    def tick():
        nonlocal preview_until
        now = time.monotonic()
        while not events.empty():
            kind, value = events.get_nowait()
            if kind == 'quit':
                tray.stop()
                root.destroy()
                return
            if kind == 'preview':
                preview_until = now + 7
                for name in DEVICES:
                    next_poll[name] = now
            if kind == 'reading':
                name, level = value
                busy.discard(name)
                levels[name] = level
                next_poll[name] = now + (60 if level is not None else 15)
                tray.title = '\n'.join(status_lines(levels, preview=True))
        for name in DEVICES:
            if now >= next_poll[name] and name not in busy:
                busy.add(name)
                threading.Thread(target=read, args=(name,), daemon=True).start()
        lines = status_lines(levels, now < preview_until)
        if lines:
            label.config(text='\n'.join('🔋  ' + line for line in lines))
            root.update_idletasks()
            rect = wintypes.RECT()
            user.SystemParametersInfoW(48,0,ctypes.byref(rect),0)
            w,h = label.winfo_reqwidth(),label.winfo_reqheight()
            root.geometry(f'{w}x{h}+{rect.right-w-12}+{rect.bottom-h-12}')
            if root.state() == "withdrawn":
                root.deiconify()
            root.update_idletasks()
            hwnd = user.GetParent(root.winfo_id())
            user.SetWindowLongW(hwnd, -20, user.GetWindowLongW(hwnd,-20) | 0x080800a0)
            user.SetWindowPos(hwnd,-1,rect.right-w-12,rect.bottom-h-12,w,h,0x50)
        elif root.state() != "withdrawn":
            root.withdraw()
        root.after(400,tick)
    tick()
    root.mainloop()

if __name__ == '__main__':
    main()


