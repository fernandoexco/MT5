"""Script utilitario para diagnostico e controle do Algo Trading no MetaTrader 5.

Permite:
1. Inspecionar status de trading algoritmico (MCP + Python MT5).
2. Alternar o Algo Trading via Windows API WM_COMMAND 33527 (Toolbar Padrao do MT5).
3. Tentar focar e disparar o atalho de teclado Ctrl + E.
"""

import sys
import time
import argparse
import ctypes
from ctypes import wintypes

user32 = ctypes.windll.user32
kernel32 = ctypes.windll.kernel32

WM_COMMAND = 0x0111
CMD_ALGO_TRADING = 33527  # ID exato do botao Algo Trading na Toolbar Padrao do MT5
SW_RESTORE = 9


def attach_input_desktop():
    """Conecta a thread atual ao desktop interativo caso necessario."""
    try:
        import win32service
        hdesk = win32service.OpenInputDesktop(0, False, 0x01FF)
        if hdesk:
            hdesk.SetThreadDesktop()
            return True
    except Exception:
        pass
    
    # Fallback ctypes
    try:
        hdesk = user32.OpenInputDesktop(0, False, 0x01FF)
        if hdesk:
            user32.SetThreadDesktop(hdesk)
            return True
    except Exception:
        pass
    return False


def find_mt5_windows():
    """Localiza as janelas principais do MetaTrader 5."""
    attach_input_desktop()
    found = []

    def enum_proc(hwnd, lparam):
        if user32.IsWindowVisible(hwnd):
            length = user32.GetWindowTextLengthW(hwnd)
            buff = ctypes.create_unicode_buffer(length + 1)
            user32.GetWindowTextW(hwnd, buff, length + 1)
            title = buff.value

            class_buff = ctypes.create_unicode_buffer(256)
            user32.GetClassNameW(hwnd, class_buff, 256)
            cls_name = class_buff.value

            if "Chrome" in cls_name or "Edge" in cls_name:
                return True

            if cls_name == "MetaQuotes::MetaTrader::5.00" or ("Clear" in title and "Netting" in title):
                found.append((hwnd, title, cls_name))
        return True

    WNDENUMPROC = ctypes.WINFUNCTYPE(ctypes.c_bool, wintypes.HWND, wintypes.LPARAM)
    user32.EnumWindows(WNDENUMPROC(enum_proc), 0)
    return found


def send_wm_command_toggle(hwnd):
    """Envia a mensagem de controle WM_COMMAND 33527 para a janela do MT5."""
    attach_input_desktop()
    res = user32.SendMessageW(hwnd, WM_COMMAND, CMD_ALGO_TRADING, 0)
    return res


def send_hotkey_ctrl_e(hwnd):
    """Restaura a janela e envia Ctrl + E via simulacao de teclado."""
    attach_input_desktop()
    user32.ShowWindow(hwnd, SW_RESTORE)
    user32.SetForegroundWindow(hwnd)
    time.sleep(0.3)

    VK_CONTROL = 0x11
    VK_E = 0x45
    KEYEVENTF_KEYUP = 0x0002

    user32.keybd_event(VK_CONTROL, 0, 0, 0)
    user32.keybd_event(VK_E, 0, 0, 0)
    time.sleep(0.1)
    user32.keybd_event(VK_E, 0, KEYEVENTF_KEYUP, 0)
    user32.keybd_event(VK_CONTROL, 0, KEYEVENTF_KEYUP, 0)


