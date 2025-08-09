"""
Gestor de conexiones WebSocket para un demo de presencia/movimiento con salas.

Responsabilidades
- Mantener clientes en memoria: { id, username, room, position }.
- Gestionar uniones/salidas de salas y difundir eventos a los miembros.
- Difundir movimientos (x,y) en tiempo real.
- Exponer el estado inicial de una sala (state) y presencia (presence).
- Enviar eventos de join/leave para actualizaciones incrementales.

Protocolo de mensajes (JSON)
- name (c→s): { "type": "name", "username": string }
- join_room (c→s): { "type": "join_room", "room": string }
- leave_room (c→s): { "type": "leave_room" }
- state (s→c): { "type": "state", "room": string, "users": [ { "id", "username", "position": { "x","y" } } ] }
- move (c↔s): c→s { "type": "move", "position": { "x","y" } }; s→c { "type": "move", "id", "username", "position" }
- presence (s→c): { "type": "presence", "room", "users": [...] }
- join/leave (s→c): { "type": "join"|"leave", "id", "username" }

Notas
- Estado en memoria; no persistencia.
- Tolerancia a fallos puntuales de envío (best-effort).
- Sanitizado mínimo (coerción de ints en position).
"""

from __future__ import annotations
from typing import Dict, Set, Optional, Any
from fastapi import WebSocket

# Alias de tipos para legibilidad
Payload = Dict[str, Any]
Position = Dict[str, int]


class Client:
    """Representa un cliente WebSocket conectado.

    Atributos:
        ws: Conexión WebSocket asociada.
        username: Nombre visible del usuario (puede ser None hasta que se establezca).
        room: Sala actual a la que está unido el cliente (o None si no ha unido).
        position: Posición actual en la cuadrícula {"x": int, "y": int}.
    """
    def __init__(self, ws: WebSocket):
        self.ws = ws
        self.username: Optional[str] = None
        self.room: Optional[str] = None
        self.position: Dict[str, int] = {"x": 0, "y": 0}


class ConnectionManager:
    """Gestiona clientes y salas, y difunde eventos según el protocolo.

    Uso típico:
        - add_client(id, ws) al aceptar una conexión.
        - set_name(id, username) cuando el cliente envía 'name'.
        - join_room(id, room) y leave_room(id) para salas.
        - move(id, position) para difundir posiciones.
        - remove_client(id) al cerrar.
    """
    def __init__(self) -> None:
        # rooms: nombre -> conjunto de ids de cliente
        # clients: id -> Client
        self.rooms: Dict[str, Set[str]] = {}
        self.clients: Dict[str, Client] = {}

    async def send_json(self, ws: WebSocket, payload: Payload) -> None:
        """Envía un payload JSON a un WebSocket concreto.

        Args:
            ws: Conexión destino.
            payload: Diccionario serializable a JSON.
        """
        await ws.send_json(payload)

    async def broadcast_room(self, room: str, payload: Payload) -> None:
        """Difunde un payload a todos los clientes de una sala.

        Ignora silenciosamente fallos de envío individuales para no bloquear el resto.
        """
        for cid in list(self.rooms.get(room, set())):
            c = self.clients.get(cid)
            if not c:
                continue
            try:
                await self.send_json(c.ws, payload)
            except Exception:
                # Ignorar fallos puntuales de envío
                pass

    def add_client(self, client_id: str, ws: WebSocket) -> None:
        """Registra un nuevo cliente recién conectado (antes de unir sala/nombre)."""
        self.clients[client_id] = Client(ws)

    async def remove_client(self, client_id: str) -> None:
        """Elimina un cliente y notifica a su sala con un evento 'leave' si aplica."""
        c = self.clients.get(client_id)
        if not c:
            return
        if c.room and client_id in self.rooms.get(c.room, set()):
            self.rooms[c.room].discard(client_id)
            await self.broadcast_room(c.room, {"type": "leave", "id": client_id})
        self.clients.pop(client_id, None)

    async def set_name(self, client_id: str, username: Optional[str]) -> None:
        """Establece o actualiza el nombre del cliente y re-difunde presencia en su sala."""
        c = self.clients.get(client_id)
        if not c:
            return
        c.username = (username or "").strip() or None
        if c.room:
            await self.broadcast_presence(c.room)

    async def join_room(self, client_id: str, room: str) -> None:
        """Une al cliente a una sala.

        Flujo:
            1) Sale de la sala previa (si la hubiera) y difunde 'leave'.
            2) Entra en la nueva sala.
            3) Envía al cliente el estado inicial 'state'.
            4) Notifica al resto con evento 'join'.
        """
        c = self.clients.get(client_id)
        if not c:
            return
        # leave old
        if c.room and client_id in self.rooms.get(c.room, set()):
            self.rooms[c.room].discard(client_id)
            await self.broadcast_room(c.room, {"type": "leave", "id": client_id})
        # join new
        self.rooms.setdefault(room, set()).add(client_id)
        c.room = room
        # initial state to this client
        await self.send_json(c.ws, await self.room_state(room))
        # notify others
        await self.broadcast_room(room, {"type": "join", "id": client_id, "username": c.username})

    async def leave_room(self, client_id: str) -> None:
        """Saca al cliente de su sala actual y difunde evento 'leave'."""
        c = self.clients.get(client_id)
        if not c or not c.room:
            return
        room = c.room
        if client_id in self.rooms.get(room, set()):
            self.rooms[room].discard(client_id)
            await self.broadcast_room(room, {"type": "leave", "id": client_id})
        c.room = None

    async def move(self, client_id: str, position: Position) -> None:
        """Actualiza y difunde la posición del cliente dentro de su sala.

        Args:
            client_id: Identificador del cliente.
            position: {"x": int, "y": int}. Se hace coerción a int de forma segura.
        """
        c = self.clients.get(client_id)
        if not c or not c.room:
            return
        x = int(position.get("x", c.position["x"]))
        y = int(position.get("y", c.position["y"]))
        c.position = {"x": x, "y": y}
        await self.broadcast_room(c.room, {"type": "move", "id": client_id, "username": c.username, "position": c.position})

    async def broadcast_presence(self, room: str) -> None:
        """Difunde la presencia completa de la sala con el tipo 'presence'."""
        await self.broadcast_room(room, {"type": "presence", "room": room, "users": (await self.room_state(room))["users"]})

    async def room_state(self, room: str) -> Payload:
        """Construye el estado actual de la sala en el formato 'state'.

        Returns:
            {"type": "state", "room": room, "users": [ { "id", "username", "position": { "x","y" } } ]}
        """
        users = []
        for cid in self.rooms.get(room, set()):
            c = self.clients.get(cid)
            if c and c.username:
                users.append({"id": cid, "username": c.username, "position": c.position})
        return {"type": "state", "room": room, "users": users}
