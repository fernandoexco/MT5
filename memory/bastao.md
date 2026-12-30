## 29/12/2026 | Estratégia Campeã (CAX + Vol + 2 Andares + LFTB11) ativada no LIVE; anterior em PAPER; relatórios atualizados

- **Pesquisa validada:** Ver `research/solucao_gestao_risco_20261229/README.md` e `comparativo_10_anos.html`. Combinação `CAX` (SMA50) + volatilidade (`vol20` ativo 1,0%/d + mercado 1,2%/d, piso 30%) + diversificação (setor/corr60 < 0,70) + Freio em 2 Andares com Treino Virtual (-6% → 0,5x; -10% → pausa real com retomada progressiva pelo simulado) + caixa parado em `LFTB11`. Em 2021–2026 (BOVA11): +146,3% (CDI 85% líq.) / +169,1% (CDI 100% bruto), DD -11,6%, Placebo p97–p98 (>95%), 81/81 vizinhos acima do CDI, +118,8% sob estresse 2×/3×.
- **Produção LIVE (autorizado pelo usuário):** `tools/swing_mt5_bot.py` + `tools/swing_champion_engine.py` + `tools/mt5_broker.py` assumem o LIVE (`GenialSwingMT5_Scan_1720` às 18h15 e `GenialSwingMT5_Execute_1002` às 10h02). Teto operacional atualizado para **R$ 6.654,00** após aportes PIX de R$ 1.860,01 (29/12) e **R$ 3.798,23** (30/12 às 10h47), com quebra automática de lote padrão + fracionário (`split_b3_orders`) e contabilização por cotas em `tools/placar_carteira.py`. Ordens executadas: `7 LFTB11 @ 131,09` (`#443772244`) + `14 LFTB11 @ 131,19` (`#443953546`) + `29 LFTB11 @ 131,40` (`#444059809`). Custódia real atual: **50 `LFTB11`** (~98,7% em CDI) + caixa livre R$ 89,02; patrimônio ~R$ 6.658; total aportado R$ 6.654,15. GitHub `fernandoexco/MT5` sincronizado (`c4749d1`).
- **Estratégia anterior em PAPER paralelo:** `--strategy legacy` bloqueada para LIVE e agendada em PAPER isolado (`GenialSwingMT5_LegacyPaper_Scan_1816` às 18h16 e `GenialSwingMT5_LegacyPaper_Exec_1003` às 10h03; estado em `state/swing_mt5_legacy_paper.json`).
- **Relatórios automáticos e Placar ao Vivo:** Criados `tools/placar_carteira.py` (marco inicial `state/placar_inicio.json`, histórico `state/placar_historico.jsonl`) e `tools/ilustrar_champion_live.py` (gráfico padrão em 3 painéis com candles legendados, gatilhos/stop e placar em linhas sobrepostas: Nova LIVE vs. Legacy PAPER vs. CDI líq. vs. IBOV vs. IPCA). Todas as 9 tarefas agendadas T3 (10:15–17:15 + 18:30) atualizadas para o novo formato.
- **Migração para nova máquina (GitHub `fernandoexco/MT5`):** Repositório sincronizado em 29/12/2026 com `GUIA_MIGRACAO_NOVA_MAQUINA.md`, `.mcp.example.json`, `requirements.txt`, `README.md` atualizado, `tools/README_MT5_MCP.md` (incluindo T3 Code), `tools/setup_genial_swing_schedule.ps1` portável (4 tarefas + `-TerminalPath`) e snapshot limpo sem segredos em `config/migracao_estado/`.
- **Alinhamento operacional (30/12 12:45):** Confirmado com o usuário o funcionamento das 2 vagas independentes (~R$ 3.160/vaga na banca atual de R$ 6.658; entra já com 1 único sinal, trava de setor/correlação apenas para a 2ª vaga, sobra sempre em `LFTB11`). Projeção de saída do regime `X` (`BOVA11` R$ 165,91 vs `SMA50` R$ 170,73, `-2,91%`): ~4 pregões com alta de +0,5%/dia (07–08/01/2027) ou ~19 pregões de lado (fim de jan/2027). Líderes atuais no radar: `GGBR4`, `SUZB3`, `ABEV3`, `WEGE3`, `AMZO34`, `AAPL34`.
- **Pendências / Próximo passo:** Na nova máquina, seguir `GUIA_MIGRACAO_NOVA_MAQUINA.md` (clonar repo, instalar `requirements.txt`, logar MT5 Genial com Algo Trading `Ctrl+E` + Servidor MCP, rodar `setup_genial_swing_schedule.ps1 -Action InstallLive` e colar o prompt da Seção 4 no T3 Code para recriar os 9 relatórios automáticos). Desligar/remover tarefas desta máquina antiga antes de ligar LIVE na nova.

## 23/12/2026 | Comissão de risco no lugar da trava HWM

