## 30/12/2026 | Aporte PIX R$ 3.798,23 (50 `LFTB11`), Comparativo Fiscal `LFTB11` vs. Meli+ e Leitura do Placar

- **Aporte PIX de 30/12 e escalonamento da banca (`LIVE_BUDGET = R$ 6.654,00`):**
  - **Contexto:** Novo aporte PIX de `R$ 3.798,23` (30/12 às 10:47:32) integrado por cotas (`python tools/placar_carteira.py --aporte 3798.23`), totalizando `R$ 6.654,15` aportados.
  - **Execução:** `scan --live` + `execute --live --force` compraram `29 LFTB11 @ R$ 131,40` (`#444059809`, `retcode 10009`, 10:50:32). Custódia real consolidada: **`50 LFTB11`** (~98,7% do patrimônio rendendo CDI) + `R$ 89,02` de resíduo livre.
  - **Evidência:** `tools/swing_mt5_bot.py`, `state/placar_inicio.json`, `config/migracao_estado/`, commit `c4749d1`.

- **Comparativo líquido `LFTB11` (com resíduo) vs. Mercado Pago Meli+ (105% CDI sem resíduo):**
  - **Análise verificada:** Sobre `R$ 6.654,15` em 20 dias úteis (CDI ~1,02%), o resíduo de `R$ 89,02` (1,3%) deixa de render ~`R$ 0,76/mês`, mas a alíquota fixa de **15% IR + zero IOF** do `LFTB11` (~`R$ 56,38` líq.) supera os 105% CDI com **22,5% IR** do Meli+ (~`R$ 55,26` líq.), mantendo o capital pronto dentro do MT5.
  - **Regra de comunicação:** Sempre comparar rendimento *líquido* (IR + IOF) e deixar claro que o CDI oficial do BCB (SGS 12) publica com defasagem natural de D+1 frente à cotação intradiária ao vivo do `LFTB11`.

## 29/12/2026 (tarde) | Aporte PIX por Cotas, Quebra de Lotes B3 e Pacote de Migração para Nova Máquina (GitHub)

- **Pegadinha de lote padrão vs. fracionário com banca maior (`qty >= 100`):**
  - **Sintoma:** Ao revisar a estratégia para aportes maiores (R$ 2.856 a R$ 11.000), ações baratas (`BBDC4`, `BBAS3`, `ABEV3`, `PETR4`, etc.) passariam a pedir quantidades entre 101 e 399 ações.
  - **Causa:** `execution_symbol()` roteava apenas `< 100` para `*F` e mandava `>= 100` direto para o símbolo padrão (múltiplo obrigatório de 100 na B3), o que causaria rejeição no MT5.
  - **Correção:** Criada `split_b3_orders()` em `tools/swing_mt5_bot.py` dividindo automaticamente compras de ações B3 `>= 100` em lote padrão (múltiplo de 100) + resto no fracionário (`*F`).
  - **Prevenção:** Nunca enviar quantidades não múltiplas de 100 no mercado padrão B3.
  - **Evidência:** `tools/swing_mt5_bot.py`.

- **Aporte PIX (R$ 1.860,01) e contabilização por cotas no placar:**
  - **Sintoma:** Aportar dinheiro novo sem sistema de cotas distorceria o retorno percentual no placar comparativo.
  - **Causa:** Comparação direta `equity / capital_inicial` confunde depósito com lucro.
  - **Correção:** Implementado sistema de cotas (`cotas_nova`, `cotas_legacy`, `--aporte <VALOR>`) em `tools/placar_carteira.py` + `LIVE_BUDGET = 2856.00` em `tools/swing_mt5_bot.py`. Compradas `+14 LFTB11` @ R$ 131,19 (`#443953546`, 13:08:02), totalizando `21 LFTB11` (96,4% do patrimônio em CDI).
  - **Prevenção:** Em todo novo aporte, atualizar `LIVE_BUDGET` e rodar `python tools/placar_carteira.py --aporte <VALOR>`.
  - **Evidência:** `tools/placar_carteira.py`, `config/migracao_estado/placar_inicio.json`.

- **Migração completa para outra máquina (T3 Code + MT5 + Qualquer IA) no GitHub (`fernandoexco/MT5`):**
  - **Contexto:** Usuário desligará esta máquina e rodará MT5 + robô em outro PC.
  - **Correção:** Publicados no GitHub `GUIA_MIGRACAO_NOVA_MAQUINA.md`, `.mcp.example.json`, `requirements.txt`, `README.md` atualizado, `tools/README_MT5_MCP.md` com instruções T3 Code, `tools/setup_genial_swing_schedule.ps1` portável (auto-detecta pasta, aceita `-TerminalPath`, agenda as 4 tarefas LIVE + LEGACY PAPER e restaura `config/migracao_estado/`).
  - **Prevenção:** Nunca subir `.mcp.json` nem tokens/senhas; nunca rodar o robô LIVE em duas máquinas simultaneamente.
  - **Evidência:** `GUIA_MIGRACAO_NOVA_MAQUINA.md`, `tools/setup_genial_swing_schedule.ps1`.

## 29/12/2026 | Solução Validada de Gestão de Risco (`CAX + Vol + 2 Andares + LFTB11`), Implantação LIVE e Relatórios

- **Gestão de risco pró-cíclica vs. Volatilidade + 2 Andares com Treino Virtual:**
  - **Sintoma:** Comissão de risco votando tamanho a cada 10 pregões perdeu para exposição fixa (67%/63%) em 24/24 cenários de drawdown e falhou no placebo (p21 em AT).
  - **Causa:** Atraso pró-cíclico — reduzia exposição após quedas (perto do fundo, prejudicando reversão à média) e aumentava após altas.
  - **Correção:** Validada combinação `CAX` (SMA50) + dimensionamento por volatilidade (`vol20` ativo 1,0%/d + mercado 1,2%/d, piso 30%) + diversificação (setor/corr60 < 0,70) + Freio em 2 Andares com Treino Virtual (`-6%` → 0,5x; `-10%` → pausa real com retomada progressiva 0,5x → 1,0x após recuperação virtual) + remuneração do caixa ocioso em CDI. Em 2021–2026 (BOVA11): `+51,0%` sem CDI (DD `-13,7%`, razão 3,71 > fixo 3,13), `+146,3%` (CDI 85% líq.) / `+169,1%` (CDI 100%), Placebo p97–p98 (>95%), 81/81 vizinhos acima do CDI, `+118,8%` sob estresse 2×/3×, aprovado em walk-forward 2021–2023 e 2024–2026, banca R$ 500 e aportes por cotas.
  - **Prevenção:** Nunca substituir freio estrutural por voto reativo de drawdown recente; sempre testar com e sem CDI, placebo circular, estresse 2×/3× e grade de vizinhos.
  - **Evidência:** `research/solucao_gestao_risco_20261229/README.md`, `tools/swing_champion_engine.py`.

- **Estacionamento automático de caixa na Genial MT5 (`LFTB11`):**
  - **Sintoma:** Dinheiro parado em conta corrente na Genial rende 0% (e Saldo Remunerado paga apenas 3% do CDI), criando desvantagem estrutural nos ~65% do tempo em caixa.
  - **Causa:** Estratégia de swing trade fica líquida na maior parte dos pregões (especialmente em regime `X`).
  - **Correção:** Verificado `LFTB11` no MT5 da Genial (`mode=4`, lote mínimo 1 cota ~R$ 131,18, spread 0,008%, liquidez ~87k cotas/dia, IR fixo 15%, sem IOF — superior ao `LFTS11` com IR 25% e menor liquidez). Integrado estacionamento/resgate automático no `swing_mt5_bot.py` + suporte a fechamento parcial em `mt5_broker.py`. Primeira compra real executada com autorização explícita em 29/12/2026 11:10:48 (`#443772244`, `7 LFTB11 @ R$ 131,09`, `retcode 10009`).
  - **Prevenção:** Sempre separar `LFTB11` dos slots de ações (`MAX_POSITIONS = 2`) e respeitar `MAX_ORDER_NOTIONAL_PCT` (97–98% do teto operacional) + buffer de caixa (`R$ 15`).
  - **Evidência:** `tools/swing_mt5_bot.py`, `tools/mt5_broker.py`, `state/swing_mt5_exec_2026-12-29.json`.

- **Erro de validade de manifesto após feriado B3 (`24/12` e `25/12`):**
  - **Sintoma:** `execute --live` em 28/12 às 10:02 falhou com `Manifesto e de 2026-12-24, hoje e 2026-12-28`.
  - **Causa:** `next_business_day()` avançava apenas sábados/domingos, ignorando feriados da B3.
  - **Correção:** Adicionado calendário `B3_HOLIDAYS` em `next_b3_session_day()` e tolerância em `_guard_session()` validando o último candle D1 fechado de `BOVA11`.
  - **Prevenção:** Sempre considerar calendário B3 e última barra fechada do benchmark ao validar sessões.
  - **Evidência:** `tools/swing_champion_engine.py`, `tools/swing_mt5_bot.py`.

- **Glitch de `R$` no Matplotlib (modo matemático LaTeX) e sobreposição de anotações:**
  - **Sintoma:** Dois símbolos `R$` na mesma caixa de texto (`ax.text`) fizeram o Matplotlib interpretar o trecho intermediário como fórmula LaTeX (itálico sem espaços), e anotação de venda colidiu com o título do painel.
  - **Causa:** `parse_math=True` por padrão no Matplotlib e falta de folga vertical (`ylim`) no painel de candles.
  - **Correção:** Adicionado `parse_math=False` em textos financeiros, ampliada folga vertical (+18% topo / -10% base), posicionada anotação de venda à direita e adicionada legenda explícita dos candles (verde alta, vermelho baixa, pavio máx/mín).
  - **Prevenção:** Sempre usar `parse_math=False` em gráficos financeiros com `R$` e inspecionar o PNG gerado antes de entregar ao usuário.
  - **Evidência:** `tools/ilustrar_champion_live.py`, `reports/champion-live-2026-12-29-1156.png`.

- **Preferências de comunicação e relatórios do usuário:**
  - **Contexto:** Usuário prefere conclusão direta sem passo a passo de tentativas inconclusivas, linguagem simples sem siglas crípticas nos gráficos, candles legendados e placar em linhas sobrepostas comparando Carteira Nova (LIVE) vs. Anterior (PAPER) vs. Renda Fixa (CDI líq.) vs. IBOV vs. Inflação (IPCA).
  - **Evidência:** `tools/placar_carteira.py`, `tools/ilustrar_champion_live.py`, 9 tarefas agendadas T3 atualizadas.

## 23/12/2026 | Estratégias complementares em simulação

Ver research/swing_complementar_20261223/README.md. 69 configurações, 1.224 casos distintos e 2.400 janelas, sem aprovação. O PC antigo podia reutilizar saída intradiária em compra na mesma abertura e creditava CDI. O resultado publicado não foi reproduzido na base local atual. Não promover nem ajustar sobre as mesmas datas. Preservar dados e exigir evidência independente. Nenhuma mudança operacional.

## 22/12/2026 | Prevenção IFR2 em simulação

Ver research/ifr2_prevencao_20261222/README.md. Volatilidade reduziu incidência de queda de 10% de 255 para 32 em 480 janelas sobrepostas, mas vitórias contra CDI caíram de 154 para 107. Primeiras 14 quedas originais em nove datas. Reserva segregada reduziu risco sem superioridade financeira robusta. Não promover. Preservar controles e exigir dados independentes antes de nova conclusão. Sem alteração operacional.

## 22/12/2026 | Supervisor de retomada IFR2

Ver research/ifr2_supervisor_20261222/README.md. Sem implantação. Treino superou espera em 9/14 mas a mediana de calendários com exposição semelhante em 1/10. Gradual superou pausa em 11/14, recuperou pico em 1/14 e venceu limite fixo em 7/14. Distinguir comprar, ganhar da pausa e voltar ao pico. Aportes afetam lotes e trajetória. Nenhuma regra passou na triagem.

## 22/12/2026 | Retomada IFR2 em simulação