def check_status():
    """Verifica e imprime o estado do Algo Trading via MCP e via MT5 Python."""
    print("=" * 65)
    print("  STATUS DO ALGO TRADING NO METATRADER 5")
    print("=" * 65)

    # 1. MCP
    mcp_ok = False
    try:
        import pathlib
        p = pathlib.Path(__file__).resolve()
        while p.parent != p and p.name != 'MCP_MT5':
            p = p.parent
        tools_dir = p / 'tools'
        if tools_dir.exists() and str(tools_dir) not in sys.path:
            sys.path.insert(0, str(tools_dir))
        from mt5mcp import MT5
        m = MT5()
        acc = m.call('get_trading_account_info')
        term = acc.get('terminal', {})
        print(f"[MCP] Terminal: {term.get('company')} (Build {term.get('build')})")
        print(f"[MCP] experts_trade_allowed : {term.get('experts_trade_allowed')}")
        print(f"[MCP] mcp_trade_allowed     : {term.get('mcp_trade_allowed')}")
        mcp_ok = True
    except Exception as e:
        print(f"[MCP] Indisponivel ou erro: {e}")

    # 2. Pacote Python MT5
    py_ok = False
    try:
        import MetaTrader5 as mt5
        if mt5.initialize():
            t_info = mt5.terminal_info()
            a_info = mt5.account_info()
            print(f"[MT5 Nativo] trade_expert       : {a_info.trade_expert}")
            print(f"[MT5 Nativo] tradeapi_disabled  : {t_info.tradeapi_disabled}")
            print(f"[MT5 Nativo] trade_allowed (acc): {a_info.trade_allowed}")
            print(f"[MT5 Nativo] trade_allowed (ter): {t_info.trade_allowed}")
            py_ok = True
            mt5.shutdown()
        else:
            print("[MT5 Nativo] mt5.initialize() retornou False.")
    except Exception as e:
        print(f"[MT5 Nativo] Erro: {e}")

    # 3. Janelas Win32
    wins = find_mt5_windows()
    print(f"\n[Win32] Janelas MT5 detectadas: {len(wins)}")
    for h, title, cls in wins:
        clean_title = title.encode('ascii', 'replace').decode('ascii')
        print(f"  * HWND: {h} | Classe: {cls} | Titulo: '{clean_title}'")

    print("\n--- DIAGNOSTICO ---")
    if py_ok:
        if not t_info.tradeapi_disabled and a_info.trade_expert:
            print("[STATUS: LIBERADO] O Algo Trading esta 100% ativo para envio de ordens via API!")
        elif t_info.tradeapi_disabled:
            print("[STATUS: TRAVADO] TerminalInfo.tradeapi_disabled = True (Erro retcode 10027).")
            print("  -> Solucao: Dê foco na janela fisica do MT5 e pressione Ctrl + E no teclado.")
    elif mcp_ok:
        if term.get('experts_trade_allowed'):
            print("[STATUS: PARCIAL] experts_trade_allowed = True no MCP.")
        else:
            print("[STATUS: DESATIVADO] experts_trade_allowed = False. Execute com --toggle-wm.")
    print("=" * 65)


def main():
    parser = argparse.ArgumentParser(description="Gerenciador de Algo Trading MT5 (Win32 + MCP + Python)")
    parser.add_argument('--status', action='store_true', help="Verifica status completo de trading algoritmico")
    parser.add_argument('--toggle-wm', action='store_true', help="Alterna Algo Trading via Win32 WM_COMMAND 33527")
    parser.add_argument('--toggle-hotkey', action='store_true', help="Foca janela e envia Ctrl + E via teclado virtual")
    args = parser.parse_args()

    if not any([args.status, args.toggle_wm, args.toggle_hotkey]):
        args.status = True

    if args.toggle_wm:
        wins = find_mt5_windows()
        if not wins:
            print("[ERRO] Nenhuma janela MT5 encontrada para enviar WM_COMMAND.")
            sys.exit(1)
        hwnd = wins[0][0]
        print(f"[INFO] Enviando WM_COMMAND 33527 para HWND {hwnd} ({wins[0][1]})...")
        res = send_wm_command_toggle(hwnd)
        print(f"[OK] Retorno do SendMessage: {res}")
        time.sleep(0.5)

    if args.toggle_hotkey:
        wins = find_mt5_windows()
        if not wins:
            print("[ERRO] Nenhuma janela MT5 encontrada para enviar atalho.")
            sys.exit(1)
        hwnd = wins[0][0]
        print(f"[INFO] Focando HWND {hwnd} e enviando atalho Ctrl + E...")
        send_hotkey_ctrl_e(hwnd)
        print("[OK] Atalho Ctrl + E enviado.")
        time.sleep(0.5)

    if args.status or args.toggle_wm or args.toggle_hotkey:
        check_status()


if __name__ == '__main__':
    main()
