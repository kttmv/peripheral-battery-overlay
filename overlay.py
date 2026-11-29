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
from PIL import Image, ImageDraw, ImageTk
from battery import battery, headset_battery

DEVICES = {
    'KD65A': (30, battery),
    'V9 PRO': (20, headset_battery),
}

def status_rows(levels, preview=False):
    rows = {}
    for name, (threshold, _) in DEVICES.items():
        level = levels[name]
        if preview or (level is not None and level < threshold):
            value = 'Нет ответа' if level is None else f'{level} %'
            rows[name] = f'{name} · {value}'
    return rows

def device_icon(name, size):
    # Draw at 4x on a 24-unit grid to retain smooth edges at small DPI sizes.
    image = Image.new('RGBA', (96, 96))
    draw = ImageDraw.Draw(image)
    if name == 'KD65A':
        color = '#99dbef'
        draw.rounded_rectangle((4, 20, 91, 75), radius=9, outline=color, width=7)
        for x in (18, 34, 50, 66):
            draw.rounded_rectangle((x, 33, x + 8, 41), radius=2, fill=color)
        draw.rounded_rectangle((25, 52, 71, 59), radius=3, fill=color)
    else:
        color = '#c8b6ff'
        draw.arc((10, 7, 85, 84), 180, 360, fill=color, width=9)
        for x in (10, 65):
            draw.rounded_rectangle((x, 43, x + 20, 82), radius=8, fill=color)
    return image.resize((size, size), Image.Resampling.LANCZOS)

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
    panel = tk.Frame(root, bg='#222733', padx=9, pady=4)
    panel.pack()
    icon_size = max(16, round(root.winfo_fpixels('13.5p')))
    icons = {name: ImageTk.PhotoImage(device_icon(name, icon_size)) for name in DEVICES}
    labels = {}
    for index, name in enumerate(DEVICES):
        row = tk.Label(panel, image=icons[name], compound='left', anchor='w',
                       bg='#222733', fg='#fff0cf', padx=0, pady=1,
                       borderwidth=0, font=('Segoe UI', 10))
        row.grid(row=index, column=0, sticky='w')
        labels[name] = row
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
                tray.title = '\n'.join(status_rows(levels, preview=True).values())
        for name in DEVICES:
            if now >= next_poll[name] and name not in busy:
                busy.add(name)
                threading.Thread(target=read, args=(name,), daemon=True).start()
        rows = status_rows(levels, now < preview_until)
        if rows:
            for name, label in labels.items():
                if name in rows:
                    label.config(text='  ' + rows[name])
                    label.grid()
                else:
                    label.grid_remove()
            root.update_idletasks()
            rect = wintypes.RECT()
            user.SystemParametersInfoW(48,0,ctypes.byref(rect),0)
            w,h = panel.winfo_reqwidth(),panel.winfo_reqheight()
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