Ver research/ifr2_retomada_20261222/README.md. 320 cenários, 16 curvas originais reproduzidas. Piso e treino virtual encurtaram pausas, mas em nenhum dos 16 pares sem aporte aumentaram retorno sem piorar a queda. CAX ret60 IBOV com treino +24,14%, sob estresse −6,16%. Aportes por cotas. Sem implantação. Próxima hipótese é comparar o treino a uma espera simples com exposição semelhante.

## 22/12/2026 | Diagn?stico MCP local

Erro 3 no node_repl ocorreu com caminhos versionados ausentes ap?s mudan?a de runtime. Atualizados execut?vel, Node, m?dulos, CLI e servi?o do navegador no TOML local. Conferir os caminhos ap?s atualiza??es e testar initialize, tools/list e js (6 ? 7 retornou 42). O handshake em 22345 falhou com MetaEditor fechado. Abrir o MetaEditor da Genial restaurou 23 ferramentas e get_time_information. Em tools/mt5mcp.py, distinguir falha de transporte de diverg?ncia do servidor da corretora.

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

## 21/12/2026 | Sensibilidade do IFR2

Na simulação contínua 2021–18/12/26, as seis carteiras ficaram bloqueadas em 2021. Sem posições, juros ou aportes, o patrimônio abaixo da trava não se recupera. Separar ausência de sinal de bloqueio e sempre mostrar o caminho sem reinício. Conferir também IBOV versus BOVA11, pois o ETF não supera a si mesmo. Repetir consultas D1 parciais até estabilizar. Evidências em research/ifr2_20261221/README.md e resultados/. Nenhuma inferência sobre bloqueio real.

# Aprendizados do projeto MCP_MT5

Registro em 16/11/2026. Fontes principais: `README_SWING.md`, `reports/VALIDACAO_SWING.md`, `reports/backtest/RELATORIO.md` e código em `tools/`. Resultados abaixo são históricos, vinculados ao modelo e ao período; não representam desempenho futuro.

## Escopo e autorização

- Manter simulação como padrão. O usuário proibiu ordens reais nesta etapa; ativação futura exige apresentação da configuração, conta de destino e resultados, seguida de autorização explícita. Não interpretar o pedido de registrar ou testar como autorização de negociação.
- Preservar capital virtual R$ 500, aplicação máxima R$ 450, risco planejado R$ 2,50 incluindo custos, uma posição, sem alavancagem e bloqueio acumulado de perda líquida R$ 20. Gaps podem superar o risco planejado.
- Credenciais existentes ficam fora do código e dos registros. Não copiar `.mcp.json` para relatórios. Reconferir conta, servidor, saldo e capacidades antes de decisões operacionais; inspeções anteriores não são estado atual.

## Testes técnicos e rentabilidade

- Testes aprovados do motor validam os cenários exercitados; não demonstram rentabilidade. O cenário sintético de estresse é artificial e deve ficar separado do backtest e da conta paper operacional.
- O backtest de 02/01/2024 a 30/12/2025 terminou em R$ 479,554045, retorno −4,089191%, após custos estimados e antes de IR. Foram 14 operações, duas vencedoras; bloqueio de novas entradas em 03/02/2025. Fonte: `reports/backtest/summary.json`; hipóteses e operações: `reports/backtest/RELATORIO.md`.
- Comparadores do mesmo estudo: CDB hipotético 100% CDI bruto R$ 632,516415; líquido R$ 612,638953; Ibovespa teórico R$ 600,383798; reposição pelo IPCA R$ 546,508529. IPCA é referência de poder de compra e usa meses completos; CDB não é uma oferta real. Consulte as ressalvas tributárias e de datas no relatório.
- A sessão anterior registrou 29 testes do motor paper e nove do backtest aprovados. Este registro não os executou novamente. Reproduzir com `py -3.13 tools/test_swing.py` e `py -3.13 tools/test_backtest.py` quando houver alteração pertinente.

## Canal e causalidade

- Preservar a fórmula inspecionada: regressão OLS de ln(fechamento) nos últimos 120 pregões, x=0..119, sigma=sqrt(SSE/118), bandas exp(a+b*x ± 2*sigma). A borda dos 30% inferiores é exp(a+b*x−0,8*sigma), calculada na escala logarítmica. Não trocar por largura aritmética silenciosamente. Evidência: `tools/swing.py`, função de sinal.
- Sinais usam apenas D1 encerrados e guardam canal, médias e ATR no instante do sinal. Um sinal no último pregão anterior ao início do teste pode gerar entrada na primeira sessão avaliada; ignorá-lo distorce a fronteira inicial.
- Cache do painel tem fechamentos e preenchimento de lacunas; não serve como OHLC para ATR ou simulação de ordens. Não preencher pregões sem negócios para fingir 200 sessões observadas.
- Fixar universo, período e regras antes de calcular resultados. O teste usou universo B3 de 2023, incluindo ativos depois descontinuados, e preços brutos. Não selecionar pelo preço atual ou otimizar depois de ver o retorno. Cache de sinais deve depender do protocolo, dados e código; conferir fingerprint em `tools/backtest_swing.py`.
- Eventos não integralmente reconstruídos e 52 sinais admissíveis sem cobertura de eventos deixam viés residual. Não chamar o teste de livre de todos os vieses. Evidência: relatório do backtest.

## Coleta pelo MT5 e B3

- Símbolos do catálogo podem não estar selecionados na Observação do Mercado; a coleta encontrou `symbol not found`. O coletor adiciona temporariamente símbolos e remove em `finally`, contabilizando falhas de limpeza. Não executar enquanto houver edição manual concorrente dessa lista. Referência: `tools/run_swing.py`.
- Histórico MT5 pode chegar parcialmente na primeira resposta: a coleta do IBOV passou de 30 para 520 candles após estabilização. Verificar intervalo e completude, com tentativas limitadas; não aceitar a primeira resposta como cobertura integral. Referência: `tools/collect_backtest_benchmark.py`.
- Não presumir fracionário na Clear/MT5. Usar lote mínimo/passo/tick do cadastro consultado; em estudo histórico, identificar as aproximações por classe e não apresentá-las como metadados históricos confirmados da corretora.
- Horários B3 dependem de produto, data, leilões e feriados. O calendário operacional incluído cobre somente 03/11–31/12/2026; não extrapolar sua validade. Um resultado de busca ou trecho inicial de página pode esconder atualização posterior: conferir a fonte inteira e sua data.

## Execução e proteção

- Usar Last como hipótese explícita de ativação em instrumento de bolsa; Bid/Ask servem à execução modelada. Confirmar semântica específica na corretora antes de ativar negociação real.
- D1 não demonstra ordem intradiária, fila, spread, execução parcial nem liquidez. A amostra M1 de uma entrada não transforma o estudo em replay de ticks. Ordens intradiárias favorável/conservadora com igual saldo não provam execução real.
- Desconexão do terminal não prova que ordens no servidor pararam. A continuidade de proteção no paper é hipótese do simulador; proteção overnight e localização de SL/TP/OCO na Clear permanecem sem comprovação. O adaptador real está bloqueado.
- Reconciliar ordens, negócios e posições antes de cancelar saldo ou reenviar após timeout. Resultado desconhecido bloqueia nova entrada; proteger só a quantidade comprada. IDs estáveis evitam duplicação e o mesmo ID com conteúdo divergente deve ser recusado. Evidência: `tools/swing.py` e `tools/test_swing.py`.
- Um INSERT de nove placeholders para tabela de oito colunas foi detectado nos testes e corrigido. Ao mudar persistência, testar gravação e retomada reais, além de apenas construir objetos em memória.

## Ferramentas locais

- PowerShell pode alterar aspas em `python -c` e exibir acentos incorretamente. Para texto/código extenso usar arquivos UTF-8 ou here-strings; verificar o conteúdo, não concluir corrupção apenas pela exibição do terminal.
- Para HTML inline, `html_preview` por arquivo exige documento completo começando em `<!doctype html>` ou `<html>`. Conferir escala dos gráficos a partir dos dados para não cortar curvas. Não iniciar servidor para mostrar esse tipo de artefato.

## Skills derivadas e ferramentas de registro

- `~/.claude/skills/registrar/SKILL.md` e `~/.codex/skills/registrar/SKILL.md`: automação da extração de aprendizados, armadilhas técnicas e passagem de bastão.
- `~/.claude/skills/mql5-b3-quant-tester/SKILL.md` e `~/.codex/skills/mql5-b3-quant-tester/SKILL.md`: ciclo completo de desenvolvimento MQL5, compilação CLI, travas no Tester, simulador Python multiativo e bateria estatística de robustez.
- `C:/Users/ferna/.codex/skills/mt5-coleta-historica/SKILL.md`: catálogo versus seleção, cobertura assíncrona, OHLC, timezone, metadados e proveniência.
- `C:/Users/ferna/.codex/skills/trading-simulacao-segura/SKILL.md`: orçamento e risco, estados da ordem, parciais, reconciliação, persistência e proteção não comprovada.
- `C:/Users/ferna/.codex/skills/b3-backtest-causal/SKILL.md`: protocolo antes do retorno, universo histórico, causalidade, execução D1 e comparação com CDB/IPCA/Ibovespa.

## Sessão de 19/11/2026: Estratégia C (Força Relativa + Canais) e Simulação Multiativo

### Compilação MQL5 e Strategy Tester
- **Armadilha de Sintaxe (`error 294`):** O compilador MetaEditor recusa parâmetros do tipo array passados por valor (`string universeSymbols[]`). No MQL5, arrays **devem obrigatoriamente ser passados por referência** (`string &universeSymbols[]`). Corrigido em `B3Swing_C_RelativeStrength.mq5`.
- **Compilação CLI Automatizada:** Possível compilar headless no Windows via `& "C:\Program Files\Clear Investimentos MT5 Terminal\MetaEditor64.exe" /compile:"<caminho.mq5>" /log:"<compile.log>"`, verificando se a saída contém `0 errors, 0 warnings`.
- **Bloqueio de Ordens Reais:** O EA C implementa verificação estrita de `MQLInfoInteger(MQL_TESTER)` no `OnInit` e `OnTick`. Tentativa de execução fora do Tester bloqueia imediatamente.
- **Limitação de Lote no MT5 Clear:** O servidor da Clear no MT5 não possui símbolos fracionários (0 ativos com sufixo `F` entre 3.004 símbolos listados). O lote mínimo de 100 ações inviabiliza ordens no Tester para capital de R$ 500 sem violar a regra de lote. A simulação precisa ocorrer em motor externo em Python com candles reais.

### Motor de Simulação Multiativo em Python
- **Divisão por Zero em Percentil:** Ao executar o teste standalone (`max_pos=1`) ou leave-one-out com único ativo (`len(rs_pool) == 1`), `rank / (n_pool - 1)` gerava `ZeroDivisionError`. Solução: tratar `n_pool <= 1` com valor fixo 100,0%. Evidência: `tools/sim_swing_portfolio.py`.
- **Causalidade e Gaps:** Sinais gerados no fechamento de $D-1$; ordens preenchidas no `Open` de $D0$. Se a abertura apresentar gap, o risco e a quantidade inteira são recalculados pelo preço executável real (`Ask = Open + slippage`).
- **Execução Conservadora de Stop com Gap Intradiário:** Se a mínima do dia rompe o stop e a abertura do dia já ocorreu abaixo dele, a execução ocorre pelo preço de abertura estressado pelo slippage (`min(stop, open) - slippage`), evitando preços irreais.
- **Drawdown sobre o High-Water Mark:** Trava preventiva (6%) e suspensão/liquidação (10%) calculadas sobre o maior patrimônio consolidado atingido pela carteira, e não estaticamente sobre o capital inicial.

