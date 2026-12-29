import time
import ctypes
from ctypes import wintypes
import subprocess

user32 = ctypes.windll.user32

def find_terminal_hwnd():
    target_hwnds = []
    def enum_windows_proc(hwnd, lparam):
        if user32.IsWindowVisible(hwnd):
            length = user32.GetWindowTextLengthW(hwnd)
            buff = ctypes.create_unicode_buffer(length + 1)
            user32.GetWindowTextW(hwnd, buff, length + 1)
            title = buff.value
            if "MetaTrader" in title or "Clear" in title:
                target_hwnds.append((hwnd, title))
        return True
    
    WNDENUMPROC = ctypes.WINFUNCTYPE(ctypes.c_bool, wintypes.HWND, wintypes.LPARAM)
    user32.EnumWindows(WNDENUMPROC(enum_windows_proc), 0)
    return target_hwnds

hwnds = find_terminal_hwnd()
print("Janelas MT5 encontradas:", hwnds)

if hwnds:
    hwnd = hwnds[0][0]
    print(f"Focando janela {hwnd} ({hwnds[0][1]})...")
    user32.ShowWindow(hwnd, 9) # SW_RESTORE
    user32.SetForegroundWindow(hwnd)
    time.sleep(0.5)
    
    # Envia Ctrl + E via SendInput (VK_CONTROL = 0x11, 'E' = 0x45)
    VK_CONTROL = 0x11
    VK_E = 0x45
    KEYEVENTF_KEYUP = 0x0002

    user32.keybd_event(VK_CONTROL, 0, 0, 0)
    user32.keybd_event(VK_E, 0, 0, 0)
    time.sleep(0.1)
    user32.keybd_event(VK_E, 0, KEYEVENTF_KEYUP, 0)
    user32.keybd_event(VK_CONTROL, 0, KEYEVENTF_KEYUP, 0)
    print("Atalho Ctrl+E enviado com sucesso!")
else:
    print("Nenhuma janela do MT5 localizada.")
