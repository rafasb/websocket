<script setup>
/*
App.vue — Cliente mínimo de presencia/movimiento con WebSockets.

Responsabilidades
- Conectarse al servidor WS (ws://localhost:8000/ws) vía composable useWs.
- Establecer nombre ('name'), unirse a sala ('join_room') y mover posición ('move').
- Renderizar presencia y posiciones recibidas ('state', 'presence', 'move').
- Mantener keep-alive y reconexión (delegado en useWs con ping/pong).

Protocolo (JSON)
- name (c→s): { type: 'name', username }
- join_room (c→s): { type: 'join_room', room }
- state (s→c): { type: 'state', room, users: [ { id, username, position } ] }
- move (c↔s): c→s { type: 'move', position: { x, y } }; s→c { type: 'move', id, username, position }
- presence (s→c): { type: 'presence', room, users } y eventos { type: 'join'|'leave', id, username }
- ping/pong (c↔s): keep-alive y medición de RTT
*/

import { ref, reactive, onMounted, onBeforeUnmount } from 'vue'
import { useWs } from './useWs'

// useWs(wsUrl) devuelve:
// - wsUrl: Ref<string>
// - connected: Ref<boolean>
// - room: Ref<string> (sala activa; default 'lobby')
// - users: Ref<Map<string, { username?: string, position?: { x:number, y:number } }>> (solo los de la sala actual)
// - rttMs: Ref<number | null>
// - connect(onOpen?: () => void): establece conexión y ejecuta callback tras abrir
// - send(msg: object): envía un mensaje JSON al servidor
const username = ref('')
const pos = reactive({ x: 0, y: 0 })
const { wsUrl, connected, room, users, rttMs, connect, send } = useWs('ws://localhost:8000/ws')

/** Envía 'name' y asegura 'join_room' si la conexión aún no está lista. */
function setName() {
  const name = username.value.trim(); if (!name) return
  send({ type: 'name', username: name })
  if (!connected.value) connect(() => send({ type: 'join_room', room: room.value }))
}

/** Cambia de sala localmente y solicita sincronización inicial con 'join_room'. */
function joinRoom(newRoom) {
  room.value = newRoom || 'lobby'
  send({ type: 'join_room', room: room.value })
}

/** Captura flechas, actualiza posición local y difunde 'move'. Ignora si desconectado. */
function onKey(e) {
  if (!connected.value) return
  if (e.key === 'ArrowUp') pos.y -= 1
  else if (e.key === 'ArrowDown') pos.y += 1
  else if (e.key === 'ArrowLeft') pos.x -= 1
  else if (e.key === 'ArrowRight') pos.x += 1
  else return
  send({ type: 'move', position: { x: pos.x, y: pos.y } })
}

// Al montar: conecta, une a la sala actual y reenvía 'name' si ya existe.
onMounted(() => { connect(() => { send({ type: 'join_room', room: room.value }); if (username.value.trim()) send({ type: 'name', username: username.value.trim() }) }); window.addEventListener('keydown', onKey) })
// Limpieza de listener de teclado en desmontaje.
onBeforeUnmount(() => { window.removeEventListener('keydown', onKey) })
</script>

<template>
  <!-- Panel de control: nombre, sala, estado de conexión, número de usuarios y RTT -->
  <div style="padding: 16px; font-family: sans-serif">
    <h1>WebSockets + Vue</h1>
    <div>
      <label>Nombre: <input v-model="username" @change="setName" placeholder="Tu nombre" /></label>
      <label style="margin-left:12px">Sala:
        <select v-model="room" @change="joinRoom(room)">
          <option value="lobby">lobby</option>
          <option value="sala1">sala1</option>
          <option value="sala2">sala2</option>
        </select>
      </label>
  <span style="margin-left:12px">Estado: {{ connected ? 'conectado' : 'desconectado' }}</span>
  <span style="margin-left:12px">Usuarios en sala: {{ Array.from(users).length }}</span>
  <span style="margin-left:12px">RTT: {{ rttMs ?? '-' }} ms</span>
    </div>

    <!-- Escenario 2D: cada usuario se posiciona en una cuadrícula (20px por unidad). -->
    <div style="position: relative; width: 600px; height: 400px; border: 1px solid #ccc; margin-top: 16px;">
      <div v-for="([id, u]) in Array.from(users)" :key="id"
           :style="{ position: 'absolute', left: (u.position?.x||0)*20+'px', top: (u.position?.y||0)*20+'px', padding: '2px 6px', background:'#f5f5f5', border:'1px solid #ddd' }">
        {{ u.username || 'anon' }}
      </div>
    </div>
    <p style="margin-top:8px">Usa las flechas para mover tu nombre en la sala actual.</p>
  </div>
  
</template>

<style scoped>
/* estilos mínimos opcionales */
</style>