Ver research/comissao_risco_20261223/README.md. O objetivo do usuário com a comissão é ponderar risco e rentabilidade e evitar a paralisação do robô, não escolher ativos. Cinco IAs votaram o tamanho das compras em 146 retratos anônimos. A pausa máxima caiu de 1354 para 20 pregões na regra atual, mas um tamanho fixo de cerca de dois terços teve queda menor em 24/24 cenários e retorno maior em 20/24. Sem validação, sem mudança operacional. A combinação mais forte da semana segue sendo CAX com média de 50 (alta: Confirmação + Longa, lateral: atual, baixa: fora), que superou a regra atual nos quatro contextos, com fragilidades no README de regimes. Próximo passo sugerido é acompanhamento virtual, pendente de aprovação.

## 23/12/2026 | Comissão de agentes de IA, teste cego

Ver a seção final de research/swing_comissao_20261223/README.md. 120 casos anônimos. Nenhuma das duas comissões superou a média dos ativos do caso (mista -0,78 p.p., só Claude -0,47 p.p., ambas com IC incluindo zero). Mesmo modelo e mesma visão repetem 91% dos votos. Mudar a visão muda o voto. Usuário aceita comissão com agentes do mesmo motor e prefere os pagos (Claude, GPT, Antigravity). Não promover a cadeira de tendência com base nesta amostra. Sem mudança operacional.

## 23/12/2026 | Comissão de estratégias em simulação

Ver research/swing_comissao_20261223/README.md. Potes separados, voto no ativo e voto na estratégia do dia, 840 casos, nenhum aprovado e nenhuma comissão acima do CDI. Quatro potes reduziram a queda de cerca de 10% para 6% desde 2023, sem retorno suficiente. Mais votos não aumentaram o acerto. Agentes de IA só podem ser avaliados para frente, nunca votando no histórico. Sem mudança operacional.

## 23/12/2026 | Estratégias complementares em simulação

Ver research/swing_complementar_20261223/README.md. 69 configurações, 1.224 casos distintos e 2.400 janelas, sem aprovação. O PC antigo podia reutilizar saída intradiária em compra na mesma abertura e creditava CDI. O resultado publicado não foi reproduzido na base local atual. Não promover nem ajustar sobre as mesmas datas. Preservar dados e exigir evidência independente. Nenhuma mudança operacional.

## 22/12/2026 | Prevenção IFR2 em simulação

Ver research/ifr2_prevencao_20261222/README.md. Volatilidade reduziu incidência de queda de 10% de 255 para 32 em 480 janelas sobrepostas, mas vitórias contra CDI caíram de 154 para 107. Primeiras 14 quedas originais em nove datas. Reserva segregada reduziu risco sem superioridade financeira robusta. Não promover. Preservar controles e exigir dados independentes antes de nova conclusão. Sem alteração operacional.

## 22/12/2026 | Supervisor de retomada IFR2

Ver research/ifr2_supervisor_20261222/README.md. Sem implantação. Treino superou espera em 9/14 mas a mediana de calendários com exposição semelhante em 1/10. Gradual superou pausa em 11/14, recuperou pico em 1/14 e venceu limite fixo em 7/14. Distinguir comprar, ganhar da pausa e voltar ao pico. Aportes afetam lotes e trajetória. Nenhuma regra passou na triagem.

## 22/12/2026 | Retomada IFR2 em simulação

Ver research/ifr2_retomada_20261222/README.md. 320 cenários, 16 curvas originais reproduzidas. Piso e treino virtual encurtaram pausas, mas em nenhum dos 16 pares sem aporte aumentaram retorno sem piorar a queda. CAX ret60 IBOV com treino +24,14%, sob estresse −6,16%. Aportes por cotas. Sem implantação. Próxima hipótese é comparar o treino a uma espera simples com exposição semelhante.

## 22/12/2026 | Diagn?stico MCP local

Corrigidos caminhos locais do node_repl no Codex e aberto o MetaEditor da Genial. Testes diretos MCP confirmaram JavaScript e consulta de hor?rio. O terminal respondeu GenialInstitucional-PRD, diferente de GenialInvestimentos-PRD exigido pelo projeto. Preservada a valida??o. Retomar confirmando o servidor autorizado antes de qualquer a??o operacional.

## 22/12/2026 | Cronologia conferida nas curvas CAX com IBOV

Na versão ret60 o primeiro bloqueio em 23/08/2023 foi temporário. Em 29/08 voltou acima do limite. Após novas compras em setembro, vendeu NVDC34 em 18/09/2023 e passou 812 fechamentos em caixa. Na versão media, o caixa integral começou em 29/04/2026. Distinguir primeiro bloqueio e última saída em research/ifr2_regimes_20261221/resultados/IBOV_ret60_continuo_CAX_curve.csv.

## 21/12/2026 | Encerrado estudo de regimes, sem implantação

