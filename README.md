# WebSockets Boilerplate

Boilerplate minimal para WebSockets con servidor FastAPI (Python) y cliente Vite + Vue. Demuestra nombre de usuario, presencia, movimiento en cuadrícula, salas e heartbeats/reconexión.

## Estructura del proyecto

```
websocket/
├── backend/
│   ├── requirements.txt        # Dependencias Python (FastAPI/uvicorn)
│   ├── server.py               # Servidor FastAPI con WS en /ws (salas, ping/pong)
│   ├── manager.py              # Gestión de conexiones, salas y broadcast
│   └── tests/
│       ├── test_ws_client.py       # Test de handshake básico
│       └── test_rooms_isolation.py # Test de aislamiento por salas
└── frontend/
   ├── index.html
   ├── package.json
   ├── vite.config.js
   └── src/
      ├── main.js
      ├── App.vue                 # UI: nombre, salas, movimiento, estado, RTT
      └── useWs.js                # Composable con lógica WS y heartbeats
```

## Puertos (desarrollo)
- Servidor WS (FastAPI/uvicorn): ws://localhost:8000/ws
- Cliente (Vite): http://localhost:5173

## Arranque rápido
1) Servidor WS (Python):
```bash
cd backend
python -m venv .venv && . .venv/bin/activate   # opcional si no tienes venv
pip install -r requirements.txt
uvicorn server:app --host 0.0.0.0 --port 8000   # desde backend/
# o desde la raíz del repo:
# uvicorn backend.server:app --host 0.0.0.0 --port 8000
```

2) Cliente (Vite + Vue):
```bash
cd frontend
npm install
npm run dev
```

3) Uso:
- Abre http://localhost:5173 en dos pestañas.
- Escribe tu nombre, elige una sala y muévete con flechas.
- Los eventos se limitan a la sala actual; reconexión automática ante caídas.

## Tests rápidos (opcionales)
```bash
cd backend
python -m pip install -r requirements.txt  # si no lo hiciste antes
python tests/test_ws_client.py          # handshake básico
python tests/test_rooms_isolation.py    # aislamiento por salas
```

## Notas
- Para legacy, se activa `@vitejs/plugin-legacy` en `vite.config.js`.
- Si ves "Upgrade required": asegúrate de conectar a ws://localhost:8000/ws y que el servidor FastAPI esté en marcha.

## Licencia
MIT
 
## Arranque combinado (opcional)

Desde la raíz del proyecto puedes levantar ambos con un solo comando (sin instalar dependencias en la raíz). La primera vez crea el entorno del backend:

```bash
# 1) preparar entorno backend la primera vez
cd backend && python -m venv .venv && . .venv/bin/activate && pip install -r requirements.txt && cd ..

# 2) desde la raíz (esto usa npx y no crea node_modules en la raíz)
npm run dev:all
```

Esto inicia:
- Backend en http://localhost:8000 (uvicorn con --reload si posible)
- Frontend en http://localhost:5173 (Vite)