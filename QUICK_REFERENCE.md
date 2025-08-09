# Checklist

## Preparar entorno (primera vez)

### Backend
```bash
cd backend
python -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
```

### Frontend
```bash
cd frontend
npm install
```

## Opción 1: arrancar por separado

### Backend
```bash
cd backend
. .venv/bin/activate
uvicorn server:app --host 0.0.0.0 --port 8000
```

### Frontend
```bash
cd frontend
npm run dev
```

## Opción 2: arrancar ambos a la vez (desde la raíz)
```bash
npm run dev:all
```
Nota: requiere haber preparado antes el venv del backend.

## Acceso
- Frontend: http://localhost:5173
- WebSocket: ws://localhost:8000/ws

## Tip rápido
- Si el 8000 está ocupado (Linux):
```bash
fuser -k 8000/tcp
```