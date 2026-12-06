import json
from typing import List, Optional
from fastapi import WebSocket


class LiveMonitorManager:
    def __init__(self):
        self.active_connections: List[WebSocket] = []

    async def connect(self, websocket: WebSocket):
        await websocket.accept()
        self.active_connections.append(websocket)

    def disconnect(self, websocket: WebSocket):
        if websocket in self.active_connections:
            self.active_connections.remove(websocket)

    async def broadcast(self, event_type: str, actor: str, message: str, payload: Optional[dict] = None):
        data = json.dumps({
            "event_type": event_type,
            "actor": actor,
            "message": message,
            "payload": payload or {},
        })
        dead = []
        for connection in list(self.active_connections):
            try:
                await connection.send_text(data)
            except Exception:
                dead.append(connection)
        for d in dead:
            self.disconnect(d)


live_manager = LiveMonitorManager()
