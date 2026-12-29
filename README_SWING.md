# Swing experimental — simulação

Implementação independente do painel existente. **Não há robô negociando na conta nem adaptador de envio real.** O comando `live` sempre falha; `--enviar` do emissor legado também foi desativado. A conta MT5 é consultada pelo MCP já configurado; nenhum login, senha ou token novo é solicitado.

Leia [o relatório](reports/VALIDACAO_SWING.md) e [a configuração concreta](config/swing.paper.json). Os limites de risco são fixos no núcleo: configurações divergentes são recusadas. Os R$ 500 são caixa **virtual** da simulação, sem considerar margem da corretora como poder de compra.

O [backtest histórico de 2024–2025](reports/backtest/RELATORIO.md) usa um universo definido em 2023 e compara a estratégia com CDI/CDB, IPCA e Ibovespa. Consulte as hipóteses de execução diária e os limites de cobertura antes de interpretar seus resultados. Protocolo em `config/backtest.protocol.json`; reprodução em `tools/backtest_swing.py`.

Dois EAs MQL5 separados, bloqueados fora do Strategy Tester, estão em `MQL5/Experts/B3Swing/`. Consulte [o resumo dos EAs e o estado do backtest solicitado](reports/Resumo%20Para%20ChatGPT.md); o teste MT5 2021–2026 ainda não foi executado e não deve ser confundido com o estudo Python de 2024–2025.

Python 3.11+ (validado com 3.13), biblioteca padrão. Execute da raiz:

```powershell
py -3.13 tools/test_swing.py
py -3.13 tools/inspect_swing_connection.py
py -3.13 tools/run_swing.py scan
py -3.13 tools/run_swing.py routine open
py -3.13 tools/run_swing.py routine mid
py -3.13 tools/run_swing.py routine close
```

`scan` coleta OHLC reais e indicadores sem criar ordens. Para obter histórico, adiciona temporariamente à Observação do Mercado apenas símbolos inicialmente não selecionados e os remove em `finally`, como o coletor preexistente. Não execute enquanto estiver editando manualmente essa lista. Falhas na limpeza são contabilizadas no relatório. As chamadas de negociação não pertencem à lista permitida do cliente da estratégia.

`routine` consulta conta e exposição em leitura e grava um snapshot com checklist. Não foram instalados serviços ou tarefas agendadas. Executar três consultas não oferece proteção contínua. A proteção server-side existe **apenas como hipótese do modelo paper**, ainda não comprovada na Clear.

Para reproduzir os cenários de execução sintéticos, rode os testes. Eles geram `reports/synthetic.scenarios.json` e `reports/synthetic.validation.sqlite3`, separados do banco operacional `state/swing.paper.sqlite3`.

`replay arquivo.json` permite reproduzir uma sequência de observações em conta virtual. Exige plano calculado por `swing.plan`, calendário válido, perfil de horário explícito no símbolo e revisão de eventos habilitada na configuração. Sem essas condições, falha fechado. Formato de entrada:

```text
{
  "plan": <resultado completo de swing.plan, com snapshot do sinal>,
  "submitted_at": <ISO com timezone>,
  "external_exposure": false,
  "observations": [
    {"id": <id único e estável>, "at": <ISO com timezone>,
     "last": <último negócio>, "bid": <melhor compra>, "ask": <melhor venda>,
     "available": <quantidade realmente executável no ask>,
     "phase": "continuous", "connected": true, "external_exposure": false}
  ]
}
```

Não se deve inferir `available` de um candle ou do volume diário: depende de fila, negócios e liquidez. O replay não inventa o caminho intradiário OHLC. Sem observações reais adequadas não há resultado histórico de execução válido. A liquidez da saída total é uma hipótese do modelo; falta de contraparte, rejeição ou limite de oscilação podem impedir uma saída real.

No Python, `Paper.submit` reserva a única entrada da carteira; `Paper.observe` concilia o ledger transacional antes de cancelar saldo. `mark_unknown` bloqueia novas entradas; `reconcile` exige snapshot completo de ordens (inclusive filhas), negócios e posições consistente com o ledger. Não há reenvio, nem importação automática de negócios desconhecidos. Um snapshot divergente mantém o bloqueio para revisão.

O banco conserva sinal, ticket `PAPER-*`, níveis fixos, execuções, custos, posição, proteção virtual, eventos e resultado líquido. `BEGIN IMMEDIATE`, identificador de sinal estável e IDs únicos de eventos evitam duplicação após reinício; evento com ID igual e conteúdo diferente é recusado. Stop e alvo não têm método de alteração. Não há pirâmide, nova ordem de reforço, saída parcial voluntária ou trailing stop. Execuções parciais pertencem à única entrada original e só a quantidade comprada ganha proteção.

O calendário atual contém apenas 03/11–31/12/2026. O gerador `tools/build_b3_calendar.py` documenta as fontes e regras dessa janela, sem extrapolar para 2027. Ações/fundos usam perfil `cash`; ETFs de renda variável usam `equity_etf`; ETF de renda fixa e símbolos sem classificação são recusados na submissão. Preencha `symbol_market_profiles` somente após confirmar o tipo de ativo. A revisão de eventos e avisos extraordinários deve ser específica da sessão; a versão atual depende de conferência humana e não possui feed de eventos corporativos.

Arquivos com dados de conta e snapshots de mercado ficam locais. O token continua em `.mcp.json`, já ignorado. Não publique esses arquivos nem o banco. Nenhum resultado autoriza negociação real; isso exige uma implementação de execução revisada, comprovação da proteção e autorização futura explícita.
