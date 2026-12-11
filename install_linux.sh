#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
command -v python3 >/dev/null || { echo 'Instale Python3'; exit 1; }
command -v npm >/dev/null || { echo 'Instale Node.js/npm'; exit 1; }
command -v pm2 >/dev/null || { echo 'Instale PM2: npm install -g pm2'; exit 1; }
python3 -m venv backend/.venv
backend/.venv/bin/python -m pip install --upgrade pip
backend/.venv/bin/python -m pip install -r backend/requirements.txt
(cd frontend && npm install && npm run build)
echo 'Instalado. Execute: pm2 start ecosystem.config.cjs && pm2 save'
echo 'API 127.0.0.1:8008 | UI 127.0.0.1:5173 (acesso LOCAL)'
