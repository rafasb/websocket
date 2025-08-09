import asyncio
import json
import websockets

WS_URL = "ws://localhost:8000/ws"

async def client_behavior(name: str, room: str, moves: list[tuple[int,int]], inbox: list):
    async with websockets.connect(WS_URL) as ws:
        await ws.send(json.dumps({"type": "join_room", "room": room}))
        # expect state
        _ = await ws.recv()
        await ws.send(json.dumps({"type": "name", "username": name}))
        # issue moves
        for x,y in moves:
            await ws.send(json.dumps({"type": "move", "position": {"x": x, "y": y}}))
            await asyncio.sleep(0.05)
        # collect a few messages
        try:
            while True:
                msg = await asyncio.wait_for(ws.recv(), timeout=0.5)
                inbox.append(json.loads(msg))
        except asyncio.TimeoutError:
            pass

async def main():
    inbox_a = []
    inbox_b = []
    # A in sala1, B in sala2
    await asyncio.gather(
        client_behavior("A", "sala1", [(1,1)], inbox_a),
        client_behavior("B", "sala2", [(2,2)], inbox_b),
    )
    # Assert A did not receive B's move nor presence from sala2
    leaked_to_a = [m for m in inbox_a if (m.get("type") == "move" and m.get("username") == "B")]
    assert not leaked_to_a, f"Leak detected to A: {leaked_to_a}"
    # Assert B did not receive A's move
    leaked_to_b = [m for m in inbox_b if (m.get("type") == "move" and m.get("username") == "A")]
    assert not leaked_to_b, f"Leak detected to B: {leaked_to_b}"
    print("Rooms isolation OK")

if __name__ == "__main__":
    asyncio.run(main())
