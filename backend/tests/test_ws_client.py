import asyncio
import json
import websockets

WS_URL = "ws://localhost:8000/ws"

async def main():
    async with websockets.connect(WS_URL) as ws:
        # join room
        await ws.send(json.dumps({"type": "join_room", "room": "lobby"}))
        # expect state
        msg = json.loads(await ws.recv())
        assert msg.get("type") == "state"
        print("STATE:", msg)
        # set name
        await ws.send(json.dumps({"type": "name", "username": "tester"}))
        # move
        await ws.send(json.dumps({"type": "move", "position": {"x": 3, "y": 2}}))
        # read a few messages
        for _ in range(3):
            data = await asyncio.wait_for(ws.recv(), timeout=5)
            print("RECV:", data)
        # respond to any ping if arrives
        try:
            data = await asyncio.wait_for(ws.recv(), timeout=3)
            msg = json.loads(data)
            if msg.get("type") == "ping":
                await ws.send(json.dumps({"type": "pong"}))
                print("PING->PONG ok")
        except asyncio.TimeoutError:
            pass

if __name__ == "__main__":
    asyncio.run(main())
