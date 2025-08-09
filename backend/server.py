"""
Servidor WebSocket minimalista con FastAPI para el boilerplate de presencia y movimiento por salas.

- Endpoint WS: ws://localhost:8000/ws
- CORS: habilitado para Vite en http://localhost:5173 durante desarrollo.
- Heartbeat: ping/pong para keep-alive y medición de RTT; reconexión a cargo del cliente.
- Protocolo: maneja 'name', 'join_room', 'leave_room', 'move', 'ping', 'pong'.
- Gestión de estado y broadcasts: delegada en ConnectionManager (ver backend/manager.py).

Uso rápido (dev):
    uvicorn backend.server:app --reload
Notas:
- Tiempo de espera de recepción = PING_INTERVAL + PONG_TIMEOUT.
- Fallos puntuales de envío/recepción se ignoran o limpian sin excepciones no controladas.
"""
from __future__ import annotations
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
import json
import uuid
import asyncio
try:
    # When run as module 'backend.server'
    from .manager import ConnectionManager  # type: ignore
except Exception:
    # When run with cwd=backend (module 'server')
    from manager import ConnectionManager  # type: ignore

app = FastAPI()

# CORS: permitir Vite en 5173 durante desarrollo (ajusta en producción si cambia el origen)
origins = [
    "http://localhost:5173",
    "http://127.0.0.1:5173",
]
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

manager = ConnectionManager()

# Intervalo entre pings de keep-alive/RTT (segundos)
PING_INTERVAL = 15  # segundos
# Margen adicional de espera para recibir 'pong' antes de considerar la conexión inactiva
PONG_TIMEOUT = 10

async def send_json(ws: WebSocket, payload: dict):
    """Envía un diccionario como texto JSON al WebSocket dado.

    Centraliza la serialización para facilitar instrumentación o logging si se necesita.
    """
    await ws.send_text(json.dumps(payload))

@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    """Endpoint principal de WebSocket.

    Flujo:
    1) Acepta la conexión y registra un client_id.
    2) Lanza una tarea de heartbeat que envía 'ping' cada PING_INTERVAL.
    3) Bucle de recepción con timeout PING_INTERVAL + PONG_TIMEOUT:
       - 'pong': se ignora (indica conexión viva).
       - 'ping': eco inmediato con 'pong' (permite medición de RTT en cliente).
       - 'name' | 'join_room' | 'leave_room' | 'move': se delega en ConnectionManager.
       - Otros tipos: se ignoran.
    4) Limpieza en desconexión o timeout: cancelar heartbeat y eliminar cliente.
    """
    await websocket.accept()
    client_id = str(uuid.uuid4())
    manager.add_client(client_id, websocket)

    # Tarea de heartbeat
    async def heartbeat():
        """Envía 'ping' periódico para mantener viva la conexión y permitir medición de RTT.

        Cualquier excepción (p.ej., socket cerrado) termina silenciosamente la tarea.
        """
        while True:
            try:
                await asyncio.sleep(PING_INTERVAL)
                await send_json(websocket, {"type": "ping", "ts": asyncio.get_event_loop().time()})
            except Exception:
                break

    hb_task = asyncio.create_task(heartbeat())

    try:
        while True:
            # Espera cualquier mensaje del cliente. El timeout combina ping interval + margen de 'pong'.
            text = await asyncio.wait_for(websocket.receive_text(), timeout=PING_INTERVAL + PONG_TIMEOUT)
            try:
                data = json.loads(text)
            except json.JSONDecodeError:
                continue

            typ = data.get("type")
            if typ == "pong":
                # cliente sigue vivo
                continue
            elif typ == "ping":
                # eco para medición de RTT del cliente (se devuelve el mismo 'ts' si vino)
                try:
                    ts = data.get("ts")
                except Exception:
                    ts = None
                await send_json(websocket, {"type": "pong", "ts": ts})
                continue
            elif typ == "name":
                await manager.set_name(client_id, data.get("username"))
            elif typ == "join_room":
                room = data.get("room") or "lobby"
                await manager.join_room(client_id, room)
            elif typ == "leave_room":
                await manager.leave_room(client_id)
            elif typ == "move":
                await manager.move(client_id, data.get("position") or {})
            else:
                # ignorar tipos desconocidos
                pass
    except (WebSocketDisconnect, asyncio.TimeoutError):
        # Desconexión limpia o timeout de inactividad; se procede a limpiar
        pass
    finally:
        # limpieza: detener heartbeat y retirar al cliente de su sala si aplica
        hb_task.cancel()
        await manager.remove_client(client_id)