Ver research/ifr2_regimes_20261221/README.md. Nenhuma regra robusta nos 216 cenários. Combinação CAX desde 2023 com IBOV rendeu 63,70% pela média e 0,39% pelo retorno de 60 pregões devido a trajetórias de bloqueio distintas. Não escolher pelo melhor resultado retrospectivo. Preservar produção. Usuário prefere conclusão objetiva sem passo a passo.

## 21/12/2026 | Pontuação IFR2 estudada, sem implantação

Ver research/ifr2_pontuacao_20261221/README.md. Notas anuais por sete atributos, percentil de previsão, não probabilidade. IBOV 2025–18/12/26, 271 sinais, média de 0,31% acima ou igual a 50 e 0,68% abaixo. Priorização acumulou 42,21% desde 2025 e perdeu 6,86% desde 2023. Não inverter o filtro com a mesma amostra. Retomada sugerida — validar prospectivamente sem alterar produção.

## 21/12/2026 | Separação do ETF e do descarte de sinais

Ver research/ifr2_espera_20261221/README.md. Em 2025–18/12/26 com IBOV, descartar a primeira lista após estacionamento rendeu 59,79% sem ETF e 59,69% com ETF. Adiar os mesmos ativos sem ETF rendeu 32,13%. Desde 2023, descartar sem ETF caiu a 19,54% contra 61,68% da direta. Separar lucro contábil de efeito incremental e não presumir vantagem futura. Pesquisa isolada, sem mudança de produção.

## 21/12/2026 | Pesquisa LFTS11, sem implantação

Em research/ifr2_lfts_20261221/README.md, Confirma longa com ETF na trava retomou compras em 19/05/26. Retorno recente 36,80% vs 38,18% sem ETF. Aguardar D+2/D+1 na transição entre mercados desde o primeiro dia elegível mudou 28 entradas e produziu 59,69%, só R$ 53,05 diretamente do ETF. Não atribuir ganhos de seleção ao ETF. Confirmar poder de compra e tributação na Genial antes de tratar como executável. Sem alteração de produção.

## 21/12/2026 às 11h56 | Taxa Genial confirmada no app

Captura Saiba mais mostra 3% do CDI. Termo Saldo Remunerado 1.2 prevê adesão automática salvo opção contrária, estado efetivo incerto. Cláusulas 2.1 a 2.7 preveem mínimo R$ 100, início no segundo dia útil após depósito, taxa variável conforme plataforma, resgate automático mais antigos primeiro e tributos. Limite MT5 não garantido. No cenário isolado 29/04 a 18/12, R$ 1.381,76 a 3% das taxas diárias SGS 12 desde o primeiro dia renderiam R$ 3,49 brutos ou R$ 2,79 com IR de 20%, abaixo dos R$ 3,41 necessários. Não aplicar hipótese anterior de 100% CDI ao produto. Sem ativação.

### 21/12/2026 às 11h30 | Tela do Saldo Remunerado

Na captura do aplicativo o seletor aparece cinza à esquerda, sugerindo serviço desligado naquele instante. A descrição geral não confirma adesão nem taxa. Conferir Saiba mais e disponibilidade no limite Swing MT5 antes de atribuir juros reais. Nenhuma ativação realizada.

## 21/12/2026 | Saldo Remunerado Genial

FAQ oficial https://suporte.genialinvestimentos.com.br/hc/pt-br/articles/49832546168340 descreve resgate automático para investimentos. Mínimo de R$ 100 ao fim do dia útil, depósito rende a partir do 2º dia útil, crédito mensal líquido (artigos 49832464758036 e 49832532764052). O MT5 pode mostrar apenas resultado operacional e Portfolio.cash estima o caixa. Confirmar taxa, adesão, limite swing e reflexo no extrato antes de reconhecer juros no robô. Não presumir CDI integral diário. Nenhuma alteração operacional.

## 21/12/2026 | Estudo isolado de proteção IFR2

Confirma longa simulada ficou em caixa abaixo da trava sem juros. Foram 95 sinais em 66 datas sem orçamento. A progressiva voltou em 04/05 e perdeu R$ 40,15 frente à pausa até 18/12. A preventiva reduziu a pausa, mas falhou com ETF sob estresse. Comparar juros em condições iguais. Ver research/ifr2_protecao_20261221/README.md. Retomada sugerida — verificar o rendimento efetivo do caixa e a referência disponível na hora do cálculo. Sem implantação.

### 21/12/2026 | Conferência de Confirma longa

Pico simulado de R$ 1.539,07 em 11/02/26, trava em 28/04 e caixa de R$ 1.381,76 desde 29/04. Distinguir ganho acumulado de 38,18% de taxa anual e separar trava compartilhada de sensibilidade à referência. Ver research/ifr2_20261221/resultados/recente_ConfirmaLonga_curve.csv e anual.csv. Sem mudança operacional.

