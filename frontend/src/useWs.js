/**
 * Composable useWs — cliente WebSocket mínimo para Vue 3.
 *
 * Responsabilidades:
 * - Conectar a un endpoint WS, reconectar automáticamente (cada 1s) y gestionar heartbeat (ping/pong).
 * - Exponer estado reactivo: conexión, sala actual, mapa de usuarios y RTT (ms).
 * - Implementar el protocolo del boilerplate: name, join_room, leave_room, state, move, presence, ping/pong.
 *
 * Mensajes:
 * - c→s: { type: 'name'|'join_room'|'leave_room'|'move'|'ping', ... }
 * - s→c: { type: 'state'|'presence'|'join'|'leave'|'move'|'ping'|'pong', ... }
 *
 * Notas:
 * - users es un Map reactivo id -> { username, position } de la sala activa.
 * - RTT se calcula al recibir 'pong' devolviendo el timestamp enviado en 'ping'.
 */
import { ref, reactive, onBeforeUnmount } from 'vue'

/**
 * Crea y gestiona una conexión WebSocket con reconexión y heartbeat.
 * @param {string} url Endpoint WebSocket (p.ej., ws://localhost:8000/ws)
 * @returns {{
 *   wsUrl: import('vue').Ref<string>,
 *   connected: import('vue').Ref<boolean>,
 *   room: import('vue').Ref<string>,
 *   users: Map<string, { username?: string, position?: { x:number, y:number } }>,
 *   rttMs: import('vue').Ref<number|null>,
 *   connect: (onOpenCb?: () => void) => void,
 *   send: (obj: object) => void
 * }}
 */
export function useWs(url) {
  const wsUrl = ref(url)
  const connected = ref(false)
  const room = ref('lobby')
  const users = reactive(new Map())
  const rttMs = ref(null)
  let socket = null
  // Temporizador del heartbeat (ping periódico)
  let hbTimer = null
  // Timestamp del último ping enviado (para calcular RTT al recibir pong.ts)
  let lastPingTs = null

  /**
   * Establece la conexión si no existe y configura handlers.
   * - Idempotente: evita duplicar conexiones.
   * - Reconexión: reintento simple cada 1s tras 'close'.
   */
  function connect(onOpenCb) {
    if (socket && (socket.readyState === WebSocket.OPEN || socket.readyState === WebSocket.CONNECTING)) return
    socket = new WebSocket(wsUrl.value)
    socket.onopen = () => { connected.value = true; onOpenCb?.(); startHeartbeat() }
    socket.onmessage = (ev) => { try { handleMessage(JSON.parse(ev.data)) } catch {} }
    // Reconexión básica con backoff fijo de 1s
    socket.onclose = () => { connected.value = false; stopHeartbeat(); setTimeout(() => connect(onOpenCb), 1000) }
    socket.onerror = () => {}
  }

  /** Inicia heartbeat: envía 'ping' con timestamp cada 10s. */
  function startHeartbeat() {
    stopHeartbeat()
    hbTimer = setInterval(() => { lastPingTs = Date.now(); send({ type: 'ping', ts: lastPingTs }) }, 10000)
  }
  /** Detiene el heartbeat activo (si lo hay). */
  function stopHeartbeat() { if (hbTimer) { clearInterval(hbTimer); hbTimer = null } }

  /** Envía un objeto serializado a JSON si el socket está abierto. */
  function send(obj) { if (socket && socket.readyState === WebSocket.OPEN) socket.send(JSON.stringify(obj)) }

  /**
   * Maneja mensajes del servidor y sincroniza el estado local.
   * - 'ping' -> responde 'pong' (eco).
   * - 'pong' -> calcula RTT si contiene ts.
   * - 'state'/'presence' -> reemplaza el Map de usuarios.
   * - 'join' -> añade usuario si no existe.
   * - 'leave' -> elimina usuario.
   * - 'move' -> actualiza username/position del usuario.
   */
  function handleMessage(msg) {
    if (msg.type === 'ping') { send({ type: 'pong' }); return }
    if (msg.type === 'pong') { if (typeof msg.ts === 'number' && lastPingTs) rttMs.value = Math.max(0, Date.now() - msg.ts); return }
    if (msg.type === 'state' && Array.isArray(msg.users)) { users.clear(); msg.users.forEach(u => users.set(u.id, { username: u.username, position: u.position })); return }
    if (msg.type === 'join') { if (!users.has(msg.id)) users.set(msg.id, { username: msg.username || '', position: { x: 0, y: 0 } }); return }
    if (msg.type === 'leave') { users.delete(msg.id); return }
    if (msg.type === 'move') { const u = users.get(msg.id); if (u) { u.username = msg.username || u.username; u.position = msg.position } ; return }
    if (msg.type === 'presence' && Array.isArray(msg.users)) { users.clear(); msg.users.forEach(u => users.set(u.id, { username: u.username, position: u.position })); return }
  }

  // Limpieza en desmontaje del componente consumidor: detener heartbeat y cerrar socket.
  onBeforeUnmount(() => { stopHeartbeat(); if (socket) socket.close() })

  // API pública del composable
  return { wsUrl, connected, room, users, rttMs, connect, send }
}
