# MCP do MT5 Genial

Os servidores atendem somente no endereço local desta máquina. Mantenha o MT5 e o MetaEditor da Genial abertos enquanto usar as respectivas ferramentas.

| Servidor | Endereço | Consulta de verificação |
| --- | --- | --- |
| `terminal` | `http://127.0.0.1:22346/mcp` | `get_trading_account_info`, servidor `GenialInvestimentos-PRD` |
| `metaeditor` | `http://127.0.0.1:22345/mcp` | `get_time_information` |

Execute `python tools/mt5mcp.py` na raiz do projeto para verificar os dois. O script lê os cabeçalhos do `.mcp.json` local e mostra apenas o estado da conexão.

| Agente | Configuração local |
| --- | --- |
| **T3 Code** | Menu **MCP Servers** (ou `t3_mcp_server_update`): HTTP `terminal` (`http://127.0.0.1:22346/mcp`) e `metaeditor` (`http://127.0.0.1:22345/mcp`) com header `Authorization: Bearer <TOKEN>` (modelo em `.mcp.example.json`) |
| Codex | `.codex/config.toml`, em `mcp_servers.<nome>.http_headers` |
| Claude Code | Registro de escopo `local` feito com `claude mcp add-json`, além do `.mcp.json` do projeto |
| Grok | `.grok/config.toml`, em `mcp_servers.<nome>.headers` |
| OpenCode | `opencode.json`, em `mcp.<nome>.headers` |
| Antigravity | `.agents/mcp_config.json` no projeto e `~/.gemini/config/mcp_config.json` para o CLI instalado |

Para instalar e migrar em outra máquina (incluindo API Python nativa `MetaTrader5`, `MT5_TERMINAL_PATH` e agendamento Windows), veja [GUIA_MIGRACAO_NOVA_MAQUINA.md](../GUIA_MIGRACAO_NOVA_MAQUINA.md).

Os arquivos com chaves são locais e ficam fora do Git. Se aparecer HTTP 401, confira a chave vigente na aba **Servidor MCP** das opções do aplicativo correspondente. Atualize o cabeçalho `Authorization` do servidor afetado nos clientes locais e recarregue a sessão do agente. Uma porta sem resposta indica que é preciso conferir se o aplicativo e o servidor MCP estão ativos.

Valide a conexão com consultas de leitura. Os controles de autorização de ordens reais estão em [AGENTS.md](../AGENTS.md).