## 21/12/2026 | Pesquisa IFR2 isolada, sem alteração da operação

Ver research/ifr2_20261221/README.md. Nenhuma das cinco variantes passou nos critérios. Na janela 2025 a 18/12/26 a atual simulou +14,12% e queda máxima de 8,74%. Confirma curta teve +16,60% e queda de 9,92%. Confirma longa teve +38,18%, mas ficou 162 pregões em caixa e perdeu 9,29% com referência fixa no ETF. Retomada sugerida — verificar em simulação prospectiva a referência disponível no horário e o preço fracionário, sem mudar produção. Histórico anterior abaixo.

# Passagem de Bastão — Memória Unificada Multi-IA

Atualizado em 09/12/2026, às 08:05 (horário de Brasília).
Compatível com: **GPT / Codex, Claude, Grok, OpenCode, Antigravity, Gemini, GitHub Copilot, Cursor e qualquer agente autônomo**.

---

## AMZO34 em 21/12/2026, 10:31 BRT

O executor das 10:02 registrou zero ordens. MCP respondeu GenialInstitucional-PRD, divergente do servidor esperado em AGENTS.md. Historico consultado sem negocios em AMZO34 desde 23/11.

## Fechamento de 18/12/2026 para 21/12

Scan das 18:15:25 concluido. Manifesto validado em 19/12, com os 16 ativos de 18/12 e zero entradas ou saidas previstas para 21/12.

## Genial IFR2 em 18/12/2026, 16:24 BRT

O executor das 10:02 registrou zero ordens. O MCP confirmou zero ordens e negocios no dia e nenhuma posicao ou ordem aberta.

## Fechamento IFR2 de 10/12/2026 (19:36 BRT)

- Genial MT5: 16 D1 encerrados de 10/12 e zero candidatos pelos filtros. IBOV ainda datado de 09/12. BOVA11 foi o benchmark. Scan de 18:15:24 gerou manifesto valido para 11/12 com zero entradas e saidas. Historico da Genial sem ordens ou negocios em 10/12.
- Precos D1 de BOVA11 e SMAL11 mudaram entre o scan e a consulta posterior. O RS60 de SMAL11 passou de +0,21 p.p. para -0,17 p.p. O resultado de zero candidatos permaneceu.
- Preferencia reforcada: quando o usuario pedir os dados mais recentes e rejeitar o exemplo simulado, usar no segundo painel candles reais do ativo em foco, marcar apenas sinais ou execucoes confirmados e indicar o filtro que falta. AAPL34 fechou a R$ 98,85 contra SMA20 de R$ 100,65.


## Ilustracao da entrada IFR2 em 10/12/2026 (18:01 BRT)

- Genial MT5 via MCP: 16 ativos com D1 de 10/12, ETFs ainda em sessao e IBOV defasado em 09/12. BOVA11 foi a referencia da previa de RS60. Zero candidatos; o manifesto disponivel ainda tinha sessao de 09/12.
- Exemplo historico validado com IBOV: AAPL34 sinal 27/11, abertura 30/11 a R$ 99,37, gatilho SMA5 04/12 e abertura de saida 07/12 a R$ 98,70. Retorno bruto simulado -0,67%, sem custos e spread.


## Padr?o visual para ilustrar a compra IFR2 (10/12/2026)

- Usar a skill [b3-ilustrar-entrada-ifr2](../.agents/skills/b3-ilustrar-entrada-ifr2/SKILL.md) quando o usu?rio pedir para ilustrar onde o rob? entraria. Mostrar dois gr?ficos no chat: fotografia atual do universo com a zona de compra e caso hist?rico anotado com sinal, entrada e sa?da. A captura recortada est? dentro da skill.

## Checagem operacional de 10/12/2026 (17:47 BRT)

- MCPs terminal Genial e MetaEditor responderam em leitura. Genial sem posicoes nem ordens abertas. Automacoes existentes agendadas em LIVE para 18:15 (scan) e 10:02 (execute). Nenhuma regra ou tarefa foi alterada nesta checagem.
- A execucao das 10:02 retornou codigo 2 e foi bloqueada porque o manifesto do scan de 09/12 as 17:20 ainda valia para 09/12. O scan de hoje as 11:18 gerou manifesto valido para 10/12, com zero entradas e saidas. O ciclo de fechamento de 10/12 ainda nao havia rodado.
- Na Genial, o D1 de BOVA11 tinha barra de 10/12, e o ultimo D1 do IBOV era de 09/12.

## MCP Genial e MetaEditor nos cinco agentes (10/12/2026)

