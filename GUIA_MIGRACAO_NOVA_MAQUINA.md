# Guia Universal de Migração — MT5 Genial + T3 Code + Estratégia Campeã (Qualquer IA)

Este guia permite colocar **100% operacional em outra máquina Windows** a conexão com a API do MetaTrader 5 (Genial), o servidor MCP no **T3 Code** (ou qualquer motor de IA: Claude, Codex, Gemini, Antigravity, Grok, Cursor, Copilot, OpenCode) e o robô **Swing Trade Campeão (`CAX + Vol + 2 Andares + LFTB11`)** com continuidade exata do placar.

> **REGRA DE OURO ANTES DE LIGAR NA NOVA MÁQUINA:**
> Nunca deixe o robô **LIVE** rodando em duas máquinas ao mesmo tempo. Desligue a máquina antiga (ou rode `tools/setup_genial_swing_schedule.ps1 -Action Remove` nela) antes de ativar `-Action InstallLive` na máquina nova.

---

## 1. Preparação da Nova Máquina (5 minutos)

1. **Instale os pré-requisitos:**
   - **Git** e **Python 3.11+** (marque *"Add Python to PATH"*).
   - **MetaTrader 5 da Genial Investimentos**, faça login na conta real (`GenialInstitucional-PRD` / `GenialInvestimentos-PRD`) e **mantenha o terminal aberto**.
2. **Clone o repositório e instale as dependências Python:**
   ```powershell
   git clone https://github.com/fernandoexco/MT5.git C:\MT5_Bot
   cd C:\MT5_Bot
   pip install -r requirements.txt
   ```
3. **Ative o Algo Trading no MT5 da Genial:**
   - Foque a janela do MT5 e pressione **`Ctrl + E`** (botão *Algo Trading* deve ficar verde).
   - Em *Ferramentas → Opções → Expert Advisors*, marque **Permitir negociação algorítmica**.
   - Se o terminal bloquear envio via API (`retcode 10027`), consulte `.agents/skills/algo-trading/SKILL.md`.

---

## 2. Como Funciona a Conexão com a API do MT5 (2 Canais)

O projeto usa **dois canais complementares** — ambos 100% locais (sem expor internet):

### Canal A — API Python Nativa (`MetaTrader5` via IPC — usado pelo robô e relatórios)
- Código: `tools/mt5_broker.py`
- Conecta direto ao processo local `terminal64.exe` via `mt5.initialize(path=...)`.
- Por padrão procura `Z:\MT5\Genial\terminal64.exe`. Se na nova máquina o MT5 estiver em outro caminho (ex.: `C:\Program Files\Genial MetaTrader 5\terminal64.exe`), defina a variável de usuário `MT5_TERMINAL_PATH`:
  ```powershell
  [Environment]::SetEnvironmentVariable("MT5_TERMINAL_PATH", "C:\Caminho\Do\terminal64.exe", "User")
  ```
- **Teste somente leitura:**
  ```powershell
  python tools/swing_mt5_bot.py status
  ```
  Deve mostrar a conta conectada, `Algo Trading: terminal=True conta=True expert=True api_bloqueada=False` e a custódia real (`21 LFTB11`).

### Canal B — Servidor MCP HTTP do MT5 / MetaEditor (usado pelo T3 Code e pelas IAs)
1. **Ative o Servidor MCP dentro do MT5 e do MetaEditor:**
   - No MT5: *Ferramentas → Opções → Servidor MCP* → ative na porta **`22346`** (`http://127.0.0.1:22346/mcp`) e copie o token `Authorization`.
   - No MetaEditor (opcional, para compilar MQL5): *Ferramentas → Opções → Servidor MCP* → ative na porta **`22345`** (`http://127.0.0.1:22345/mcp`) e copie o token.
2. **Crie o arquivo local `.mcp.json` (nunca vai para o Git):**
   - Copie `.mcp.example.json` para `.mcp.json` e substitua os dois tokens pelos copiados do MT5/MetaEditor.
3. **Conecte no T3 Code (ou no seu agente preferido):**
   - **No T3 Code:** abra o projeto clonado e adicione os servidores HTTP `terminal` (`http://127.0.0.1:22346/mcp`) e `metaeditor` (`http://127.0.0.1:22345/mcp`) com o header `Authorization: Bearer <SEU_TOKEN>` (via menu **MCP Servers** ou pedindo à IA usando `t3_mcp_server_update`).
   - **Outros agentes (Claude Code, Codex, Antigravity, Grok, OpenCode):** veja a tabela em `tools/README_MT5_MCP.md`.
