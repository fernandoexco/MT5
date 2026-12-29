# Memória e Instruções Globais para Agentes de IA

Este arquivo define as diretrizes universais de operação para **qualquer agente de Inteligência Artificial** (GPT/Codex, Claude, Grok, OpenCode, Antigravity, Gemini, GitHub Copilot, Cursor, etc.) atuando no repositório **MCP_MT5**.

---

## 1. Memória do Projeto e Passagem de Bastão

Ao iniciar qualquer interação neste projeto:
1. **Leia [`memory/bastao.md`](file:///Y:/Claude/MCP_MT5/memory/bastao.md)** (ou `.codex/memory/bastao-codex.md`) para assimilar o estado mais recente das entregas, validações quantitativas, sinais em aberto e pendências.
2. **Consulte [`memory/aprendizados.md`](file:///Y:/Claude/MCP_MT5/memory/aprendizados.md)** (ou `.codex/memory/aprendizados.md`) para conhecer decisões arquiteturais já validadas, falhas corrigidas e armadilhas técnicas (*gotchas*). Nunca reutilize conclusões históricas sem verificar as evidências e o código fonte.
3. **Ao finalizar a tarefa:** Execute a skill `/registrar` para registrar novos aprendizados em `memory/aprendizados.md` e atualizar `memory/bastao.md`.

---

## 2. Ecossistema de Skills Disponíveis

O repositório padroniza procedimentos operacionais em formato aberto (Agent Skills Specification: YAML frontmatter + Markdown). As skills estão sincronizadas em `.agents/skills/`, `.claude/skills/` e `skills/`:

1. **`registrar`**: Automatiza a extração e o registro de aprendizados, armadilhas técnicas e passagem de bastão multi-IA.
2. **`mql5-b3-quant-tester`**: Desenvolvimento, compilação CLI (`MetaEditor64.exe`), validação de EAs MQL5, simulador Python multiativo e bateria estatística de robustez (bootstrap, estresse de custos, leave-one-out).
3. **`b3-swing-ifr2-alta-eficiencia`**: Estratégia quantitativa principal (+40,36% a.a., PF 4,95, Hit Rate 82,05%, DD -3,68%). Reversão à média em IFR(2) < 25, filtro SMA(20), força relativa $RS_{60} > 0$ e dimensionamento Half-Kelly com caixa remunerado a 100% do CDI.
4. **`b3-swing-ponto-continuo`**: Setup seguidor de tendência (+156,84% em 5 anos, PF 1,33, DD -15,93%). Recuos até a MME 21, confirmação de rompimento de máxima e alvo assimétrico de 2× ATR.
5. **`organizar-acervo-bibliografico`**: Organização de acervos de livros, PDFs e apostilas (pasta plana, nomenclatura padronizada e OCR paralelo Tesseract).
6. **`algo-trading`**: Diagnóstico, auditoria das 4 camadas de permissão e controle remoto/assistido do Algo Trading no MT5 (injeção Win32 `WM_COMMAND 33527`, `OpenInputDesktop`, resolução de `retcode 10027` sob UIPI no Windows 11 e atalho `Ctrl + E`).
7. **`clear-smart-trader-swing`**: Estratégia institucional de Swing Trade IFR2 Híbrido para banca de R$ 500 via Clear Smart Trader API REST/OAuth2 (`CORE_HIBRIDO_500`: +38,82% líq. IR em 1A, +92,14% em 5A; roteamento fracionário `*F` isento de IR < R$ 20k/mês, manifesto SHA-256 e reconciliação SQLite).
8. **[`b3-ilustrar-entrada-ifr2`](.agents/skills/b3-ilustrar-entrada-ifr2/SKILL.md)**: Padrão visual para explicar a perspectiva de compra, com mapa atual dos ativos e exemplo histórico anotado de entrada e saída.

---

## 3. Conexão Automática ao MetaTrader 5 (MCP)

O **Genial Investimentos MT5** (`Z:/MT5/Genial`, servidor `GenialInvestimentos-PRD`) atende o MCP `terminal` em `http://127.0.0.1:22346/mcp`. O MCP `metaeditor` atende em `http://127.0.0.1:22345/mcp` enquanto o MetaEditor estiver aberto.

- Na primeira tarefa que exigir acesso ao MT5 em cada sessão, utilize o endpoint MCP `terminal`. Se o terminal estiver fechado, abra `Z:/MT5/Genial/terminal64.exe` e aguarde a resposta do servidor local.
- Se o MCP direto não estiver ativo na sessão da IA, utilize `tools/mt5mcp.py`, que lê `.mcp.json`. Rode `python tools/mt5mcp.py` para testar os dois servidores em modo somente leitura. Veja [configuração por agente](tools/README_MT5_MCP.md).
- **Segurança de Credenciais:** Nunca exponha senhas, tokens ou dados de conta no chat, em relatórios ou em commits do Git.
- Confirme a conexão com `get_trading_account_info` e valide o servidor `GenialInvestimentos-PRD`.

---

## 4. Regras Operacionais e Limites de Segurança

- **PROIBIDO ENVIO DE ORDENS REAIS SEM AUTORIZAÇÃO:** O modo padrão do projeto é exclusivamente de simulação, backtest e paper trading. Qualquer envio real à bolsa exige prévia apresentação detalhada e aprovação explícita do usuário.
- **Limitação de Lote Fracionário:** O servidor MT5 da Clear não possui símbolos fracionários (sem sufixo `F`). Para capitais pequenos (R$ 500), simulações de carteira multiativo com frações de lote ou ações unitárias devem ser executadas no simulador consolidado em Python sobre candles D1 reais.
- **Integridade Científica:** Nunca invente resultados de backtest, nunca ignore custos/slippages e nunca otimize parâmetros usando dados do período fora da amostra (*out-of-sample*).