- MetaEditor recuperado com a chave vigente da aba Servidor MCP, sem rotacao. As portas locais 22346 (terminal) e 22345 (MetaEditor) estao ativas. `python tools/mt5mcp.py` valida os dois servidores em leitura.
- Codex leu a configuracao de projeto e as consultas feitas com esses cabecalhos passaram. Claude Code e OpenCode exibiram os dois conectados. Grok listou ferramentas dos dois com o projeto confiavel. Antigravity CLI listou ambos habilitados, e os cabecalhos de projeto e CLI passaram nas consultas diretas.
- Os agentes da maquina usam os escopos em tools/README_MT5_MCP.md. Sessoes ja abertas podem precisar recarregar a configuracao. As chaves ficam fora do Git.

## Conectividade MCP em 10/12/2026

- Terminal Genial em 127.0.0.1:22346. O cliente tools/mt5mcp.py funcionava via .mcp.json. O token da configuracao local do Codex estava divergente e retornava 401. Configuracao local sincronizada e validada com initialize HTTP 200, get_trading_account_info (GenialInvestimentos-PRD) e get_chart_history (BOVA11 de 10/12). A sessao do Codex iniciada antes da correcao ainda precisa recarregar o MCP.
- MetaEditor iniciado em segundo plano para teste. Escutou em 22345, mas as credenciais dos dois clientes retornaram 401. Acesso do MetaEditor continua pendente de credencial valida.

## Checagem intradiaria de 10/12/2026 (17:20 BRT)

- Genial MT5 (MCP): zero posicoes, ordens abertas e negocios registrados no dia. O ultimo manifesto foi gerado as 11:18 com candles de 09/12 e sem entradas.
- O scan de 10/12 estava agendado para 18:15 BRT. O resultado ainda estava pendente. Calendario local: fim regular/call das acoes as 18:00 e dos ETFs de renda variavel as 18:15.
- Na previa, BOVA11 R$ 162,99 (-1,74%), SMAL11 R$ 98,01 (-2,66%). O IBOV do MT5 seguia em 09/12. Checagem indicativa dos 16 ativos com benchmark BOVA11 resultou em zero candidatos; repetir com candles encerrados para avaliar sinais.
- Na atualizacao das 17:21, a ilustracao cobriu os 16 ativos. Nenhum atendia aos tres filtros intradiarios. Em ABEV3, mantendo o historico e o BOVA11 da coleta, o IFR2 chegaria a 25 em R$ 15,94 e o cruzamento da SMA20 exigiria mais de R$ 16,0168. A sobreposicao precisaria surgir em outro pregao.

## 1. Estado Consolidado da Conta (Clear 1001361102)

- **Saldo Líquido Preservado:** **R$ 498,95** (100% líquido em conta, zero alavancagem).
- **Posições Reais em Aberto / Ordens Pendentes:** **0** (risco de zeragem compulsória **ZERO**).
- **Automações Agendadas (T3 Code e Windows Task Scheduler):** **NENHUMA INSTALADA/ATIVA** (verificado via `tools/setup_smart_trader_schedule.ps1 -Action Status`; mantido em modo seguro até liberação das chaves REST).
- **Provisionamento Smart Trader API (`devs.clear.com.br`):** **LIBERADO**. Doc oficial conferida em 08/12/2026 — ver seção 2d. Chaves (`API_KEY`, `API_SECRET`, RSA) **ainda não geradas** no portal.

---

## 2. Entregas Concluídas e Validadas Nesta Sessão

