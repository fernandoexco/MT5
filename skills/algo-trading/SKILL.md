---
name: algo-trading
description: Diagnóstico, controle e ativação remota ou assistida do Algo Trading no MetaTrader 5 (MT5). Cobre injeção de mensagens Win32 (WM_COMMAND 33527), conexões interativas via OpenInputDesktop, auditoria das 4 flags de permissão (experts_trade_allowed vs tradeapi_disabled vs trade_expert vs trade_allowed), armadilhas de UIPI no Windows 11 e resolução de retcode 10027 ('AutoTrading disabled by client'). Use sempre que precisar ligar/desligar Algo Trading, diagnosticar bloqueios de envio de ordens algorítmicas ou gerenciar o terminal MT5 remotamente.
---

# Controle e Diagnóstico de Algo Trading no MetaTrader 5 (MT5)

Esta skill consolida os procedimentos técnicos para **auditar, ativar e diagnosticar a permissão de negociação algorítmica (Algo Trading)** no MetaTrader 5 sob Windows, cobrindo desde automação remota de baixo nível via Win32 API até armadilhas de privilégios de interface (UIPI) e contingência com atalhos de hardware.

---

## 1. As 4 Camadas de Permissão de Trading no MT5

Para que qualquer robô (EA MQL5), script Python ou endpoint MCP consiga enviar uma ordem a mercado com sucesso, o MT5 exige que **quatro camadas simultâneas** estejam habilitadas:

| Camada | Indicador / Propriedade | Onde Configurar | Impacto se Desativado |
|---|---|---|---|
| **1. Servidor / Corretora** | `AccountInfo.trade_allowed == True` | Corretora (Clear/XP) | `TRADE_RETCODE_TRADE_DISABLED` |
| **2. Conta de Usuário** | `AccountInfo.trade_expert == True` | Cadastro / Tipo de Conta | `retcode: 10027 (AutoTrading disabled by client)` |
| **3. Terminal (Interface)** | `TerminalInfo.experts_trade_allowed == True` *(MCP: `terminal.experts_trade_allowed`)* | Botão "Algo Trading" na Toolbar ou `WM_COMMAND 33527` | `Tool 'trade_send_market_order' trading is not permitted` |
| **4. Subprocesso / API** | `TerminalInfo.tradeapi_disabled == False` | Teclado físico (`Ctrl + E`) com foco na janela sob UIPI | `retcode: 10027 (AutoTrading disabled by client)` |

> [!IMPORTANT]
> Uma ordem **só é aceita pelo MT5** se:
> `trade_allowed == True` **E** `trade_expert == True` **E** `tradeapi_disabled == False` **E** `experts_trade_allowed == True`.

---

## 2. Ativação Remota via Win32 API: O Comando `WM_COMMAND 33527`

### A Descoberta da Toolbar Padrão
No MetaTrader 5 (builds 6000+), os botões da barra de ferramentas superior pertencem à classe de janela `ToolbarWindow32` ("Padrão"). 
O botão **Algo Trading** (que alterna o status do robô entre verde/ativo e vermelho/inativo) possui o Command ID interno:

$$\mathbf{ID = 33527}$$

### Injeção de Controle Direto via Python
Qualquer agente ou script pode alternar o estado do Algo Trading no terminal sem precisar clicar com o mouse, enviando uma mensagem `WM_COMMAND` diretamente para o `HWND` da janela principal do MT5 (`MetaQuotes::MetaTrader::5.00`):

```python
import win32gui
import win32con

WM_COMMAND = 0x0111
CMD_ALGO_TRADING = 33527  # ID exato do Algo Trading no MT5

# Localiza o HWND da janela principal
hwnd_mt5 = win32gui.FindWindow("MetaQuotes::MetaTrader::5.00", None)
if hwnd_mt5:
    # Alterna o botao Algo Trading
    win32gui.SendMessage(hwnd_mt5, WM_COMMAND, CMD_ALGO_TRADING, 0)
    print("Comando WM_COMMAND 33527 enviado com sucesso!")
```

### Acesso ao Desktop Interativo (`OpenInputDesktop`)
Se o agente ou subprocesso estiver rodando em uma sessão de terminal sem console gráfico direto (ex.: agente em background, SSH ou serviço):
```python
import win32service

# Conecta a thread atual ao desktop interativo do usuario logado (WinSta0\Default)
hdesk = win32service.OpenInputDesktop(0, False, 0x01FF)
if hdesk:
    hdesk.SetThreadDesktop()
```

---

## 3. A Armadilha de Segurança: UIPI no Windows 11 e `retcode 10027`

