from .sockets import sio
from .sockets_auth import authenticate


@sio.event
async def connect(sid, environ, auth):
    claims = await authenticate(environ, auth)
    if not claims:
        return False  # refuse connection

    user_id = claims.get("sub")
    await sio.save_session(sid, {"user_id": user_id})
    await sio.enter_room(sid, f"user:{user_id}")
    print(f"[socket] {sid} connected as user:{user_id}")


@sio.event
async def disconnect(sid):
    sess = await sio.get_session(sid)
    print(f"[socket] {sid} (user:{sess.get('user_id') if sess else '?'}) disconnected")


# client can join regest-specific room to get updates
@sio.event
async def regest_subscribe(sid, data):
    # data: {"regest_id": "110110110"}
    rid = str(data.get("regest_id"))
    await sio.enter_room(sid, f"regest:{rid}")


@sio.event
async def regest_unsubscribe(sid, data):
    rid = str(data.get("regest_id"))
    await sio.leave_room(sid, f"regest:{rid}")


# For testing connection
@sio.event
async def ping(sid, data):
    await sio.emit("pong", data, to=sid)