4. **Teste o canal MCP (somente leitura):**
   ```powershell
   python tools/mt5mcp.py
   ```

---

## 3. Ativar o Robô e Restaurar o Estado da Estratégia (1 comando)

O repositório já inclui em `config/migracao_estado/` o retrato limpo (sem senhas/tokens) do marco inicial (`29/12/2026 11:10`), do aporte PIX de `R$ 1.860,01` contabilizado por cotas, do estado do freio em 2 andares e da carteira `LEGACY PAPER`.

Rode no PowerShell (na pasta do repositório clonado):
```powershell
powershell -ExecutionPolicy Bypass -File tools/setup_genial_swing_schedule.ps1 -Action InstallLive -TerminalPath "C:\Caminho\Do\terminal64.exe"
```
Esse único comando:
1. Configura `MT5_TERMINAL_PATH` e `GENIAL_LIVE_AUTHORIZED=1`.
2. Copia automaticamente `config/migracao_estado/*` para `state/` (se `state/` ainda não existir).
3. Agenda no Windows Task Scheduler (modo silencioso via `pythonw.exe`):
   - `GenialSwingMT5_Scan_1720` (**18:15**, Seg–Sex) → `scan --live` (**Estratégia Campeã**)
   - `GenialSwingMT5_Execute_1002` (**10:02**, Seg–Sex) → `execute --live` (**Estratégia Campeã**)
   - `GenialSwingMT5_LegacyPaper_Scan_1816` (**18:16**, Seg–Sex) → `scan --strategy legacy` (**Anterior PAPER**)
   - `GenialSwingMT5_LegacyPaper_Exec_1003` (**10:03**, Seg–Sex) → `execute --strategy legacy` (**Anterior PAPER**)

Valide em seguida:
```powershell
python tools/swing_mt5_bot.py status
python tools/placar_carteira.py
python tools/ilustrar_champion_live.py reports/teste_migracao.png
```

---

## 4. Prompt Pronto para Colar no T3 Code da Nova Máquina (Qualquer Motor de IA)

Abra a pasta clonada no **T3 Code** na nova máquina e cole exatamente isto:

> Leia `AGENTS.md`, `memory/bastao.md`, `memory/aprendizados.md` e `GUIA_MIGRACAO_NOVA_MAQUINA.md`.
> 1. Verifique a conexão com o MT5 da Genial rodando `python tools/swing_mt5_bot.py status`, `python tools/mt5mcp.py` e `python tools/placar_carteira.py`.
> 2. Confirme se as 4 tarefas do Windows Task Scheduler estão ativas (`powershell -ExecutionPolicy Bypass -File tools/setup_genial_swing_schedule.ps1 -Action Status`).
> 3. Crie nesta sessão os 9 relatórios automáticos agendados (Seg–Sex às `10:15`, `11:15`, `12:15`, `13:15`, `14:15`, `15:15`, `16:15`, `17:15` e fechamento `18:30`) usando o prompt da Estratégia Nova LIVE (`placar_carteira.py` + `ilustrar_champion_live.py` + `swing_mt5_bot.py status` + conferência MT5 somente leitura).
> 4. Me mostre o placar atual e o gráfico padrão de 3 painéis para confirmar que está 100% operacional.

---

## 5. Resumo da Estratégia Ativa (Referência Rápida para IAs)

- **Estratégia LIVE (`champion`):** `CAX` (SMA50 no BOVA11/IBOV: Alta=`C`, Neutro=`A`, Baixa=`X`) + Volatilidade (`vol20` ativo 1,0%/d + mercado 1,2%/d, piso 30%) + Diversificação (setor e corr60 < 0,70) + Freio 2 Andares com Treino Virtual (-6% → 0,5×; -10% → pausa real com retomada progressiva pelo simulado) + Estacionamento automático de caixa em **`LFTB11`** (IR 15% na fonte, sem IOF, lote 1 cota) + Quebra automática de lote padrão/fracionário (`split_b3_orders`).
- **Teto operacional atual (`LIVE_BUDGET`):** `R$ 2.856,00` (R$ 996,00 iniciais + aporte PIX R$ 1.860,01 em 29/12/2026). Para novos aportes futuros: atualizar `LIVE_BUDGET` em `tools/swing_mt5_bot.py` e rodar `python tools/placar_carteira.py --aporte <VALOR>`.
- **Evidência quantitativa:** `research/solucao_gestao_risco_20261229/README.md`.
