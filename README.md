# Bot de gastos para Telegram

Bot personal para llevar el control de gastos del mes. Le escribís en lenguaje
natural ("gasté 5000 en el súper, rubro comida") y lo guarda. Después le
consultás cuánto llevás, total por rubro, etc.

**Estado:** MVP de texto. Audio y fotos de tickets vienen después.

## Puesta en marcha

### 1. Crear el bot en Telegram
1. Abrí Telegram y buscá **@BotFather**.
2. Mandale `/newbot` y seguí los pasos (nombre + usuario que termine en `bot`).
3. Te va a dar un **token**. Guardalo.

### 2. Conseguir la API key de OpenRouter
1. Entrá a https://openrouter.ai y creá tu cuenta.
2. Andá a **Keys** (https://openrouter.ai/keys) y creá una. Guardala.
3. Cargá unos pocos dólares de crédito (el parseo de gastos cuesta centavos).
   El modelo por defecto es `anthropic/claude-haiku-4.5`; podés cambiarlo en el
   `.env` por cualquiera de https://openrouter.ai/models

### 3. Configurar el proyecto
```bash
cd /Users/matiaslujanw/Desarrollo/bot-telegram
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```
Editá `.env` y pegá tu `TELEGRAM_TOKEN` y tu `OPENROUTER_API_KEY`.
(Opcional pero recomendado: poné tu `ALLOWED_USER_ID` para que solo vos puedas
usar el bot. Tu ID te lo dice **@userinfobot** en Telegram.)

### 4. Correrlo
```bash
source .venv/bin/activate
python bot.py
```
Andá a tu bot en Telegram, mandale `/start` y empezá a cargar gastos.

## Comandos
- Escribir un gasto → lo guarda (ej: «3 lucas en birra, subilo a vicios»)
- `/total` — total gastado este mes
- `/resumen` — desglose por rubro del mes
- `/rubro <nombre>` — total de un rubro (ej: `/rubro vicios`)
- `/ultimos` — últimos gastos cargados (con sus id)
- `/borrar <id>` — borrar un gasto
- `/ayuda` — ayuda

## Próximos pasos
- [ ] Notas de voz (transcribir audio → mismo flujo)
- [ ] Fotos de tickets (leer monto/comercio con visión)
- [ ] Resumen automático fin de mes

## Deploy 24/7 en Railway

El repo ya está listo para Railway (`Procfile`, `.python-version`).

1. Entrá a https://railway.app y logueate con GitHub.
2. **New Project → Deploy from GitHub repo →** elegí `bot-gastos`.
3. En **Variables**, cargá las mismas claves del `.env`:
   `TELEGRAM_TOKEN`, `OPENROUTER_API_KEY`, `OPENROUTER_MODEL`, `ALLOWED_USER_ID`.
4. Para que los gastos persistan, agregá un **Volume** montado en `/data` y
   seteá la variable `DB_PATH=/data/gastos.db`.
5. Railway arranca el proceso `worker` (`python bot.py`). Mirá los logs hasta
   ver `Application started`.

⚠️ Solo puede haber **una** instancia del bot corriendo a la vez (Telegram lo
exige). Si lo desplegás, apagá el que corras en tu compu.