1. **Conector REST/OpenAPI Oficial ([`tools/clear_smart_trader_client.py`](file:///Y:/Claude/MCP_MT5/tools/clear_smart_trader_client.py)):**
   - Autenticação OAuth2/JWT (`POST /oauth/token`) com renovação preventiva e *refresh* em `HTTP 401`.
   - Endpoints completos: saldo (`GET /v1/accounts/balance`), custódia (`GET /v1/accounts/positions`), livro/candles (`GET /v1/marketdata/...`) e ordens (`POST/GET/DELETE /v1/orders`).
   - Roteamento automático para fracionário B3 (`1..99` ações ON/PN &rarr; sufixo `F`; BDRs/ETFs unitários nativos), bloqueio estrito de `DAY_TRADE` (`modality="SWING_TRADE"`), dupla trava para `LIVE` (`--live` + `CLEAR_LIVE_AUTHORIZED=1`) e ledger transacional SQLite com bloqueio `UNKNOWN` pós-timeout.
   - Suíte automatizada [`tools/test_clear_smart_trader.py`](file:///Y:/Claude/MCP_MT5/tools/test_clear_smart_trader.py): **7/7 testes aprovados (`OK`)**.
2. **Motor Quantitativo e Validação Multi-Horizonte via MT5 MCP ([`tools/swing_smart_trader_engine.py`](file:///Y:/Claude/MCP_MT5/tools/swing_smart_trader_engine.py) & [`tools/sync_mt5_mcp_swing.py`](file:///Y:/Claude/MCP_MT5/tools/sync_mt5_mcp_swing.py)):**
   - Base sincronizada via MT5 MCP com `1.247–1.248` barras `D1` encerradas até `25/11/2026` + séries BCB (`CDI SGS 12` e `IPCA SGS 433`).
   - Estratégia campeã homologada (**`CORE_HIBRIDO_500`**): **+38,82% líquido de IR em 1A** (`R$ 692,64`, `DD -4,67%`, CI95 `[+R$ 0,79 ; +R$ 4,32]`), **+48,58% em 2A**, **+70,10% em 3A** e **+92,14% em 5A** (`R$ 958,69`, superando CDI Bruto `+82,28%`, CDI Líq. `+69,94%`, IBOV `+63,06%` e IPCA `+28,53%`). Alternativa 100% isenta de DARF: **`FRACIONARIO_B3`** (`+31,59%` em 1A, `PF 4,02`, `DD -3,81%`).
   - Especificação salva em [`reports/ESTRATEGIA_SWING_SMART_TRADER_500.md`](file:///Y:/Claude/MCP_MT5/reports/ESTRATEGIA_SWING_SMART_TRADER_500.md), painel comparativo em [`reports/smart_trader_500_comparativo.html`](file:///Y:/Claude/MCP_MT5/reports/smart_trader_500_comparativo.html) e skill universal criada em [`.agents/skills/clear-smart-trader-swing/SKILL.md`](file:///Y:/Claude/MCP_MT5/.agents/skills/clear-smart-trader-swing/SKILL.md).
3. **Sinal Atual em Simulação (`PAPER` — Fechamento D1 de `25/11/2026`):**
   - Manifesto [`state/swing_manifest.json`](file:///Y:/Claude/MCP_MT5/state/swing_manifest.json): **`14 ABEV3F`** (`Close R$ 15,81 > SMA20 R$ 15,57`, `IFR2 = 22,4`, `RS60 = +9,39%`, ~R$ 221,59, isento de IRPF); `WEGE3` e `AMZO34` vetados por perda da `SMA(20)`.

---

## 2b. Frente Day Trade no MT5 (WIN, R$ 500) — encerrada com veredito negativo

- **Resultado:** 5 setups do acervo (ORB15, Ponto Contínuo M5/M15, Gap 50%, IFR2 M5), com regras fixas e sem otimização, testados em Python (885 pregões M5) e no **Strategy Tester do MT5 via MCP** (20 simulações, M1 OHLC). **Nenhum teve vantagem consistente.** Com R$ 500 e 1 contrato, todos ficaram sem margem entre 06 e 07/2023. Com a regra de 3%, quase nenhum trade cabe. CDB 100% CDI (R$ 771) e IBOV (R$ 764) superaram todos no período.
- **Entregas:** [`tools/daytrade_win.py`](file:///Y:/Claude/MCP_MT5/tools/daytrade_win.py) (`fetch`/`backtest`/`m1check`/`paper`/`guard`; envio real de entradas bloqueado), [`tools/test_daytrade_win.py`](file:///Y:/Claude/MCP_MT5/tools/test_daytrade_win.py) 12/12 OK, EA [`B3DayTrade_WIN.mq5`](file:///Y:/Claude/MCP_MT5/MQL5/Experts/B3DayTrade/B3DayTrade_WIN.mq5) (só roda no Tester; zeragem às 16:25 confirmada no diário), [`tools/mt5_tester_daytrade.py`](file:///Y:/Claude/MCP_MT5/tools/mt5_tester_daytrade.py), relatório [`reports/daytrade/RELATORIO_DAYTRADE_WIN.md`](file:///Y:/Claude/MCP_MT5/reports/daytrade/RELATORIO_DAYTRADE_WIN.md) e gráficos [`reports/daytrade/comparativo_daytrade.html`](file:///Y:/Claude/MCP_MT5/reports/daytrade/comparativo_daytrade.html) (gerador `tools/build_daytrade_chart.py`).
- **Terminal:** MT5 reiniciado às ~15:00 com autorização (0 posições/ordens antes e depois; saldo R$ 498,95). MetaEditor deixado aberto. Token do MCP do MetaEditor no `.mcp.json` está **inválido (HTTP 401)**.
- **Não commitado.**

---

## 2c. Frente Acervo Day Trade (28/11/2026) & Estratégia Própria `WIN_EXH_PRO`

- **Acervo Lido (18 documentos novos de 28/11/2026):** Extraídos e catalogados setups de Palex, Haro Chagas, Oliver Velez, Ariane Campolim, Stormer, Andrew Aziz, Al Brooks, Silvio Toledo (ST 1.3), Rafael Campos (Zero Loss), Debastiani, Homma, Murphy, Mark Douglas, Ismael Jr., Nelogica e Trader Brasil.
- **Screening (99.000 barras M5, `WIN$N` e `WDO$N`):** `WDO$N` inviável (17/17 negativas). Em `WIN$N`, **`ExtRev_Aziz_M5`** destacou-se (`PF 1,63`, `+R$ 1.102,50`, M1 `PF 3,84`).
- **Estratégia Própria (`WIN_EXH_PRO`):** EA [`B3DayTrade_WIN_ExhPro.mq5`](file:///Y:/Claude/MCP_MT5/MQL5/Experts/B3DayTrade/B3DayTrade_WIN_ExhPro.mq5) (somente Tester, zeragem 16:25) validado no MT5 Strategy Tester via MCP (`m1 ohlc`): Edge Full `72 trd, PF 1,59 (+R$ 859,00 ajustado)`, OOS R$ 500 `25 trd, PF 2,16 (+R$ 676,50 ajustado, DD 29,5%)`, Janela M1 `10 trd, PF 3,97 (+R$ 629,00 ajustado)`.
- **Pacote Operacional (`30/11/2026+`):** EA [`B3DayTrade_WIN_ExhPro_Live.mq5`](file:///Y:/Claude/MCP_MT5/MQL5/Experts/B3DayTrade/B3DayTrade_WIN_ExhPro_Live.mq5) (compilado `0 errors`, padrão seguro `InpPaperOnly=true` + `InpAllowLive=false`), runner/auditor [`tools/run_exhpro_daytrade.py`](file:///Y:/Claude/MCP_MT5/tools/run_exhpro_daytrade.py), testes [`tools/test_exhpro_daytrade.py`](file:///Y:/Claude/MCP_MT5/tools/test_exhpro_daytrade.py) (`3/3 OK`) e checklist [`reports/daytrade/PLANO_OPERACIONAL_WIN_EXHPRO.md`](file:///Y:/Claude/MCP_MT5/reports/daytrade/PLANO_OPERACIONAL_WIN_EXHPRO.md). Contrato vigente: **`WINZ26`** (venc. `16/12/2026`, depois `WING27`). Todas as 4 permissões MT5 ativas.

---

## 2d. Smart Trader API Liberada e Especificada (08/12/2026)

- **Documentação oficial lida na íntegra** (`devs.clear.com.br`, conteúdo servido por `cdn.xpi.com.br/rv-openapi-doc-clear/*.json` — o site devolve 403 a fetch server-side).
- **⚠️ Restrição Crítica:** `Module` aceita **somente `DayTrade`** na Clear. *"A Smart Trader API inicialmente está disponível somente para Day Trade na marca Clear."* Ou seja, **não existe canal REST para Swing Trade** — MT5 e Smart Trader API estão ambos restritos a Day Trade.
- **Cliente oficial implementado:** [`tools/smart_trader_api.py`](file:///Y:/Claude/MCP_MT5/tools/smart_trader_api.py) — auth `POST api-parceiros.xpi.com.br/variableincome-openapi-auth/v1/auth`, assinatura RSA-SHA256/PKCS1v15 do corpo em `BODY_SIGNATURE`, ambientes simulador/produção, custódia, garantia, market data (`details/quote/book/aggregate-book`), ordens (`send/replace` × `market/limited/stop-limit`, `cancel`, `orders`, `orders/history`), rotas de setup do simulador, ledger SQLite (sem `clientOrderId` na API) e reconciliação pós-timeout.
- **Guardas embutidas:** módulo só `DayTrade`; boleta BOV ≤ 500 e ≤ 10 ordens/dia totais; BMF ≤ 5 contratos e 10 ordens/dia por ativo; dupla trava `--live` + `CLEAR_LIVE_AUTHORIZED=1` para produção; bloqueio de novas compras enquanto houver ordem `UNKNOWN`.
- **Testes:** [`tools/test_smart_trader_api.py`](file:///Y:/Claude/MCP_MT5/tools/test_smart_trader_api.py) — **18/18 OK** (assinatura verificada com a chave pública, limites, 401 com refresh, reconciliação, falha de rede).
- **Chaves:** ✅ **homologadas**. `state/secrets/portal_private.pem` (par gerado pelo portal, RSA 2048) + `api_key`/`api_secret` em `state/secrets/clear_smart_trader.json` (`environment: "production"`). A chave pública do par local (`clear_smart_trader_public.pem`) **não** é a cadastrada — não usar.
- **Homologação em produção (08/12/2026):** auth `200`, custódia `[]`, ordens `[]`, garantia `DayTrade R$ 498,64` / `SwingTrade R$ 0,12`, cotações em tempo real (`PETR4 40,53`, `WINZ26 168.025`). `POST` assinado passa da barreira de assinatura e chega à validação de negócio → **canal operacional**.
- **Armadilha corrigida:** `POST /v1/orders/cancel` recebe o id em **query string** (`?id=`), não no corpo como a doc mostra.
- **Conectividade comprovada:** `POST /v1/auth` com credencial falsa → `401` (gateway vivo); simulador e produção alcançáveis.
- **Resposta oficial da Clear (08/12/2026, 13:50):** o atendimento confirmou que a API está autorizada a enviar ordens **apenas no módulo DayTrade** e que o `SwingTrade` em `/v1/collateral` é só consulta de garantia, não permissão operacional. Não confirmou se é possível habilitar SwingTrade para a API_KEY `e252…`, nem qual plataforma oficial automatiza posições multi-dia (Clear Pro / Web Pit / Profit). **Encaminhado ao protocolo `23253298`** para analisar a divergência com endpoints, ambientes e erro.

---

## 2e. Migração Concluída para Genial Investimentos — MT5 Swing Trade (09/12/2026)

- **Terminal Único Ativo (`Z:\MT5\Genial`):**
  - **Genial Investimentos MetaTrader 5** (build `6380`) instalado em **`Z:\MT5\Genial\terminal64.exe`** com dados em **`Z:\MT5\Genial_Data`** (via junção `mklink /J` — zero crescimento no `C:\` ou `Y:\`).
  - Conectado ao servidor **`GenialInvestimentos-PRD`** (`Netting`, `BRL`, `leverage=1`), saldo atual **`R$ 0,00`**, `0` posições, `0` ordens.
  - **4/4 permissões liberadas:** `account.trade_allowed=True`, `account.trade_expert=True`, `terminal.trade_allowed=True`, `tradeapi_disabled=False`.
  - **IPC nativo + MCP HTTP (`127.0.0.1:22346`):** ambos conectados à Genial (mesma chave do `.mcp.json`). EAs `B3DayTrade` e `B3Swing` copiados para o terminal da Genial.
  - **606 símbolos fracionários (`*F`) disponíveis** com `volume_min=1.0`, `trade_mode=4` (Full) — destravando o universo campeão **`CORE_HIBRIDO_500`** (+38,82% líq. IR em 1A, ações `*F` isentas de IR < R$ 20k/mês).
- **Robô Swing Atualizado e Validado (`PAPER`):**
  - [`tools/mt5_broker.py`](file:///Y:/Claude/MCP_MT5/tools/mt5_broker.py): `DEFAULT_TERMINAL = r"Z:\MT5\Genial\terminal64.exe"`.
  - [`tools/swing_mt5_bot.py`](file:///Y:/Claude/MCP_MT5/tools/swing_mt5_bot.py): universo **`CORE_HIBRIDO_500`** (16 ativos + `IBOV`) com roteamento automático de lotes `< 100` de ações B3 para `*F` (`execution_symbol`).
  - [`tools/test_swing_mt5_bot.py`](file:///Y:/Claude/MCP_MT5/tools/test_swing_mt5_bot.py): **9/9 testes OK**; `python tools/swing_mt5_bot.py scan` validado ao vivo contra `GenialInvestimentos-PRD` (`PAPER`).
- **Clear MT5 Desinstalado e Limpo:**
  - `C:\Program Files\Clear Investimentos MT5 Terminal` removido, `Z:\MT5\Clear_Data` e junção removidos, e tarefa agendada **`Clear MT5 - continuidade`** (que piscava PowerShell na tela) removida permanentemente. Saldo remanescente na conta Clear (`R$ 498,95` / Smart Trader API Day Trade) segue intacto e sem automações ativas.

---

## 3. Pendências Reais e Próximos Passos

1. **Validação comercial rápida na Genial (antes de transferir saldo e ligar `--live`):**
   - Confirmar no chat da Genial: (a) se o **MetaTrader Swing Trade** tem corretagem R$ 0,00 em ações fracionárias (`*F`), BDRs e ETFs (e se exige RLP ativo); (b) se o saldo em conta corrente já serve direto para compras à vista no MT5 Swing Trade ou se precisa alocar no *Limite Fácil / Trader Cockpit*.
2. **Transferir a banca (~R$ 500) da Clear para a Genial** e validar 1 ciclo completo (`scan` às 17:20 → `execute` às 10:02) em `PAPER` e depois, com autorização explícita (`--live` + `CLEAR_LIVE_AUTHORIZED=1`), em produção.
3. **Agendamento silencioso (opcional, após validação):** configurar agendamento sem janela visível (`pythonw.exe`, nunca `powershell.exe` piscando) para rodar `scan` (17:20) e `execute` (10:02).
4. **Frase de retomada recomendada para qualquer IA:**
   > *"Leia `memory/bastao.md` e `memory/aprendizados.md`. O MT5 Swing Trade da Genial (`Z:\MT5\Genial`, servidor `GenialInvestimentos-PRD`) já está ativo com `CORE_HIBRIDO_500` e 606 símbolos `*F`. Verifique o saldo atual via `python tools/swing_mt5_bot.py status`, rode `python tools/swing_mt5_bot.py scan` em modo PAPER e aguarde minha autorização antes de qualquer envio real."*
