---
name: b3-ilustrar-entrada-ifr2
description: Ilustra em dois gráficos a perspectiva de compra do swing IFR2 na B3 com dados reais do mercado e um exemplo histórico anotado. Use quando o usuário pedir para visualizar onde o robô entraria ou o que precisa acontecer para comprar.
---

# Perspectiva visual de compra com IFR2

Use os dois painéis da [referência visual](assets/referencia.png), empilhados e com títulos, eixos e legendas próprios. Confira o estado da sessão e as regras no código vigente antes de escolher os dados. Priorize o MCP da Genial ou um manifesto recente com a data do último candle validada.

## 1. Onde os ativos estão agora

- Plote todo o universo apurado. Use a distância percentual do preço à SMA20 no eixo horizontal e o IFR2 de 0 a 100 no vertical. Identifique os tickers junto aos pontos, com deslocamentos ou linhas-guia para evitar sobreposição.
- Trace as linhas de distância zero e IFR2 25. Sombreie o quadrante inferior direito em verde e explicite dentro dele os três filtros simultâneos, preço acima da SMA20, IFR2 abaixo de 25 e RS60 positivo.
- Use azul para ativos com preço acima da média e RS60 positivo que ainda aguardam sobrevenda, laranja para força relativa positiva abaixo da média e cinza para RS60 zero ou negativo. Destaque separadamente quem cumpre os três filtros. Mostre a contagem no título ou subtítulo e indique qualquer símbolo sem dados atuais.
- Informe data, hora, fonte e benchmark do RS60. Marque a fotografia como **prévia intradiária** se o D1 estiver aberto. Se usar BOVA11 por defasagem do IBOV, nomeie o ETF na legenda. Diferencie candidatos pelos indicadores de entradas efetivamente planejadas.

## 2. Como seria a entrada e a saída

Quando o usuário pedir a leitura mais recente com dados reais ou rejeitar simulações, mantenha o segundo painel com o histórico observado do ativo em foco, preço, SMA20 e SMA5. Anote sinais verificáveis e execuções confirmadas, quando houver. Se o ativo ainda estiver fora da zona, mostre o filtro que falta.

- Mostre um caso histórico real e recente em um gráfico de preço D1, com SMA20 laranja tracejada e SMA5 azul pontilhada. Anote separadamente o candle do sinal, a próxima abertura, o gatilho de saída e o preço de execução. Use a configuração vigente para classificar a saída, incluindo o limite de dias quando aplicável.
- Só apresente um caso como sinal da estratégia se conseguir verificar SMA20, IFR2 e RS60 com dados contemporâneos ao sinal. Use o caso completo mais recente que puder validar, seja qual for o resultado. Rotule a operação como **exemplo simulado com dados reais** se as execuções forem estimadas. Identifique retorno bruto ou líquido conforme o cálculo e os custos incorporados.
- Aproveite `tools/build_entry_perspective_chart.py` como referência de composição. Revise a data do manifesto e a seleção do exemplo antes de reutilizá-lo. O script histórico procura uma operação vencedora e a seleção original não validava RS60.

Mostre os gráficos no próprio chat quando houver visualização disponível. Termine com uma leitura curta sobre o que ainda falta para uma compra no cenário atual. Se alguma série necessária estiver indisponível, sinalize a limitação no painel correspondente. Trate a captura de referência como guia visual histórico.