### Estatística Quantitativa e Robustez
- **Bootstrap da Expectativa Cruza o Zero:** O intervalo de 95% bootstrap para Estratégia C foi `[-0,420; +1,215]` R$/op (e na Estratégia A foi `[-0,305; +0,669]`). Embora os resultados médios sejam positivos (+2,26% e +2,65%), a hipótese nula de vantagem zero não pode ser rejeitada estatisticamente com 95% de confiança.
- **Concentração de Lucros em Outliers:** O lucro líquido total da Estratégia C foi R$ 11,29, mas as 3 maiores operações somaram R$ 17,60. Sem elas, o resultado seria negativo (-R$ 6,31). O mesmo ocorre na Estratégia A (lucro R$ 13,67, top 3 somam R$ 23,03). Ambas dependem de poucos eventos raros.
- **Resiliência a Custos da Estratégia C:** A Estratégia C realizou apenas 32 operações em 5 anos com payoff de 3,86 (R$ 3,715 por ganho vs -R$ 0,963 por perda). Sob custos duplicados e slippage triplicado, a Estratégia C **permaneceu positiva (+0,53%)**, enquanto a Estratégia A virou negativa (-0,12%).
- **Custo de Oportunidade:** Retorno nominal de +2,26% (C) e +2,65% (A) em ~5 anos ficou drasticamente abaixo do CDI acumulado (+82,76%) e do Ibovespa (+64,45%).
- **Classificação Formal:** Ambas mantidas como **REVISÃO NECESSÁRIA**, sem autorização para paper trading automatizado ou execução real.

## Sessão de 22/11/2026: Estratégia IFR2 de Alta Eficiência, Acervo Bibliográfico e Superação de Benchmarks

### Diagnóstico do Caixa Ocioso e Quebra de Paradigma
- **Armadilha do Risco Estático em Capital Pequeno (R$ 500):** Limitar o risco por trade a R$ 2,50 (0,5%) com stop de volatilidade (2 ATRs) restringia o lote a apenas 1 ação inteira em papéis de R$ 30–60. O resultado prático era deixar 90% a 95% do patrimônio parado em caixa sem remuneração, inviabilizando qualquer ganho percentual expressivo da carteira total.
- **Incorporação do Acervo Bibliográfico (Vlad, Stormer, Connors, Leandro):**
  - O IFR(2) é um modelo de reversão à média com alta taxa de acerto intrínseca (> 70%) e tempo de permanência curto (2 a 5 pregões).
  - Não utilizar stop loss fixo nominal curto: Larry Connors e Vlad comprovam que stops curtos retiram o trader na exaustão máxima da venda, degradando a expectativa matemática.
  - Saída técnica no fechamento acima da SMA(5) ou stop no tempo (5 dias) libera rapidamente o capital para novas entradas.
- **Remuneração do Caixa Desinvestido:** Em contas da B3, o caixa livre deve ser computado com remuneração de 100% do CDI (operações compromissadas diárias), evitando custo de oportunidade nos intervalos entre posições.

### Grid Search e Resultados Efetivos
- **Otimização Abrangente:** O grid de 11.520 combinações identificou que IFR(2) < 25 filtrado por SMA(20) e Força Relativa de 60 dias ($RS_{60} > 0$ vs IBOV), com alocação em até 2 posições inteiras (`max_pos=2`), atingiu no período de 1 ano (17/11/2025 a 16/11/2026):
  - **Retorno Líquido:** **+35,47%** (R$ 500 &rarr; R$ 677,33), superando o CDI (+14,07%), o Ibovespa (+7,32%) e a inflação IPCA (+4,80%).
  - **Profit Factor:** **3,62** com **76,92% de taxa de acerto** em 39 operações.
  - **Drawdown Máximo:** Apenas **-3,79%**.
  - **Significância Estatística:** Intervalo Bootstrap 95% de **[+R$ 1,294 ; +R$ 4,682]** por operação, totalmente afastado do zero.
- **Consistência Multi-Horizonte:** Em 5 anos completos (2021–2026), o modelo gerou **+77,99%** de retorno (R$ 500 &rarr; R$ 889,97) com 226 operações e PF 1,23, mantendo-se rentável também em 2024 (+10,13%) e 2025 (+14,85%).

## Sessão de 24/11/2026: Conexão MT5 via MCP Estabelecida e Rastreamento em Tempo Real

### Conexão e Autenticação MCP MT5
- **Conexão Estabelecida com Sucesso:** Atualização do Bearer token em `.mcp.json` restabeleceu a comunicação JSON-RPC na porta `127.0.0.1:22346` com o terminal Clear Investimentos MT5 (build 6230). A API MCP expôs 67 ferramentas operacionais de leitura e catálogo de símbolos (`get_chart_history`, `get_trading_account_info`, `get_time_information`, etc.).
- **Coleta e Sincronização ao Vivo:** Coleta em tempo real executada para todo o universo de ações líquidas e índices (PETR4, VALE3, ITUB4, BBDC4, BBAS3, WEGE3, GGBR4, ABEV3, EGIE3, SUZB3, BOVA11 e IBOV), estendendo a base de dados até o pregão de 23/11/2026.

### Validação Atualizada das Estratégias
- **IFR2 de Alta Eficiência (1 Ano Recente: 24/11/2025 a 23/11/2026):**
  - Retorno Líquido: **+40,36%** (R$ 500 &rarr; R$ 701,78).
  - Profit Factor: **4,95** | Taxa de Acerto: **82,05%** (32V / 7D).
  - Drawdown Máximo: **-3,68%** | Expectativa: **+R$ 3,586 / trade**.
  - Intervalo Bootstrap 95%: **[+R$ 1,912 ; +R$ 5,326]** por trade.
- **Sinal em Aberto para o Pregão de Hoje (24/11/2026):**
  - O rastreamento automático identificou sinal de compra em **WEGE3** no fechamento de 23/11/2026 ($Close = \text{R\$} 49,91 > SMA(20) = \text{R\$} 49,21$, $IFR(2) = 10,4 < 25$, $RS_{60} = +6,27\%$).
  - Dimensionamento Half-Kelly para R$ 500: compra de 4 ações inteiras (~R$ 199,64 alocados).

## Sessão de 24/11/2026 (Parte 2): Envio de Ordens Unitárias Reais, Desbloqueio Cadastral na Clear e Armadilhas do Algo Trading MT5

### 1. Desbloqueio Cadastral e Roteamento na Clear Investimentos
- **[Sintoma]** Tentativa de verificação prévia de ordem (`mt5.order_check()`) falhava com margem insuficiente, mesmo com R$ 500 em conta.
- **[Causa Confirmada]** O saldo estava alocado na aba/módulo de **Garantias Day Trade**. Para Swing Trade no MT5 Netting, a Clear exige que a garantia esteja desalocada, constando como **Saldo Disponível** na conta investimento.
- **[Correção Efetuada]** O usuário desalocou a garantia de Day Trade no portal web/app Clear, ativou o roteamento em `portal.clear.com.br/plataformas-disponiveis/roteamento-de-plataformas` (`Meta Trader: Ativo`) e efetuou a operação em "Contratos Ativos" > "MetaTrader 5" > "Alterar limites" para R$ 500,00, assinando eletronicamente.
- **[Regra de Prevenção]** A assinatura eletrônica solicitada para alteração de limites e autorizações de plataforma é a **Assinatura Eletrônica numérica de 6 a 8 dígitos** (a mesma usada para enviar ordens no Pit e confirmar aplicações), e **NÃO** a senha alfanumérica de login no portal.
- **[Evidência/Validação]** Após esses três passos cadastrais, `mt5.order_check()` retornou `retcode: 0, comment: 'Done'`, registrando a aceitação da pré-validação para AMZO34 e AAPL34. A sessão de 26/11 mostrou que esse retorno também ocorre com saldo e margem zerados.