### O Fenômeno de Ativação Parcial
Ao disparar `WM_COMMAND 33527` ou simulações sintéticas de teclado (`pyautogui`, `SendKeys`, `keybd_event`) a partir de um processo de IA/terminal sem foco físico de hardware:
1. A interface do MT5 responde: o botão na toolbar muda de cor e a API MCP passa a reportar:
   ```json
   "experts_trade_allowed": true
   ```
2. **Porém**, o núcleo de segurança do MT5 sob o subsistema **UIPI (User Interface Privilege Isolation)** do Windows 11 mantém uma trava de segurança intradiária:
   ```python
   terminal_info().tradeapi_disabled = True
   account_info().trade_expert = False
   ```
3. Qualquer envio de ordem via API retorna o erro:
   > `retcode: 10027, comment: 'AutoTrading disabled by client'`

### Causa Raiz Comprovada
O executável do MT5 implementa proteção de integridade contra malwares que tentam injetar ordens silenciosas via janelas em segundo plano. Ele exige que o evento de habilitação venha de um **dispositivo de entrada de hardware real (teclado/mouse físico) enquanto a janela está em primeiro plano ativo**.

### Procedimento de Contingência Física (O Passo Humano)
Quando `tradeapi_disabled == True`:
1. Orientar o usuário a dar um clique com o mouse na janela física do MT5 no computador.
2. Pressionar no teclado físico o atalho:
   $$\mathbf{Ctrl + E}$$
3. O ícone do Algo Trading passará a exibir um ícone de play verde definitivo, liberando simultaneamente `tradeapi_disabled = False` e `trade_expert = True`.

---

## 4. Ferramenta CLI de Gestão e Diagnóstico

A skill disponibiliza o utilitário [`manage_algo_trading.py`](scripts/manage_algo_trading.py) para diagnóstico e controle imediato:

### 1. Inspecionar Status Completo (MCP + Python Nativo + Win32)
```powershell
python skills/algo-trading/scripts/manage_algo_trading.py --status
```
*Exemplo de saída:*
```text
=================================================================
  STATUS DO ALGO TRADING NO METATRADER 5
=================================================================
[MCP] Terminal: None (Build 6230)
[MCP] experts_trade_allowed : True
[MT5 Nativo] trade_expert       : False
[MT5 Nativo] tradeapi_disabled  : True
[MT5 Nativo] trade_allowed (acc): True
[MT5 Nativo] trade_allowed (ter): False

[Win32] Janelas MT5 detectadas: 1
  * HWND: 1115900 | Classe: MetaQuotes::MetaTrader::5.00 | Titulo: '1001361102 - ClearInvestimentos-CLEAR...'

--- DIAGNOSTICO ---
[STATUS: TRAVADO] TerminalInfo.tradeapi_disabled = True (Erro retcode 10027).
  -> Solucao: Dê foco na janela fisica do MT5 e pressione Ctrl + E no teclado.
=================================================================
```

### 2. Alternar Remotamente via `WM_COMMAND 33527`
```powershell
python skills/algo-trading/scripts/manage_algo_trading.py --toggle-wm
```

### 3. Tentar Foco e Envio de Atalho Virtual
```powershell
python skills/algo-trading/scripts/manage_algo_trading.py --toggle-hotkey
```

---

## 5. Fluxograma de Decisão para Agentes de IA

```mermaid
flowchart TD
    A["Agente precisa enviar ordem algorítmica"] --> B{"trade_allowed == True?"}
    B -- "Não" --> C["Bloqueio na Corretora: Verificar roteamento/cadastro da conta"]
    B -- "Sim" --> D{"experts_trade_allowed == True?"}
    D -- "Não" --> E["Executar: manage_algo_trading.py --toggle-wm (WM_COMMAND 33527)"]
    E --> F{"experts_trade_allowed ligou?"}
    F -- "Não" --> G["Verificar permissão em Ferramentas > Opções > Expert Advisors"]
    F -- "Sim" --> H{"tradeapi_disabled == False?"}
    D -- "Sim" --> H
    H -- "Sim" --> I["LIBERADO: Disparar ordem a mercado (sucesso garantido)"]
    H -- "Não (retcode 10027)" --> J["Trava UIPI detectada: Orientar usuário a focar MT5 e teclar Ctrl + E"]
```

---

## 6. Checklist de Prevenção e Melhores Práticas

1. **Sempre audite antes de enviar:** Nunca envie uma ordem real sem checar previamente se `tradeapi_disabled == False`.
2. **Fallback Gracioso:** Se a API retornar `retcode 10027`, o script não deve entrar em loop infinito de tentativas; deve exibir imediatamente a mensagem clara: *"Pressione Ctrl + E no MT5 físico para liberar o trading algorítmico"*.
3. **Persistência do Estado:** Uma vez que o usuário pressiona `Ctrl + E` com o terminal aberto, a liberação permanece ativa durante toda a sessão do MT5 até que o terminal seja fechado ou reiniciado.
