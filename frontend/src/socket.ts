import { io, Socket } from "socket.io-client";

const WS_PATH = "/ws/socket.io";

let socket: Socket | null = null;

export function getSocket(baseUrl: string, accessToken: string | null) {
  if (socket) return socket;

  socket = io(baseUrl, {
    path: WS_PATH,
    transports: ["websocket"],
    withCredentials: true,
    autoConnect: false,         // we connect manually
    auth: accessToken ? { token: accessToken } : undefined,
  });

  return socket;
}

export function updateSocketAuth(token: string | null) {
  if (!socket) return;
  (socket as any).auth = token ? { token } : undefined;
  if (socket.connected) {
    socket.disconnect();
  }
  socket.connect();
}
