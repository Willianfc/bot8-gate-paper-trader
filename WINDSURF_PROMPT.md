# PROMPT PARA O WINDSURF — BOT 8 PAPER LAB

Você é um engenheiro sênior de sistemas de trading quantitativo. Trabalhe NESTE REPOSITÓRIO, preservando a arquitetura existente. Primeiro leia README.md, backend/app.py, frontend/src/main.jsx e ecosystem.config.cjs. Crie `docs/PLANO_REFINAMENTO.md` com diagnóstico, decisões e checklist antes de alterar a estratégia. Faça a implementação incrementalmente, adicionando testes.

## Objetivo
Construir e estabilizar um simulador **100% PAPER** na Gate.io, com preços públicos atuais de contratos futuros USDT e TradFi (Forex, ouro, prata) quando os símbolos constarem no catálogo público. Backend Python/FastAPI, frontend React/Vite, persistência SQLite, Linux + PM2, **sem Docker**. Iniciar com US$ 100 virtuais, limite nocional absoluto de US$ 200 (2x), sem contas reais e sem chaves de negociação.

## Regras inegociáveis
1. **Nunca enviar ordens reais.** Não introduzir chamadas POST/PUT/DELETE à API da Gate, nem endpoints de execução privada. Toda ordem fica no SQLite. Não adicionar fluxo de live trading.
2. **Não inventar disponibilidade.** Descobrir símbolos e status nos endpoints Gate; Forex/metal `TF:EURUSD`, `TF:XAUUSD` etc. só podem ser selecionados se retornados como abertos. Se feed falhar, parar novas entradas e sinalizar claramente no painel; não usar dado antigo como cotação atual.
3. Exposição total máxima US$ 200 e 2x do saldo inicial; quando patrimônio cair, também verificar margem disponível e frear risco. Posições long/short e cestas por símbolo devem ser contabilizadas de forma auditável. Bloqueio de DD 15% com reset manual e registro de eventos.
4. O BOT 8 original é proprietário e sua primeira regra de entrada NÃO foi descoberta. Não afirmar que EMA 9/35 é a estratégia original. Reconstruir grid observado de ~25 pips em forex e progressão histórica 2x apenas como opções EXPERIMENTAIS, não como padrão para US$100; manter padrão 1,5x, 3 níveis e limites de exposição.
5. Sem expor API na internet sem autenticação, TLS e proxy. Proteger endpoints mutáveis e mostrar claramente PAPER no painel.

## Prioridades de engenharia
P0: executar `python -m compileall backend`, `npm run build`, iniciar e verificar `/api/status`, `/api/markets`, `/api/equity`; adicionar testes unitários determinísticos para PnL, fees, lot sizing, stop de risco, limites de exposição e recuperação após restart; validar importações e política SQLite WAL.
P0: separar módulos `market_data`, `strategy`, `risk`, `paper_broker`, `persistence`, `api`; usar relógio injetável e mocks dos feeds. Não negociar com candles sem timestamp válido; tratar fechamento de candle, gaps e latência; não reabrir repetidamente com o mesmo candle. Deduplicar sinais e preservar estado após reinício.
P1: TradFi Gate `/tradfi/symbols` e `/tradfi/symbols/{symbol}/klines` com consulta pública, 15m; futuros `/futures/usdt/contracts`, `/futures/usdt/candlesticks` 5m. Diferenciar instrumentos e escalas por preço, contrato e multiplicador. Para CFD, não supor que nocional proporcional ao preço equivale a lote MT5: modo sintético explicito e contratos mínimos, sessão, spread e swaps por verificar. Nunca exibir execução como se fosse fill real.
P1: contabilizar taxas de abertura/fechamento, spread/slippage, funding (futuros), swap (TradFi), equity, drawdown, lucro líquido, marcação a mercado, snapshots e gráfico; diferenciar números reais do feed de valores simulados. Documentar hipóteses e registrar erros da API.
P1: indicadores no dashboard: saldo, patrimônio, PnL realizado líquido, PnL aberto, exposição, max DD, win rate, profit factor, trades, cestas, cronologia de ordens, preços/fonte/data/hora e status de mercado; botões pausa, zerar posições virtuais e reset com confirmação.
P2: importar histórico do Myfxbook em CSV; testar hipóteses de sinal inicial e espaçamento 25 pips com lotes observados. Montar backtester cronológico sem look-ahead e relatórios por ativo/cenário; separar backtest de paper live.
P2: testes de desconexão, candles atrasados, crash/restart, retorno 429, timeout, mercado TradFi fechado, múltiplos pares correlacionados, risco de liquidação teórica e pico de exposição. Documentar resultados em `docs/VALIDACAO.md`.

## Critérios de aceite
- `./install_linux.sh` instala backend/frontend (sem Docker) e `pm2 start ecosystem.config.cjs` sobe exatamente uma instância de cada serviço.
- `/api/status` responde; mercado sem dados gera alerta e não cria ordens.
- Consultas somente públicas GET à Gate; buscas de código confirmam inexistência de envio de ordens.
- SQLite persiste após reiniciar PM2; no reset volta a US$100 virtuais.
- Não ultrapassa US$200 notional agregado em cenário testado e o DD trava.
- Painel mostra EURUSD / XAUUSD apenas se Gate retorná-los como ativos negociáveis no catálogo público.
- Entregar `docs/PLANO_REFINAMENTO.md`, `docs/VALIDACAO.md`, testes executáveis e lista de limitações remanescentes.

## Referências oficiais (checar documentação atual antes de mudar contratos)
- Gate futures: https://www.gate.com/docs/developers/apiv4/en/futures/
- Gate CFD/TradFi: https://www.gate.com/docs/developers/apiv4/en/cfd/

Comece pela inspeção do projeto e rode os testes. Não migre para execução real nem implemente credenciais de negociação.