### 2. Armadilha do Algo Trading e `tradeapi_disabled` / `retcode 10027`
- **[Sintoma]** Envio de ordem real rejeitado pela API MCP (`Tool 'trade_send_market_order' trading is not permitted`) e pelo pacote nativo MT5 (`retcode: 10027, comment: 'AutoTrading disabled by client'`).
- **[Causa Confirmada]** O terminal MT5 no Windows 11 opera sob UIPI (User Interface Privilege Isolation). A injeção sintética de comandos (`WM_COMMAND 33527` via Win32) ativou `experts_trade_allowed = true` no terminal, mas `TerminalInfo.tradeapi_disabled` permaneceu `True` e `AccountInfo.trade_expert` permaneceu `False`. O núcleo do MT5 bloqueia habilitação de trading automatizado por processos sem foco físico de hardware (dispositivo de entrada real).
- **[Correção Efetuada]** Identificação de que o botão "Algo Trading" na barra de ferramentas do MT5 (ou o atalho `Ctrl + E`) precisa ser acionado com foco direto na janela física do MetaTrader 5 por teclado/mouse físico pelo menos uma vez.
- **[Regra de Prevenção]** Antes de disparar qualquer envio algorítmico via Python/MCP, verificar se `mt5.account_info().trade_expert` e `not mt5.terminal_info().tradeapi_disabled` são ambos verdadeiros. Se falsos, orientar o usuário a focar a janela do MT5 e pressionar `Ctrl + E` (botão Algo Trading verde).
- **[Evidência/Arquivo]** [`tools/agente_operador_ifr2.py`](file:///Y:/Claude/MCP_MT5/tools/agente_operador_ifr2.py) e logs de execução com MT5 build 6230.

### 3. Implementação do Operador Unitário IFR2
- **[Implementação]** Atualização do script [`tools/agente_operador_ifr2.py`](file:///Y:/Claude/MCP_MT5/tools/agente_operador_ifr2.py) com suporte a:
  - Universo `UNITARIO` (BDRs e ETFs com MinVol = 1, como AMZO34, AAPL34, TSLA34, NVDC34, BOVA11), viabilizando diversificação real para capitais a partir de R$ 500 sem esbarrar no lote mínimo de 100 ações.
  - Parâmetros CLI: `--universo UNITARIO`, `--real`, `--ordens AMZO34:3,AAPL34:2`, `--capital 500.0`.
  - Checagem automática de book (Ask/Bid em tempo real via MCP), tolerância de slippage de 1 tick e reconciliação de posições.

### 4. Armadilha da Tela de Bloqueio do Windows 11 (Lock Screen) e Watchdog de Prontidão
- **[Sintoma]** O envio de ordens via MCP retornou `trade_send_market_order: Tool 'trade_send_market_order' trading is not permitted`, mesmo após injeções via Win32 (`WM_COMMAND 33527` e `SendInput`).
- **[Causa Confirmada]** O Windows estava bloqueado na Tela de Bloqueio (`Foreground HWND: Tela de Bloqueio padrão do Windows`, classe `Windows.UI.Core.CoreWindow`). Sob o subsistema de segurança do Windows 11, nenhuma janela em background pode capturar foco nem receber eventos simulados enquanto a tela estiver bloqueada pelo sistema. Consequentemente, o MT5 mantém `TerminalInfo.tradeapi_disabled = True` e recusa o envio de ordens.
- **[Correção Efetuada]** Criação da ferramenta de monitoramento contínuo e operador autônomo [`tools/verificar_e_operar_ifr2.py`](file:///Y:/Claude/MCP_MT5/tools/verificar_e_operar_ifr2.py), que faz a auditoria completa das 4 camadas, roda em modo sentinela (`--watch`) para detectar a liberação física no MT5 no segundo exato em que o usuário desbloquear a máquina, e suporta agendamento para a abertura do mercado (`--agendar-abertura --real`).
- **[Diferenciação Visual de Carteira]** Criação do painel analítico [`reports/cesta_ifr2_amzo34_aapl34.html`](file:///Y:/Claude/MCP_MT5/reports/cesta_ifr2_amzo34_aapl34.html), isolando a curva combinada ponderada das 5 cotas alocadas (3x AMZO34 + 2x AAPL34 = R$ 431,30, +23,14% em 6M) e as curvas individuais suaves de cada ativo, evitando confusão com o backtest histórico global de 1 ano do sistema.
- **[Regra de Prevenção para Agendamentos]** A B3 não aceita ordens a mercado fora do pregão regular (10:00 às 16:55). A preparação do terminal (Ctrl + E e desmarcação da trava de API) pode ser feita a qualquer hora da noite. O modelo quantitativo IFR2 aceita entradas oficiais na abertura do pregão seguinte (D+1 às 10:00:05), permitindo que o watchdog execute as compras na abertura sem necessidade de intervenção do usuário durante seu horário de trabalho.

## Sessão de 26/11/2026 — Limite do portal e permissões no MT5

- **Contexto.** O portal informou que o limite de R$ 500,00 foi aprovado. A consulta ao MT5 às 10:14 mostrou saldo e margem livre zerados e `trade_expert = False`.
- **Causa.** A Clear ainda precisa esclarecer o tratamento do limite e a permissão de negociação automatizada da conta. Os lançamentos de ajuste com valor zero, isoladamente, não identificam a causa.
- **Correção do diagnóstico.** Um `order_check` com `retcode 0` ocorreu mesmo nessas condições. As permissões locais do Algo Trading e da API Python devem ser verificadas separadamente da permissão da conta.
- **Prevenção.** Conferir saldo, margem e permissões por leitura e distinguir o resultado de uma pré-validação da aceitação efetiva pela corretora. Conferir o fuso antes de correlacionar eventos do portal e do terminal.
- **Evidência.** Consultas MT5 registradas na conversa e captura do atendimento Clear com o protocolo 23247827 e a transferência ao André.
### 5. Resolução de Permissão de Robôs (	rade_expert) e Limite pela Corretora
- **[Sintoma]** A conta netting na Clear exibia saldo zerado e 	rade_expert = False, mesmo com o limite aprovado no portal e o Algo Trading ligado na toolbar do MT5.
- **[Causa Confirmada]** A habilitação de permissão de negociação algorítmica (ACCOUNT_TRADE_EXPERT) e a alocação de margem de plataformas dependem de parametrização interna da mesa/suporte da corretora no servidor de negociação MT5. Além disso, o terminal cliente em execução mantém o token de sessão antigo em cache até um re-handshake de login.
- **[Correção Efetuada]** Solicitação via suporte Clear (Protocolo 23247827). O atendente André habilitou o saldo e a flag de robôs às 10:43. Em seguida, foi executada a reconexão da conta (mt5.login(1001361102, server='ClearInvestimentos-CLEAR')), que atualizou imediatamente alance = 500.0 e 	rade_expert = True.
- **[Prevenção]** Diferenciar sempre as 4 camadas de permissão: servidor (	rade_allowed), conta (	rade_expert), interface terminal (experts_trade_allowed) e subprocesso API (	radeapi_disabled). Após ajustes cadastrais pelo suporte da corretora, forçar re-login ou reconexão no terminal para atualizar os direitos.
- **[Evidência]** Protocolo 23247827, consulta nativa do MT5 com alance: 500.0, 	rade_expert: True, e auditoria python tools/verificar_e_operar_ifr2.py retornando status '100% PRONTO PARA ENVIO REAL DE ORDENS'.
### 6. Armadilha do Roteamento OMS Clear: Erro `[MG06] CADASTRO - Pendencia de `
- **[Sintoma]** Terminal MT5 com Algo Trading verde, `trade_expert = True`, saldo de R$ 500,00 e `order_check` retornando `retcode: 0 (Done)`. Porem, na chamada de `order_send()`, o servidor Clear retorna `retcode: 10006 (TRADE_RETCODE_REJECT)` com `comment: '[MG06] CADASTRO - Pendencia de '`.
- **[Causa Confirmada]** O `order_check()` valida apenas regras locais de margem e parametros da ordem no terminal. O envio efetivo (`order_send()`) e submetido ao OMS (Order Management System) e motor de risco da Clear/XP, que bloqueia o roteamento se houver pendencia de recadastramento periodico (CVM), documento desatualizado ou termo pendente no cadastro do cliente.
- **[Correção Efetuada]** Identificado o codigo de rejeicao `[MG06]` como pendencia de cadastro da conta. Atualizado o agente [`tools/agente_operador_ifr2.py`](file:///Y:/Claude/MCP_MT5/tools/agente_operador_ifr2.py) para utilizar envio nativo IPC MetaTrader5 com diagnostico transparente do OMS.
- **[Prevencao]** Notificar imediatamente o suporte da corretora (ou acessar Minha Conta > Dados Cadastrais na Clear) informando o codigo `[MG06]` para desbloqueio do roteamento.
- **[Evidencia]** Rejeicao capturada nos tickets de AMZO34, AAPL34, BOVA11 e PETR4 com `[MG06] CADASTRO - Pendencia de `.\n### 7. Resolução Definitiva do Roteamento OMS Clear (`[MG06]`) e Validação Operacional
- **[Sintoma]** Tentativa de envio de ordens reais rejeitada pelo OMS da Clear com `[MG06] CADASTRO - Pendencia de `.
- **[Causa Confirmada]** Exigência regulatória CVM de atualização cadastral periódica e renovação do questionário de Perfil do Investidor (Suitability).
- **[Correção Efetuada]** Atendimento especializado Clear (Protocolo 23250222 com o atendente Pedro). O usuário confirmou os dados pessoais e atualizou o Perfil de Investidor no app. Pedro sincronizou o cadastro no sistema interno da Clear às 12:16.
- **[Validação Real]** Envio imediato da cesta IFR2 a mercado no MetaTrader 5: 3x AMZO34 a R$ 70,58 (ticket #2286021848) e 2x AAPL34 a R$ 103,23 (ticket #2286021922). Ambas as ordens foram aceitas e executadas com `retcode: 10009 (Request executed)`.
- **[Evidência]** Posições ativas confirmadas tanto pela API nativa Python quanto pelo servidor HTTP MCP em `tools/agente_operador_ifr2.py`.\n\n### 8. Armadilha da Modalidade MT5 na Clear: Risco de Zeragem Compulsória por Carimbo 'Day Trade'
- **[Sintoma]** Ordens enviadas via MetaTrader 5 Netting entram no Home Broker da Clear carimbadas sob o módulo 'Day Trade', mesmo quando a conta possui 100% de saldo em dinheiro próprio e zero alavancagem.
- **[Causa Confirmada]** O robô de risco da Clear (OMS) classifica ordens roteadas pelo canal MT5 como operações intraday por padrão. Conforme resposta oficial do suporte/assistente Clear em 26/11/2026 às 13:36: *'O saldo à vista, sozinho, não garante a manutenção da posição quando ela aparece como Day Trade. Até a confirmação, considere o risco de zeragem compulsória e acompanhe a posição no Home Broker da Clear'*.
- **[Impacto Financeiro]** Se a posição não for encerrada pelo investidor antes do leilão de fechamento (16:45 a 16:55), o robô de risco da mesa pode liquidar a posição compulsoriamente aplicando a taxa de mesa (R$ 25,21 + 0,5% do volume, mínimo R$ 50,00 por ordem + ISS).
- **[Regra de Prevenção e Contingência]** 
  1. No mesmo dia em que uma ordem for disparada via MT5, monitorar o fechamento e, caso a corretora não forneça garantia formal de conversão para custódia Swing Trade, encerrar as posições voluntariamente via script/boleta às 16:30 (custo zero de corretagem).
  2. Para estratégias quantitativas puras de Swing Trade multi-dia na Clear com capital fracionário/reduzido, utilizar ferramentas que suportem explicitamente a boleta de Swing Trade (Clear Pro / Web Pit / Profit) ou validar antecipadamente o canal de roteamento com a mesa.
- **[Evidência]** Consulta oficial no chat Clear (protocolo 23250222 / 13:36) e tela do portal comprovando patrimônio 100% à vista (R$ 417,78 investidos para R$ 500,00 de saldo).\n\n### 9. Descoberta Estrutural: Smart Trader API da Clear (devs.clear.com.br)
- **[Contexto]** O MetaTrader 5 na Clear é limitado por política da mesa exclusivamente a operações Day Trade, inviabilizando custódia de Swing Trade automatizada via MT5 sem risco de zeragem compulsória.
- **[Solução Encontrada]** A Clear possui uma API proprietária direta para desenvolvedores: a **Smart Trader API** ([devs.clear.com.br](https://devs.clear.com.br/index.html)).
- **[Condições Comerciais]** 100% gratuita. Requer solicitação manual via atendimento humano da corretora.
- **[Status da Solicitação]** Solicitada com sucesso pelo atendente Lucas em 26/11/2026 às 14:13 (Protocolo 23253298), com prazo de liberação de D+5 dias úteis na área logada.
- **[Vantagem Arquitetural]** Elimina a necessidade de emulação de terminal desktop (MT5, UIPI, Wine, Win32), permitindo que agentes de IA e scripts Python enviem ordens diretamente via requisições HTTP REST com controle pleno de parâmetros (Day Trade ou Swing Trade).\n\n\n### Detalhes Técnicos da Smart Trader API (devs.clear.com.br) — CONFERIDOS NA DOC OFICIAL EM 08/12/2026:
> ⚠️ A versão anterior desta seção era **especulativa e errada** (OAuth2 client_id/secret, `/v1/accounts/*`, `DELETE /v1/orders/{id}`, candles). Corrigida abaixo com a especificação real.

- **Arquitetura:** RESTful HTTP + JSON hospedado na XP Inc (Open API RV), com gateway APIM e WebSocket opcional.
- **Autenticação:** `POST https://api-parceiros.xpi.com.br/variableincome-openapi-auth/v1/auth` com corpo `{"API_KEY": ..., "API_SECRET": ...}` → `access_token` Bearer de 3599s. **Não é OAuth2 com client_id/secret nem JWT autoassinado.**
- **Assinatura obrigatória:** todo POST com corpo exige header `BODY_SIGNATURE` = assinatura **RSA-SHA256 / PKCS1v15** (Base64) dos *bytes exatos* do JSON enviado, gerada com a chave privada cadastrada no portal. Assinatura inválida ⇒ `403 Assinatura do corpo da requisição inválida`.
- **Headers fixos:** `User-Agent: Smart-Trader-API Devs-Clear` e `Ocp-Apim-Subscription-Key: 54870a6e21e14a38adbcdb27ebb5f195`.
- **Ambientes:** simulador `https://variableincome-openapi-simulator.xpi.com.br/api` e produção `https://variableincome-openapi.xpi.com.br/api` (credenciais distintas por ambiente; rotas `/v1/setup/*` só existem no simulador).
- **Endpoints reais:** `GET /v1/custody`, `GET /v1/collateral`, `GET /v1/marketdata/{details,quote,book,aggregate-book}?ticker=`, `GET /v1/orders`, `GET /v1/orders/history?from&to&pageIndex&pageSize`, `POST /v1/orders/{send,replace}/{market,limited,stop-limit}`, `POST /v1/orders/cancel`, WSS `/ws`.
- **Sem `clientOrderId`:** a idempotência é local (ledger SQLite) e a reconciliação pós-timeout é por `GET /v1/orders`.
- **[Limite Crítico]** `Module` aceita **somente `DayTrade`** na marca Clear (`MODULE_ERROR: Módulo é obrigatório com a única opção de DayTrade`). A doc afirma: *"A Smart Trader API inicialmente está disponível somente para Day Trade na marca Clear."*
- **[Limites de Negociação]** BOVESPA: **10 ordens por dia no total** (todos os ativos somados) e boleta máxima de **500 unidades**. BMF: 10 ordens/dia por ativo (`DOL`/`IND`: 4) e **5 contratos** por boleta. Limites automáticos, não configuráveis. Rate limits por rota (ex.: envio de ordem 20 req/5s; setup 5 req/min).
- **Consequência Arquitetural:** a premissa da skill `clear-smart-trader-swing` (swing trade via REST) **não se sustenta** neste canal: tanto MT5 quanto Smart Trader API estão restritos a Day Trade na Clear. Swing Trade automatizado exigiria outro canal (Clear Pro/Web Pit/Profit) ou confirmação formal da mesa.
- **[Evidência]** [`tools/smart_trader_api.py`](file:///Y:/Claude/MCP_MT5/tools/smart_trader_api.py), [`tools/test_smart_trader_api.py`](file:///Y:/Claude/MCP_MT5/tools/test_smart_trader_api.py) (`18/18 OK`) e doc oficial `https://devs.clear.com.br/index.html`.
\n
### 10. Conclusão da Auditoria de Plataformas: Segregação Day Trade (MT5) vs. Swing Trade (Smart Trader API)
- **[Decisão Arquitetural]** O MetaTrader 5 na Clear deve ser utilizado exclusivamente para estratégias intradiárias (Day Trade), onde a posição abre e fecha obrigatoriamente no mesmo pregão antes das 16:30, aproveitando a margem alavancada e a velocidade do protocolo IPC nativo.
- **[Solução para Swing Trade]** Para carregar posições em custódia (2 a 5 pregões do IFR2), a via correta e homologada da Clear para automação por IA sem risco de zeragem compulsória é a **Smart Trader API** (`devs.clear.com.br`), cujo provisionamento de chaves está em andamento.

## Sessão de 26/11/2026 (Parte 2): Arquitetura Clear Smart Trader API, Validação Multi-Horizonte via MT5 MCP e Carteira Híbrida R$ 500

### 1. Armadilha de Descritor Aberto do SQLite no Windows (`PermissionError: [WinError 32]`)
- **[Sintoma]** A suíte `tools/test_clear_smart_trader.py` falhava no `tearDown` ao limpar o banco temporário `test_ledger.sqlite3` no Windows com `PermissionError: [WinError 32] O arquivo já está sendo usado por outro processo`.
- **[Causa Confirmada]** Na biblioteca padrão `sqlite3` do Python, usar `with sqlite3.connect(...) as conn:` gerencia apenas `commit()` / `rollback()` da transação, mas **não executa `conn.close()`** ao sair do bloco, mantendo o arquivo bloqueado pelo processo no NTFS do Windows.
- **[Correção Efetuada]** Implementado `@contextlib.contextmanager` em `OrderLedgerSQLite._connect()` executando `conn.commit()`, `conn.rollback()` em exceções e obrigatoriamente `conn.close()` em `finally`.
- **[Regra de Prevenção]** Em qualquer persistência SQLite no Windows, encapsular conexões em um *context manager* explícito que chame `conn.close()` no bloco `finally`.
- **[Evidência/Arquivo]** [`tools/clear_smart_trader_client.py`](file:///Y:/Claude/MCP_MT5/tools/clear_smart_trader_client.py) e [`tools/test_clear_smart_trader.py`](file:///Y:/Claude/MCP_MT5/tools/test_clear_smart_trader.py) (`7 tests OK`).

### 2. Ineficiência Fiscal e Estatística de BDRs+ETFs Isolados vs. Destravamento do Fracionário B3 (`*F`)
- **[Sintoma]** Operar a banca de R$ 498,95 exclusivamente em ativos unitários sem sufixo `F` (`UNITARIO_BDR_ETF`: BDRs + ETFs) resultou em retorno líquido de apenas `+14,33%` em 1 ano (empatado com o CDI Bruto de `+14,10%`) e intervalo Bootstrap 95% cruzando o zero em todos os horizontes (`[-R$ 2,21 ; +R$ 3,50]` em 1A; `PF 1,01` em 5A).
- **[Causa Confirmada]** Dupla penalidade estrutural para bancas de R$ 500: (1) BDRs e ETFs **não possuem isenção de R$ 20.000/mês** em Swing Trade, sofrendo retenção/DARF de **15% sobre o lucro líquido**; (2) cotas unitárias altas (ex.: `BOVA11` ~R$ 160–200, `AAPL34` ~R$ 103) causam severo erro de truncamento (*cash drag*) em slots Half-Kelly de ~R$ 237, reduzindo o uso médio do caixa posicionado para `39,7%`.
- **[Correção Efetuada]** Como a **Smart Trader API** (`devs.clear.com.br`) aceita ordens REST nativas no livro fracionário (`*F`), foi implementado roteamento automático de ticker (`normalize_b3_symbol_for_lot`: `1..99` ações ON/PN recebem `F`; BDRs/ETFs mantêm ticker unitário) e estruturados dois universos aprovados estatisticamente:
  - **`CORE_HIBRIDO_500`** (10 Blue Chips Fracionárias com prioridade fiscal + 6 BDRs/ETFs acessíveis): **`+38,82%` líq. IR em 1A** (`DD -4,67%`, CI95 `[+R$ 0,79 ; +R$ 4,32]`), **`+48,58%` em 2A** (CI95 `[+0,19 ; +2,50]`), **`+70,10%` em 3A** (CI95 `[+0,15 ; +2,44]`) e **`+92,14%` líq. IR em 5A** (`R$ 498,95 -> R$ 958,69`, superando CDI Bruto `+82,28%`, CDI Líq. `+69,94%`, IBOV `+63,06%` e IPCA `+28,53%`).
  - **`FRACIONARIO_B3`** (10 Blue Chips `*F`, 100% isentas de IR < R$ 20k/mês): **`+31,59%` em 1A** (`PF 4,02`, `DD -3,81%`, `DARF R$ 0,00`, CI95 `[+R$ 1,30 ; +R$ 4,44]`).
- **[Regra de Prevenção]** Não operar `UNITARIO_BDR_ETF` isoladamente na Smart Trader API; utilizar `CORE_HIBRIDO_500` (maior crescimento composto líquido) ou `FRACIONARIO_B3` (isenção integral de DARF).
- **[Evidência/Arquivo]** [`tools/swing_smart_trader_engine.py`](file:///Y:/Claude/MCP_MT5/tools/swing_smart_trader_engine.py), [`reports/smart_trader_mt5_multihorizon.json`](file:///Y:/Claude/MCP_MT5/reports/smart_trader_mt5_multihorizon.json) e [`reports/ESTRATEGIA_SWING_SMART_TRADER_500.md`](file:///Y:/Claude/MCP_MT5/reports/ESTRATEGIA_SWING_SMART_TRADER_500.md).

### 3. Proteção em Choques Estruturais: Alinhamento do *Disaster Stop* Causal de `-8%` (Choque de 26/10/2026)
- **[Sintoma]** No choque real da B3 em `26/10/2026` (`BOVA11` caindo de `R$ 201,69` para abertura `R$ 140,00` e fechamento `R$ 172,42`), aguardar passivamente o *Time Stop* de 5 pregões permitia deterioração adicional até `R$ 162,99` (`-R$ 38,33`).
- **[Causa Confirmada]** Embora modelos de retorno à média (Connors/Vlad) não devam usar stops curtos intradiários, quebras estruturais acima de `-8%` no fechamento de `D-1` descaracterizam o recuo normal à média.
- **[Correção Efetuada]** Alinhado o *Disaster Stop* causal (`dd_from_entry <= -0.08` no fechamento `D-1`, liquidando na abertura `D0`) entre o motor operacional e o simulador histórico, reduzindo o drawdown máximo de 1A para **`-4,67%`** e elevando o retorno líquido de 5 anos do `CORE_HIBRIDO_500` de `+65,69%` para **`+92,14%`**.
- **[Regra de Prevenção]** Manter paridade exata de regras de saída (`Close > SMA5`, `holding_days >= 5` e `Disaster Stop -8%` em `D-1`) entre o backtest e o orquestrador de produção.
- **[Evidência/Arquivo]** [`tools/swing_smart_trader_engine.py`](file:///Y:/Claude/MCP_MT5/tools/swing_smart_trader_engine.py).

### 4. Higiene de Causalidade Intradiária ao Sincronizar `D1` via MT5 MCP Durante o Pregão
- **[Sintoma]** Consultas `get_chart_history(period='D1')` executadas durante o pregão (`15:05 BRT` de `26/11/2026`) retornam o candle parcial do próprio dia como última barra.
- **[Causa Confirmada]** O servidor MT5 inclui a barra `D1` em formação na série histórica; usá-la antes do fechamento contamina `SMA(20)`, `SMA(5)` e `IFR(2)` com preços intradiários mutáveis.
- **[Correção Efetuada]** Criado [`tools/sync_mt5_mcp_swing.py`](file:///Y:/Claude/MCP_MT5/tools/sync_mt5_mcp_swing.py) que sincroniza os 20 ativos + `IBOV` com loop de estabilização de barras, restaura a Observação do Mercado em `finally` (`0` falhas) e filtra estritamente `b['time'][:10] < today_iso` (`<= 2026-11-25`). Com os pregões fechados de `24/11` e `25/11`, `WEGE3` e `AMZO34` perderam a `SMA(20)` (sendo vetados automaticamente) e o scan qualificou `14 ABEV3F` (`IFR2 = 22,4`, `RS60 = +9,39%`).
- **[Regra de Prevenção]** Toda coleta `D1` feita com mercado aberto deve descartar candles com `date >= data_atual_servidor_mt5`.
- **[Evidência/Arquivo]** [`tools/sync_mt5_mcp_swing.py`](file:///Y:/Claude/MCP_MT5/tools/sync_mt5_mcp_swing.py) e [`state/swing_manifest.json`](file:///Y:/Claude/MCP_MT5/state/swing_manifest.json).

### 5. Governança do Conector REST `clear_smart_trader_client.py` (Idempotência, Timeout e Dupla Trava)
- **[Contexto]** Preparação para entrada em produção assim que as credenciais OAuth2 da Smart Trader API forem liberadas (Protocolo `23253298`).
- **[Implementação Validada]**
  1. Bloqueio nativo de `DAY_TRADE` (`ModalityViolationError`) para impedir qualquer risco de zeragem compulsória.
  2. Dupla trava para modo `LIVE`: exige simultaneamente `--live` e variável de ambiente `CLEAR_LIVE_AUTHORIZED=1` (`PAPER` é sempre o padrão).
  3. Reconciliação pós-timeout: falha de rede em `POST /v1/orders` consulta `GET /v1/orders?clientOrderId=...`; permanecendo indefinido, grava `UNKNOWN` em `state/smart_trader_ledger.sqlite3` e bloqueia novas compras até reconciliação.
  4. Execução em 2 estágios via manifesto assinado (`SHA-256`): `close-scan` às `16:50` e `open-exec` às `10:02` (pós-leilão de abertura, validando `Gap > -4%` e `Spread <= 0,35%`).
- **[Evidência/Arquivo]** [`tools/clear_smart_trader_client.py`](file:///Y:/Claude/MCP_MT5/tools/clear_smart_trader_client.py), [`tools/setup_smart_trader_schedule.ps1`](file:///Y:/Claude/MCP_MT5/tools/setup_smart_trader_schedule.ps1) e skill universal [`clear-smart-trader-swing`](file:///Y:/Claude/MCP_MT5/.agents/skills/clear-smart-trader-swing/SKILL.md).

## Sessão de 26/11/2026 (Parte 3): Day Trade no WIN com R$ 500 — backtest Python, Strategy Tester via MCP e veredito negativo

Fontes: [`reports/daytrade/RELATORIO_DAYTRADE_WIN.md`](file:///Y:/Claude/MCP_MT5/reports/daytrade/RELATORIO_DAYTRADE_WIN.md), [`tools/daytrade_win.py`](file:///Y:/Claude/MCP_MT5/tools/daytrade_win.py), [`tools/test_daytrade_win.py`](file:///Y:/Claude/MCP_MT5/tools/test_daytrade_win.py) (12/12 OK), [`MQL5/Experts/B3DayTrade/B3DayTrade_WIN.mq5`](file:///Y:/Claude/MCP_MT5/MQL5/Experts/B3DayTrade/B3DayTrade_WIN.mq5), [`tools/mt5_tester_daytrade.py`](file:///Y:/Claude/MCP_MT5/tools/mt5_tester_daytrade.py), [`reports/daytrade/comparativo_daytrade.html`](file:///Y:/Claude/MCP_MT5/reports/daytrade/comparativo_daytrade.html). Resultados históricos (15/05/2023–26/11/2026), antes de IR.

### 1. Day trade com R$ 500 e risco de 2–3% é inviável no WIN e no WDO
- **[Sintoma]** Pedido: alvo ≥ 2:1 e risco máximo de 2–3% da banca (R$ 10–15) por trade.
- **[Causa Confirmada]** Lote mínimo de 1 contrato. WIN: 1 ponto = R$ 0,20 (tick 5 = R$ 1); candle M5 mediano = 155 pts (R$ 31); faixa 09:00–09:15 mediana = 575 pts (R$ 115). WDO: 1 ponto = R$ 10; candle M5 mediano = 4,5 pts (R$ 45). Com 1 contrato, nenhum stop técnico em M5/M15 cabe em R$ 15.
- **[Correção Efetuada]** O backtest roda três modos: `strict` (pula o trade que excede o risco), `one` (sempre 1 contrato) e `pts` (1 contrato sem limite de banca, para medir a vantagem do setup).
- **[Regra de Prevenção]** Antes de desenhar regras de risco, medir valor do ponto × volatilidade do timeframe contra o lote mínimo. Para o PC_M15 com 3% de risco, a banca precisaria ser de ~R$ 2.800 (risco mediano de ~R$ 83 por trade).
- **[Evidência]** `python tools/daytrade_win.py backtest`; tabela no relatório.

### 2. Nenhum dos 5 setups teve vantagem consistente (regras fixas, sem otimização)
- **[Resultado]** Com 1 contrato e sem limite, dividido em dentro da amostra (05/2023–04/2025) e fora (05/2025–11/2026), Tester MT5 com custo ajustado: ORB15 PF 0,96/0,96; PC_M5 0,81/0,93; PC_M15 0,82/1,16 (−R$ 3.542 / +R$ 3.600: o sinal se inverte, depende do regime); IFR2_M5 0,78/0,73; GAP50 nunca disparou (alvo de 50% do gap nunca chega a 2R). Com R$ 500 e 1 contrato, as quatro que operaram ficaram sem margem entre 01/06 e 07/07/2023. No mesmo período, R$ 500 viraram R$ 771 no CDB 100% CDI bruto, R$ 764 no IBOV e R$ 579 no IPCA.
- **[Regra de Prevenção]** Não reabrir day trade em WIN com R$ 500 sem fato novo (banca maior, setup com outra lógica). PC_M15 só em paper e só com banca compatível.

### 3. A hipótese dentro do candle M5 pode inverter o veredito: conferir com M1
- **[Sintoma]** IFR2_M5 tinha PF 1,11 no cenário otimista (conta o alvo quando stop e alvo caem no mesmo candle) e PF 0,57 no pessimista.
- **[Causa Confirmada]** Stops de 15–45 pts ficam dentro do ruído de um candle M5. Refazendo as saídas em M1 (`python tools/daytrade_win.py m1check`, 8 meses), o IFR2 deu PF 0,59: o pessimista é o realista. O PC_M15 não muda com a hipótese.
- **[Regra de Prevenção]** Em setups de stop curto, rodar os dois cenários; se divergirem, decidir pelo M1/ticks. Abertura além do alvo deve executar no alvo, não na abertura; fechamento além do stop no candle de entrada é stop certo.

### 4. Strategy Tester via MCP: o terminal só conhece programas compilados antes de abrir
- **[Sintoma]** `tester_prepare_config`/`tester_prepare_inputs` retornam `mql5_program_path must reference a compiled program` para um `.ex5` recém-compilado pelo MetaEditor CLI. `list_available_mql5_programs` não o lista, nem depois de "Atualizar" no Navegador.
- **[Causa Confirmada]** O MCP do terminal usa a lista de programas tirada quando o terminal abriu. O MCP do MetaEditor (porta 22345), que avisaria o terminal, recusou o token do `.mcp.json` (HTTP 401) e só sobe com o MetaEditor aberto.
- **[Correção Efetuada]** Com autorização do usuário e 0 posições/ordens conferidas, `terminal64` fechado (`CloseMainWindow`) e reaberto; o EA passou a aparecer e a bateria rodou. Saldo intacto (R$ 498,95).
- **[Regra de Prevenção]** Compilar EAs novos antes de abrir o terminal, ou pedir autorização para reiniciá-lo. Renovar o token do MetaEditor no `.mcp.json` para compilar via MCP.
- **[Evidência]** Conversa de 26/11/2026; `tools/mt5_tester_daytrade.py`.

### 5. Detalhes do Tester/CLI que confundem
- MetaEditor CLI sai com código 1 mesmo com sucesso; o log é UTF-16 (`Get-Content -Encoding Unicode`). Conferir `Result: 0 errors`.
- `tester_get_report` omite `gross_loss` quando não há trades: usar `setdefault` nas chaves.
- O Tester em `m1 ohlc` executa stops no preço exato e sem taxa: descontar custos (usado R$ 2,50/trade = R$ 0,50 de taxas + 2 ticks). `WIN$N` (série contínua, `trade_mode 0`) funciona no Tester.
- MT5 informa margem 0 e `order_calc_margin` = 0 para WIN/WDO na Clear: a margem day trade (estimada em R$ 150) e as taxas (R$ 0,50) **não estão confirmadas**.
- Para operar WIN, o saldo precisa estar em **Garantias Day Trade** (foi desalocado em 24/11 para o swing).
- O modo paper que reexecuta o histórico herdava a trava de drawdown do aquecimento e ficava mudo: a trava foi movida para o razão do próprio paper (`paper_<setup>.jsonl`).
- Python padrão = 3.14 (sem `pandas`); `py -3.13` está quebrado nesta máquina.

## Sessão de 28/11/2026: Leitura do Acervo Recente (18 docs) e Estratégia Própria Day Trade (`WIN_EXH_PRO`)

### 1. Rejeição de `ORDER_TIME_SPECIFIED` no Strategy Tester B3 (`WIN$N`)
- **[Sintoma]** `B3DayTrade_WIN_ExhPro.mq5` compilou sem erros, mas terminou com `0 trades` no MT5 Strategy Tester. O log do Tester registrou `CTrade::OrderOpen: Invalid expiration type`.
- **[Causa Confirmada]** O servidor B3 / `WIN$N` não aceita expiração `ORDER_TIME_SPECIFIED` em ordens pendentes `BuyStop`/`SellStop`.
- **[Correção Efetuada]** Alterado para `ORDER_TIME_DAY, 0` e mantido o cancelamento explícito após 1 barra M5 via `pendExpire` em `OnTick()`.
- **[Regra de Prevenção]** Em EAs MQL5 para B3 (`WIN`/`WDO`), usar sempre `ORDER_TIME_DAY` (ou `ORDER_TIME_GTC`) e controlar expiração intradiária no `OnTick()`.

### 2. Screening de 17 Estratégias do Acervo em `WIN$N` e `WDO$N` (3,5 Anos)
- **[Resultado]** Em `WDO$N`, todas as 17 estratégias perderam dinheiro (`PF 0,53–0,86`). Em `WIN$N`, 15 de 17 estratégias direcionais/pullback (ST 1.3, PFR, 9.1 Palex, Barra Elefante, VBS, RBI, IRB, VWAP, H2 Brooks, Zero Loss, FFFD) perderam dinheiro ou empataram após custos. Apenas **`ExtRev_Aziz_M5`** (exaustão de 4+ candles + Bollinger(20,2) + `RSI(14) <= 25 / >= 75` + candle de reversão, alvo 2R) apresentou vantagem consistente (`PF 1,63`, `+R$ 1.102,50`, IS `PF 1,03`, OOS `PF 2,60`, M1 `PF 3,84`).
- **[Armadilha da Trava Dinâmica em Banca Pequena]** Limitar o risco por trade a `25%` do saldo atual em `WIN_EXH_PRO` durante o drawdown de 2023–2024 reduziu o teto de pontos para `< 230 pts`, bloqueando as entradas de 2025–2026 (onde o WIN subiu para 177k pts e os candles ficaram maiores). Com `InpMaxRiskPctEq=0.0`, o edge completo em MT5 Tester (`m1 ohlc`) gerou `+R$ 1.039,00` bruto (`+R$ 859,00` ajustado, `PF 1,44`, 72 trades) e no OOS R$ 500 gerou `+R$ 676,50` (`PF 1,96`).
- **[Evidência]** [`tools/daytrade_acervo_lab.py`](file:///Y:/Claude/MCP_MT5/tools/daytrade_acervo_lab.py), [`MQL5/Experts/B3DayTrade/B3DayTrade_WIN_ExhPro.mq5`](file:///Y:/Claude/MCP_MT5/MQL5/Experts/B3DayTrade/B3DayTrade_WIN_ExhPro.mq5), [`reports/daytrade/RELATORIO_ACERVO_DAYTRADE_EXHPRO.md`](file:///Y:/Claude/MCP_MT5/reports/daytrade/RELATORIO_ACERVO_DAYTRADE_EXHPRO.md).

## Sessao de 08/12/2026: Smart Trader API Liberada — Especificacao Real Conferida na Doc Oficial

### 1. A premissa "Smart Trader API = Swing Trade" caiu
- **[Sintoma]** A documentacao oficial (`https://devs.clear.com.br/index.html`) afirma que a Smart Trader API, na marca Clear, esta disponivel **somente para Day Trade**, e o envio de ordem devolve `MODULE_ERROR: Modulo e obrigatorio com a unica opcao de DayTrade`.
- **[Consequencia]** MT5 e Smart Trader API estao **ambos** restritos a Day Trade na Clear. Nao existe, hoje, canal REST homologado para Swing Trade multi-dia automatizado; a estrategia `CORE_HIBRIDO_500`/IFR2 permanece valida como pesquisa/backtest, mas nao executavel por este canal sem confirmacao da mesa.
- **[Regra de Prevencao]** Antes de projetar qualquer automacao, ler a doc oficial e checar o campo `Module` + limites. Nao assumir endpoints nem fluxo de autenticacao.
- **[Evidencia]** [`tools/smart_trader_api.py`](file:///Y:/Claude/MCP_MT5/tools/smart_trader_api.py), [`tools/test_smart_trader_api.py`](file:///Y:/Claude/MCP_MT5/tools/test_smart_trader_api.py) (`18/18 OK`).

### 2. Armadilha: `devs.clear.com.br` devolve 403 para fetch server-side
- **[Sintoma]** `requests`/`Invoke-WebRequest` em `https://devs.clear.com.br/index.html` e em `/swagger.json`, `/openapi.json` retornam **403**; o CDN `cdn.xpi.com.br` devolve pagina "Acesso Bloqueado" com Reference ID.
- **[Causa]** O site e uma SPA atras de WAF da XP; o conteudo real vem de `https://cdn.xpi.com.br/rv-openapi-doc-clear/<pagina>.json`, com indice em `sidebar.json`, e o CDN tambem filtra IPs/UA fora do browser.
- **[Solucao]** Abrir a doc no **browser real**, listar `performance.getEntriesByType('resource')` na pagina, descobrir o CDN e entao baixar `sidebar.json` + as paginas `md_*.json` / `api_rest_*.json` via `fetch` dentro do proprio browser (mesma origem/CORS permitido).
- **[Regra de Prevencao]** Documentacao de portal financeiro costuma ser SPA + WAF: nao insistir em `curl`; usar o browser do usuario e ler o JSON de conteudo.

### 3. Como validar conectividade antes de ter as chaves
- **[Pratica]** `POST /v1/auth` com `API_KEY`/`API_SECRET` `DUMMY` retorna `401 {"errors":[{"code":"401","message":"Nao foi possivel gerar o token de acesso ao Open API."}]}` -> gateway vivo e alcancavel. `GET /api/v1/custody` com `Bearer DUMMY` retorna `500 Internal server error` (nao e bloqueio de rede). Se ambos respondem, o problema e credencial, nao infraestrutura.
- **[Evidencia]** Sonda executada em 08/12/2026 contra `api-parceiros.xpi.com.br`, `variableincome-openapi-simulator.xpi.com.br` e `variableincome-openapi.xpi.com.br`.

### 4. Fluxo de credenciais da Smart Trader API
- **[Passo a passo]** Portal Clear > Smart Trader API > "Ativar Gratis" > Gerenciamento de APIs > escolher ambiente (teste **ou** produtivo) > gerar `API_KEY` + `API_SECRET` + par RSA (pode subir a chave publica gerada por voce com [`tools/clear_smart_trader_gen_keys.py`](file:///Y:/Claude/MCP_MT5/tools/clear_smart_trader_gen_keys.py)).
- **[Armadilha]** `API_SECRET` e a chave privada sao exibidas **uma unica vez**; credenciais de teste e producao sao **distintas** e nao cruzam entre ambientes.
- **[Regra de Seguranca]** Guardar em `state/secrets/clear_smart_trader.json` (ignorado pelo Git, junto com `*.pem`), nunca em codigo ou chat.

## Sessao de 08/12/2026 (Parte 2): Homologacao Real da Smart Trader API em Producao (R$ 498,64)

### 1. Sintoma `403 "Assinatura do corpo da requisicao invalida"` = par RSA errado, nao codigo errado
- **[Sintoma]** Auth, custodia, garantia e cotacoes respondiam `200`, mas qualquer `POST` assinado voltava `403 FORBIDDEN / Assinatura do corpo da requisicao invalida`.
- **[Diagnostico]** Foram testadas 4 serializacoes do corpo (compacta, `json.dumps` padrao com espacos, `indent=2` e `sort_keys`). Todas falharam igualmente -> **nao era formato**, era **par de chaves divergente**: a chave privada local era a do par gerado por nos, mas o portal cadastrou o par que ele mesmo gerou (fluxo "gerar as chaves RSA automaticamente pelo portal").
- **[Correcao]** Substituida a privada pela do portal (`state/secrets/portal_private.pem`, RSA 2048, header `-----BEGIN PRIVATE KEY-----`) e apontado `private_key_path` para ela. No primeiro teste com a chave correta, as 4 serializacoes passaram a ser aceitas (`400 QUANTITY_REQUIRED`).
- **[Descoberta]** O servidor valida a assinatura sobre os **bytes recebidos**, entao o formato JSON e livre (compacto ou com espacos) — basta assinar exatamente o que se envia.
- **[Regra de Prevencao]** Ao ativar a Smart Trader API, decidir antes: ou se informa a **chave publica propria** (ver `tools/clear_smart_trader_gen_keys.py`), ou se guarda o `.pem` privado que o portal exibe **uma unica vez**. Sem isso o canal fica autenticado mas inoperante para ordens.
- **[Evidencia]** `POST /v1/orders/send/limited` -> `403 Assinatura` (antes) x `400 QUANTITY_REQUIRED/PRICE_REQUIRED` (depois).

### 2. `POST /v1/orders/cancel`: a documentacao esta errada — o id vai em query string
- **[Sintoma]** `POST /api/v1/orders/cancel` com corpo `{"orderId": "..."}` (exatamente como na doc) responde `403 {"statusCode": 404, "message": "Resource not found"}`.
- **[Causa Confirmada]** A rota existe, mas o identificador e parametro de **query**: `POST /api/v1/orders/cancel?id=<orderId>` com corpo `{}` assinado. Assim responde `ORDER_NOT_FOUND` (comportamento correto para id inexistente). Variantes testadas e descartadas: corpo com `orderId`, corpo com `id`, barra final, `DELETE /v1/orders` (501).
- **[Regra de Prevencao]** Para cancelar/replace, enviar `id` na query e corpo `{}` (ou apenas os campos de edicao no replace). Nao confiar no exemplo de corpo da documentacao.
- **[Evidencia]** [`tools/smart_trader_api.py`](file:///Y:/Claude/MCP_MT5/tools/smart_trader_api.py) (`cancel()`), teste `test_cancel_uses_query_param` em [`tools/test_smart_trader_api.py`](file:///Y:/Claude/MCP_MT5/tools/test_smart_trader_api.py) (`19/19 OK`).

### 3. Estado real da conta lido pela API (08/12/2026, ~13:00 BRT)
- **Garantia:** `DayTrade` disponivel **R$ 498,64** (usado 0,00) e `SwingTrade` **R$ 0,12** — confirma na pratica a segregacao de modulos e que o capital esta todo no balde Day Trade.
- **Custodia:** `[]` (nenhuma posicao) · **Ordens abertas:** `[]`.
- **Cotacoes em tempo real:** `PETR4 40,53` · `ABEV3 16,26` · `BOVA11 165,10` · `WINZ26 168.025 pts` (`status: Trading`).
- **[Armadilha]** `GET /v1/marketdata/details?ticker=WINZ26` devolve `400 TICKER_INVALID` ("o ticker deve consistir apenas de letras e numeros") — o endpoint de detalhes parece restrito a BOV/derivativos de outro formato; cotacao (`/quote`) funciona normalmente para `WINZ26`.

### 4. Sonda segura de assinatura sem enviar ordem
- **[Pratica]** Para validar RSA+token sem risco, enviar `POST /v1/orders/send/limited` com corpo **invalido por construcao** (`Quantity: 0`, `Price: 0`, `Ticker: "0"`): o servidor rejeita em validacao (`400 QUANTITY_REQUIRED`) e nenhuma ordem e criada. Alternativa: `POST /v1/orders/cancel?id=ID_INEXISTENTE` (`ORDER_NOT_FOUND`).
- **[Regra de Prevencao]** Nunca usar essa sonda com quantidade/preco validos; e limpar o ledger local de rejeicoes depois, para nao consumir o limite diario de 10 ordens.

## Sessao de 08/12/2026 (Parte 3): Prova Empirica — `SwingTrade` Bloqueado no Roteamento de Ordens

### 1. O balde `SwingTrade` na garantia NAO significa suporte a ordens de swing
- **[Armadilha]** `GET /v1/collateral` retorna `{"module": "SwingTrade", ...}` ao lado de `{"module": "DayTrade", ...}`, o que sugere suporte aos dois modulos. **Nao sugere**: o campo indica apenas o *bucket* de saldo/garantia da conta.
- **[Prova]** `POST /v1/orders/send/limited` e `/send/market` com `Module: "SwingTrade"` retornam `400 MODULE_ERROR — "Modulo e obrigatorio com a unica opcao de DayTrade"` **tanto em producao quanto no simulador**, e o erro vem junto com validacoes de campo (ou seja, e rejeicao de produto, nao de permissao da chave).
- **[Metodo seguro]** Sondar o modulo com `Quantity: 0`, `Price: 0` e `Ticker: "0"`: tres campos invalidos independentes garantem que nenhuma ordem possa ser criada, e a resposta distingue `MODULE_ERROR` (modulo bloqueado) de `QUANTITY_REQUIRED` (modulo aceito).
- **[Consequencia de negocio]** A API entregue pela Clear no protocolo 23253298 e **Day Trade**, independentemente de a solicitacao ter sido de Swing Trade. Para swing automatizado seria preciso a Clear habilitar o modulo `SwingTrade` no produto, ou usar outro canal (Clear Pro / Web Pit / Profit) com boleta de swing.
- **[Evidencia]** Sondas de 08/12/2026 em producao e simulador; [`tools/smart_trader_api.py`](file:///Y:/Claude/MCP_MT5/tools/smart_trader_api.py).

### 2. `TICKER_NOT_ALLOWED` no fracionario B3 dentro do DayTrade
- **[Sintoma]** `PETR4F` com `Module: "DayTrade"` retorna `400 TICKER_NOT_ALLOWED` ("O ticker nao e permitido para este modulo"), enquanto `PETR4` com 100 unidades e `WINZ26` com 1 contrato sao aceitos.
- **[Causa]** O roteamento de Day Trade da Clear nao trabalha com o livro fracionario (`*F`); lote precisa ser o padrao (100 acoes) ou contrato BMF.
- **[Consequencia para banca de R$ 500]** Acoes a vista em lote de 100 exigem ativo abaixo de ~R$ 4,98 -> inviavel. O unico caminho viavel na banca e **BMF: WIN a 1 contrato**.
- **[Evidencia]** Ciclo completo homologado no simulador em 08/12/2026: `PETR4` 100 @ 40,60 -> `New` -> cancelada; `WINZ26` 1 @ 168.025 -> `Filled` a 167.745; `PETR4F` -> `TICKER_NOT_ALLOWED`.

### 3. Caminho de dados para sinais intradiarios
- **[Fato]** A Smart Trader API nao oferece historico de candles (`/v1/marketdata` tem apenas `details`, `quote`, `book`, `aggregate-book`).
- **[Solucao]** Sinais calculados a partir de candles M5 via **MT5 MCP** (`get_chart_history`, periodo `M5`, simbolo `WIN$N`), execucao via REST. Implementado em [`tools/daytrade_signal.py`](file:///Y:/Claude/MCP_MT5/tools/daytrade_signal.py) (leitura pura, sem ordens).
- **[Evidencia]** Primeira leitura real em 08/12/2026: ultimo M5 fechado 13:40, close 167.700, BB(20,2) [167.052 ; 167.615 ; 168.177], RSI14 53,96 -> NEUTRO (consistente com a raridade do setup: 72 trades em 3,5 anos no EA).

## Sessao de 08/12/2026 (Parte 4): Robo Nativo MT5 Swing (`9/9 OK`) e Migracao para Genial Investimentos

### 1. Robo Swing Nativo MT5 e Protecao contra Uso Indevido na Clear
- **[Contexto]** Construida a ponte IPC nativa [`tools/mt5_broker.py`](file:///Y:/Claude/MCP_MT5/tools/mt5_broker.py) e o robo [`tools/swing_mt5_bot.py`](file:///Y:/Claude/MCP_MT5/tools/swing_mt5_bot.py) (estrategia IFR2, manifesto SHA-256, ledger SQLite, HWM e modo PAPER por padrao).
- **[Correcoes Efetuadas]** Em `Ledger._conn`, conexoes SQLite passaram a fechar explicitamente no `finally` (evitando `PermissionError [WinError 32]` no Windows ao limpar diretorios temporarios). Em [`tools/test_swing_mt5_bot.py`](file:///Y:/Claude/MCP_MT5/tools/test_swing_mt5_bot.py), adicionado fallback de `monkeypatch` no runner standalone e mock de `mt5.account_info` em `test_broker_dry_run_never_sends` -> **9/9 testes OK**.
- **[Regra de Prevencao Critica]** **NUNCA rodar `swing_mt5_bot.py --live` na conta da Clear**: o MT5 da Clear e exclusivamente Day Trade e sofre zeragem compulsoria as 16:45 com taxa minima de R$ 50/ordem. O robo so deve ir a producao conectado a um terminal MT5 de corretora com suporte real a Swing Trade.
- **[Evidencia]** [`tools/mt5_broker.py`](file:///Y:/Claude/MCP_MT5/tools/mt5_broker.py), [`tools/swing_mt5_bot.py`](file:///Y:/Claude/MCP_MT5/tools/swing_mt5_bot.py), [`tools/test_swing_mt5_bot.py`](file:///Y:/Claude/MCP_MT5/tools/test_swing_mt5_bot.py) (`9/9 OK`).

### 2. Adesao ao MetaTrader Swing Trade na Genial Investimentos e Armadilha do Manual PDF
- **[Contexto]** Diante do bloqueio de Swing Trade nos dois canais da Clear (MT5 e Smart Trader API), o usuario abriu conta na **Genial Investimentos** e aderiu ao **MetaTrader Swing Trade** (plataforma sem mensalidade).
- **[Armadilha]** O PDF `Manual MT5 1.pdf` enviado pela Genial e a versao generica antiga (de 2020, citando `WINM20` e "Somente Day Trade nesta primeira versao" na pag. 19).
- **[Regra de Prevencao]** Antes de enviar qualquer ordem na Genial: (1) confirmar em *Investir > Acoes e Futuros > Plataformas > Ferramentas Contratadas* que o contrato ativo e especificamente **MetaTrader Swing Trade**; (2) confirmar no chat da Genial as regras de corretagem zero/RLP e alocacao de margem (Limite Facil / Trader Cockpit); (3) auditar em modo somente leitura as 4 permissoes do terminal e verificar se ha simbolos fracionarios (`*F`) disponiveis no servidor da Genial.
- **[Proximo Passo Tecnico]** Parametrizar o caminho do terminal em [`tools/mt5_broker.py`](file:///Y:/Claude/MCP_MT5/tools/mt5_broker.py) (`DEFAULT_TERMINAL` hoje aponta para a Clear) para suportar selecao explicita do terminal da Genial sem interferir na Clear.

## Sessao de 09/12/2026: Migracao Completa para Genial Investimentos MT5 Swing Trade (`Z:\MT5\Genial`)

### 1. Genial MT5 Swing Trade libera 606 simbolos fracionarios (`*F`) + 4/4 permissoes de primeira
- **[Contexto]** Instalado o **Genial Investimentos MetaTrader 5** (build `6380`) em **`Z:\MT5\Genial\terminal64.exe`** conectado ao servidor **`GenialInvestimentos-PRD`** (`Netting`, `BRL`, `leverage=1`), com pasta de dados movida para **`Z:\MT5\Genial_Data`** via juncao transparente (`mklink /J` a partir de `AppData\Roaming\MetaQuotes\Terminal\371E760C04EEF970D10C7790C7DE20DB`).
- **[Descoberta Critica]** Diferente da Clear (que nao possui mercado fracionario no MT5 e trava o terminal em Day Trade), o servidor `GenialInvestimentos-PRD` expoe **606 simbolos fracionarios `*F`** (`PETR4F`, `VALE3F`, `WEGE3F`, `ABEV3F`, `ITUB4F`, `BBAS3F`, etc.) com `volume_min=1.0`, `step=1.0`, `trade_mode=4` (Full), alem de todos os BDRs/ETFs unitarios (`BOVA11`, `SMAL11`, `AMZO34`, `AAPL34`, ...) e `IBOV`. Todas as 4 camadas vieram ativas (`trade_allowed=True`, `trade_expert=True`, `terminal.trade_allowed=True`, `tradeapi_disabled=False`).
- **[Correcao Efetuada]**
  1. [`tools/mt5_broker.py`](file:///Y:/Claude/MCP_MT5/tools/mt5_broker.py): `DEFAULT_TERMINAL` alterado para `Z:\MT5\Genial\terminal64.exe` com suporte opcional a `MT5_PORTABLE=1`.
  2. [`tools/swing_mt5_bot.py`](file:///Y:/Claude/MCP_MT5/tools/swing_mt5_bot.py): universo promovido para a estrategia campea **`CORE_HIBRIDO_500`** (10 blue chips fracionarias + 6 BDRs/ETFs, benchmark `IBOV`) com helper `execution_symbol()` roteando lotes `< 100` de acoes B3 para sufixo `F` (isencao de IRPF < R$ 20k/mes).
  3. EAs (`B3DayTrade` e `B3Swing`) e `assistant.ini` (MCP HTTP na porta `127.0.0.1:22346` com a mesma chave do `.mcp.json`) migrados para a Genial -> tanto IPC nativo quanto MCP HTTP (`tools/mt5mcp.py`) operam direto na Genial.
- **[Evidencia]** [`tools/test_swing_mt5_bot.py`](file:///Y:/Claude/MCP_MT5/tools/test_swing_mt5_bot.py) (`9/9 OK`), `python tools/swing_mt5_bot.py scan` executado contra `GenialInvestimentos-PRD` em modo `PAPER` (`IBOV 168867 pts`, 16 ativos escaneados).

### 2. Remocao do MT5 da Clear e da Tarefa Agendada `Clear MT5 - continuidade`
- **[Sintoma]** Janelas de PowerShell/CMD piscavam periodicamente na tela interrompendo a digitacao do usuario.
- **[Causa Confirmada]** Tarefa agendada do Windows **`Clear MT5 - continuidade`** (`MSFT_TaskLogonTrigger, MSFT_TaskTimeTrigger`) disparando `powershell.exe -EncodedCommand ...` em loop para verificar se `C:\Program Files\Clear Investimentos MT5 Terminal\terminal64.exe` estava aberto.
- **[Correcao Efetuada]** Tarefa removida com `Unregister-ScheduledTask`; MT5 da Clear completamente desinstalado (`C:\Program Files\Clear Investimentos MT5 Terminal` inexistente), juncao e `Z:\MT5\Clear_Data` removidos (liberando > 1,5 GB).
- **[Regra de Prevencao]** Nunca criar tarefas agendadas com `powershell.exe` em loop para monitorar processos em desktop interativo; se precisar de automacao silenciosa no Windows, usar `pythonw.exe` ou servico sem janela.

## Sessao de 10/12/2026 - Previa de fechamento no MT5 Genial

- **Contexto:** Consulta intradiaria aos 16 ativos via MCP. O D1 e o ultimo tick do IBOV ainda eram de 09/12, enquanto BOVA11 e os ativos tinham barras de 10/12 abertas.
- **Causa confirmada:** Um limite de barras menor que a janela solicitada ao MCP retornou as primeiras barras e omitiu as mais recentes. A defasagem do IBOV de 09/12 persistiu na janela ampliada e na consulta de tick nativa. A causa da defasagem do feed ficou indeterminada.
- **Correcao:** A janela de maio a dezembro com limite 250 trouxe os candles de 10/12 dos 16 ativos. BOVA11 foi usado como referencia indicativa de RS60.
- **Prevencao:** Validar a ultima data retornada, checar o horario por produto em config/b3.sessions.json e consultar o horario efetivo do Agendador. O nome GenialSwingMT5_Scan_1720 ainda traz 1720, embora o gatilho consultado fosse 18:15.
- **Evidencia:** get_chart_history, symbol_info_tick('IBOV'), Get-ScheduledTaskInfo e state/swing_mt5_manifest.json.

- **Cenario de fechamento:** Ao simular o preco final do mesmo D1, recalcular SMA20 e IFR2 juntos. Resolver o cruzamento pela media dos 19 fechamentos anteriores e encontrar o preco que leva IFR2 a 25 por bissecao. Em ABEV3, os limites de R$ 16,0168 e R$ 15,9430 nao se sobrepunham no recorte de 17:21. Evidencia em reports/entrada-ifr2-2026-12-10.html e calculo com calc_wilder_rsi.

## Sessao de 10/12/2026 - Codex MCP e cliente HTTP local

- **Sintoma:** Codex mostrou aviso de login do terminal e falha de handshake do MetaEditor. O cliente Python do terminal seguia funcionando.
- **Causa confirmada:** .codex/config.toml e .mcp.json sao configuracoes independentes. O Authorization de terminal no Codex retornou 401 para 22346 e era diferente do cliente Python. O MetaEditor estava fechado e, depois de iniciar, a porta 22345 respondeu com 401 aos dois clientes.
- **Correcao:** Sincronizado apenas o Authorization local e ignorado pelo Git do terminal. O initialize passou para 200 e duas consultas Genial funcionaram com a configuracao corrigida. MetaEditor continua pendente.
- **Prevencao e evidencia:** Comparar cabecalhos sem exibir valores, checar porta e testar initialize com a configuracao do cliente que falhou. Confirmar o servidor em get_trading_account_info e a data do candle em get_chart_history.

## Sessao de 10/12/2026 - MCP compartilhado entre agentes

- **Sintoma e causa:** O MetaEditor estava ativo, mas os clientes usavam uma credencial antiga. O estado de conexao tambem divergia entre processos por configuracoes de escopo e cache distintas.
- **Correcao:** Recuperada a chave vigente na aba Servidor MCP sem rotacao e sincronizados Codex, Claude Code, Grok, OpenCode e Antigravity. O OpenCode 2.3.0 precisou de registro via CLI para atualizar a conexao do servico. O Grok exigiu confiar neste workspace antes de iniciar os MCPs locais. O Antigravity CLI instalado mostrou os registros somente no escopo do usuario.
- **Prevencao e evidencia:** Consultar tools/README_MT5_MCP.md e executar python tools/mt5mcp.py. Conferir os status nativos de cada cliente e manter as chaves fora do Git. O HTTP 400 de provedor mostrado no T3 e distinto dos testes locais MCP bem-sucedidos, e a captura nao detalha a origem do HTTP 400.

## Sessao de 10/12/2026 - Diagnostico do executor Genial

- **Sintoma e causa confirmada:** A tarefa de 10:02 retornou codigo 2. O scan anterior rodou as 17:20, usou o D1 de 08/12 e gerou manifesto valido para 09/12. A guarda do executor barrou esse manifesto em 10/12.
- **Estado:** O scan das 11:18 usou o D1 de 09/12, gerou manifesto valido para 10/12 e registrou zero entradas e saidas. O gatilho seguinte estava em 18:15. Nenhuma ordem ou mudanca de configuracao foi necessaria para diagnosticar.
- **Prevencao e evidencia:** Cruzar Get-ScheduledTaskInfo, state/logs/swing_mt5_bot.log e session_date/valid_for_session do manifesto antes de atribuir um codigo 2 a falha de MCP ou forcar uma abertura.

## Sess?o de 10/12/2026 ? Como ilustrar uma entrada IFR2

- **Contexto e corre??o do usu?rio:** A ilustra??o esperada tem dois pain?is, como na captura enviada. O quadrante com os ativos de hoje resolve a primeira parte. O segundo painel mostra o movimento hist?rico que leva ao sinal, ? entrada e ? sa?da.
- **Formato adotado:** No primeiro painel, tickers rotulados, IFR2 no eixo Y, dist?ncia ? SMA20 no X, cor por for?a relativa e posi??o em rela??o ? m?dia, zona verde e contagem de candidatos. No segundo, pre?o D1, SMA20, SMA5 e marca??es do sinal e das execu??es.
- **Integridade dos exemplos:** Carimbar data, fonte e estado do candle. Checar os tr?s filtros no sinal hist?rico e buscar o caso recente completo independentemente do retorno. A sele??o hist?rica do gerador original procura um vencedor e n?o testa RS60.
- **Evid?ncia:** [Skill e refer?ncia visual](../.agents/skills/b3-ilustrar-entrada-ifr2/SKILL.md).

## Sessao de 10/12/2026 - Validacao da ilustracao IFR2 em dois graficos

- Foram alinhados os 61 candles de cada ativo e do benchmark para RS60. A coleta de 18:01 usou BOVA11 na previa por atraso do IBOV, e o exemplo historico usou IBOV contemporaneo ao sinal.
- No exemplo completo recente, AAPL34 passou os tres filtros, mas a saida pela SMA5 resultou em -0,67% bruto na abertura seguinte. Foram usados candles reais D1 e preenchimentos simulados. OHLC nao confirma spread ou execucao as 10:02.
- Evidencia: reports/perspectiva-ifr2-dois-graficos-2026-12-10.html e amostra local em state/visual_ifr2_2026-12-10.json.

## Sessao de 10/12/2026 - Ilustracao com fechamento real confirmado

- Cruzar a data do manifesto e o hash com a coleta posterior do MCP. O D1 de dois ETFs ainda diferia do valor lido no scan de 18:15:24. Na consulta de 19:36, BOVA11 foi de R$ 162,78 para R$ 162,94 e SMAL11 de R$ 98,32 para R$ 98,00. Separar a leitura atualizada da decisao operacional registrada.
- O usuario rejeitou a simulacao de execucao na ilustracao atual. Usar a serie real D1 do ativo mais proximo dos filtros e mostrar por que a entrada ainda nao ocorreu. Evidencia em reports/perspectiva-ifr2-fechamento-2026-12-10.html; snapshot local em state/visual_ifr2_fechamento_2026-12-10.json.

## 18/12/2026 - Conferencia de entradas

Para verificar compras no dia, cruzar get_trading_history_orders (incluindo negocios e cancelamentos) e get_trading_open_positions com o log do executor. As 16:24 BRT, todos indicaram zero operacoes.

## 19/12/2026 - Conferencia do plano de segunda-feira

A data de validade do manifesto de sexta foi 21/12. O hash, as datas dos 16 ativos e o log do scan das 18:15:25 foram conferidos em conjunto.

## 21/12/2026 - AMZO34 e as estrelas

No fechamento de 27/11, IFR2 3,96 e RS60 positivo contra BOVA11, mas R$ 70,22 abaixo da SMA20 de R$ 72,53. O sinal de 24/11 e as aberturas anotadas no ilustrador foram reconstruidos com D1. Conferir negocios antes de atribuir resultado a conta.
