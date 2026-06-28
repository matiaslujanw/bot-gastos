#!/usr/bin/env bash
# Atajo para correr el bot: activa el entorno virtual y lo arranca.
# Uso:  ./run.sh
cd "$(dirname "$0")"
source .venv/bin/activate
python bot.py
