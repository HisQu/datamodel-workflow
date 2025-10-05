import socketio
from typing import Any, Optional

from os import getenv

ALLOWED = getenv("ALLOWED_ORIGINS", "*").split(",")

sio = socketio.AsyncServer(
    async_mode="asgi",
    cors_allowed_origins=ALLOWED,
    ping_interval=25,
    ping_timeout=30,
    # if large traffic; probably not needed for our project
    # client_manager=socketio.AsyncRedisManager(getenv("SOCKETIO_REDIS_URL"))
)

app = socketio.ASGIApp(
    sio,
    socketio_path="/ws/socket.io",  # WebSocket Path
    # other_asgi_app set in app.py
)
