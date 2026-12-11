# BOT 8 Paper Lab — Gate.io Paper-Trading Simulator

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Ko-fi](https://img.shields.io/badge/Ko--fi-williandev-ff5e5b?logo=ko-fi&logoColor=white)](https://ko-fi.com/williandev)

**Experimental prototype** — a paper-trading simulator inspired by the Grid/basket management observed in the history of the BOT 8 G Trader EA. It does **not** contain the original MQ4 code, does **not** replicate the bot's unknown entry logic, and never sends real orders.

## Features

- Virtual US$100 account trading Gate.io **Futures** (`BTC_USDT`…) and **TradFi** (`TF:EURUSD`, `TF:XAUUSD`…) via public market data only — no API keys required.
- Grid management: 1.2% adverse spacing, notional adds of US$10 / US$15 / US$22.50 (1.5x), max 3 levels and US$60 per asset.
- Synthetic US$200 notional cap; 15% peak-equity drawdown locks the simulation until reset.
- Simulated fees (0.05%/side) and slippage (0.02%); experimental EMA 9/35 signal on closed candles (5m futures / 15m TradFi).
- React dashboard to pick assets, enable/disable the bot and track positions.

## Stack

- **Backend** — Python ≥3.10, FastAPI, SQLite (`backend/app.py`, `backend/paper.sqlite3`)
- **Frontend** — React 18 + Vite (`frontend/`)
- **Process management** — PM2 (`ecosystem.config.cjs`)

## Run (Linux server)

Requires Python ≥3.10, Node.js ≥20, npm and PM2:

```bash
npm install -g pm2   # if not installed
./install_linux.sh
pm2 start ecosystem.config.cjs
pm2 save
pm2 logs gate-paper-api
```

Dashboard listens on **127.0.0.1:5173**, API on **127.0.0.1:8008**. For remote access use an SSH tunnel or an authenticated HTTPS proxy — never expose the ports directly. The bot starts **PAUSED**: pick available assets and enable it in the panel. Run a **single** API instance in PM2 (no cluster mode).

## Configuration

No secrets or API keys are needed — only public Gate.io GET endpoints (candles/catalogs) are queried. There is no `.env` file to configure. All tunables (grid spacing, adds, caps) live in the backend code/settings.

## Project structure

```
├── backend/               # FastAPI app + SQLite paper ledger
├── frontend/              # React/Vite dashboard
├── ecosystem.config.cjs   # PM2 config
├── install_linux.sh       # Linux setup script
└── WINDSURF_PROMPT.md     # AI dev prompt for this project
```

## Known limitations

- CFD, spread, swap, funding, real fees, contract multiplier and liquidation are **not** faithfully reproduced — simulated results are not profit forecasts.
- Simplified execution model: not a real paper exchange nor a validated backtest.
- Stale/incomplete feeds block new operations; calendar/session differences need refinement.
- Basic checks: `python3 -m compileall -q backend`, `cd frontend && npm run build`, `curl http://127.0.0.1:8008/api/status`, `curl http://127.0.0.1:8008/api/markets`.

Official technical references: [Gate Futures API v4](https://www.gate.com/docs/developers/apiv4/en/futures/) · [Gate CFD API](https://www.gate.com/docs/developers/apiv4/en/cfd/)

## ☕ Support this project

This project is open-source and free. If it helped you, consider supporting —
it helps keep development going and new bots coming.

[![Ko-fi](https://ko-fi.com/img/githubbutton_sm.svg)](https://ko-fi.com/williandev)

**Crypto donations**

| Coin | Address |
|-------|----------|
| Solana (SOL) | `G72iZdL88jHPgU3N2nPACVea9vrXJnMPBEwFp7MKg1S3` |
| Ethereum (ETH) | `0x9B61b863a3B88feCb98F7530e6Caf7D620a35E6f` |
| Bitcoin (BTC) | `bc1qc7ds7jtypuc9tu09x8txvx5pfxaap8qtae7at7` |

**Contact:** willianfcamara.dev@gmail.com

---

# BOT 8 Paper Lab — Simulador Paper-Trading Gate.io

**Protótipo experimental** — simulador de paper-trading inspirado no gerenciamento Grid/cestas observado no histórico do BOT 8 G Trader EA. **Não contém o MQ4 original**, não replica a lógica desconhecida de entrada do robô e nunca envia ordens reais.

## Features

- Conta virtual de US$100 operando futuros da Gate.io (`BTC_USDT`…) e TradFi (`TF:EURUSD`, `TF:XAUUSD`…) apenas com dados públicos — sem chaves de API.
- Gerenciamento de grade: espaçamento de 1,2% contra a posição, aportes nocionais de US$10 / US$15 / US$22,50 (1,5x), máximo 3 níveis e US$60 por ativo.
- Teto nocional sintético de US$200; drawdown de 15% do pico de equity trava a simulação até reset.
- Taxas simuladas (0,05%/lado) e slippage (0,02%); sinal experimental EMA 9/35 em candles fechados (5m futuros / 15m TradFi).
- Dashboard React para escolher ativos, ligar/desligar o bot e acompanhar posições.

## Stack

- **Backend** — Python ≥3.10, FastAPI, SQLite (`backend/app.py`, `backend/paper.sqlite3`)
- **Frontend** — React 18 + Vite (`frontend/`)
- **Processos** — PM2 (`ecosystem.config.cjs`)

## Como rodar (Linux)

Requer Python ≥3.10, Node.js ≥20, npm e PM2:

```bash
npm install -g pm2   # caso ainda não tenha
./install_linux.sh
pm2 start ecosystem.config.cjs
pm2 save
pm2 logs gate-paper-api
```

O painel escuta **127.0.0.1:5173** e a API **127.0.0.1:8008**. Para acesso remoto use túnel SSH ou proxy HTTPS com autenticação — não exponha as portas diretamente. O bot inicia **PAUSADO**: escolha ativos disponíveis e habilite no painel. Utilize **uma única instância** da API no PM2 (sem modo cluster).

## Configuração

Não há segredos nem chaves de API — só endpoints GET públicos da Gate.io (candles e catálogos) são consultados. Não existe `.env` para configurar. Todos os ajustes (espaçamento da grade, aportes, tetos) ficam no código/configurações do backend.

## Estrutura do projeto

```
├── backend/               # App FastAPI + ledger SQLite paper
├── frontend/              # Dashboard React/Vite
├── ecosystem.config.cjs   # Config do PM2
├── install_linux.sh       # Script de instalação no Linux
└── WINDSURF_PROMPT.md     # Prompt de IA para este projeto
```

## Limitações conhecidas

- CFD, spread, swap, funding, taxas reais, multiplicador de contrato e liquidação **não** são reproduzidos com fidelidade — resultados simulados não são previsão de lucro.
- Modelo de execução simplificado: não é uma bolsa paper real nem um backtest validado.
- Feed parado/incompleto bloqueia novas operações; diferenças de calendário/sessão precisam de refino.
- Testes básicos: `python3 -m compileall -q backend`, `cd frontend && npm run build`, `curl http://127.0.0.1:8008/api/status`, `curl http://127.0.0.1:8008/api/markets`.

Fontes técnicas oficiais: [Gate Futures API v4](https://www.gate.com/docs/developers/apiv4/en/futures/) · [Gate CFD API](https://www.gate.com/docs/developers/apiv4/en/cfd/)

## ☕ Apoie o projeto

Este projeto é open-source e gratuito. Se ele te ajudou, considere apoiar —
ajuda a manter o desenvolvimento e novos bots chegando.

[![Ko-fi](https://ko-fi.com/img/githubbutton_sm.svg)](https://ko-fi.com/williandev)

**Doações em cripto**

| Moeda | Endereço |
|-------|----------|
| Solana (SOL) | `G72iZdL88jHPgU3N2nPACVea9vrXJnMPBEwFp7MKg1S3` |
| Ethereum (ETH) | `0x9B61b863a3B88feCb98F7530e6Caf7D620a35E6f` |
| Bitcoin (BTC) | `bc1qc7ds7jtypuc9tu09x8txvx5pfxaap8qtae7at7` |

**Contato:** willianfcamara.dev@gmail.com
