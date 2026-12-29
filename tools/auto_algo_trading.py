import time
import ctypes
from ctypes import wintypes
import pyautogui
import pygetwindow as gw

user32 = ctypes.windll.user32

# 1. Conecta a thread atual ao Desktop Interativo do usuario (Default)
hdesk = user32.OpenInputDesktop(0, False, 0x01FF)
if not hdesk:
    print("[ERRO] Nao foi possivel acessar o Input Desktop.")
    exit(1)

user32.SetThreadDesktop(hdesk)

# 2. Localiza a janela do MetaTrader 5
mt5_windows = [w for w in gw.getAllWindows() if '1001361102' in w.title or 'ClearInvestimentos' in w.title or 'MetaTrader' in w.title]

if not mt5_windows:
    print("[ERRO] Janela do MetaTrader 5 nao encontrada no desktop interativo.")
    exit(1)

win = mt5_windows[0]
print(f"[OK] Janela encontrada: '{win.title}'")

# 3. Restaura e foca a janela
if win.isMinimized:
    win.restore()
time.sleep(0.3)
try:
    win.activate()
except Exception:
    user32.SetForegroundWindow(win._hWnd)

time.sleep(0.5)

# 4. Envia o atalho Ctrl + E (Toggle Algo Trading)
print("[INFO] Enviando atalho Ctrl + E para ligar o Algo Trading...")
pyautogui.hotkey('ctrl', 'e')
time.sleep(0.5)

print("[SUCESSO] Comando Ctrl+E disparado diretamente na interface do MetaTrader 5!")
