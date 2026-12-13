import { useCallback, useEffect, useReducer, useRef } from "react";
import { wsUrl } from "./api";
import type { ServerMsg, Snapshot } from "./types";

export interface RoomState {
  snapshot: Snapshot | null;
  error: { code: string; message: string } | null;
  preview: number | null;
  connected: boolean;
}

export const initialRoomState: RoomState = { snapshot: null, error: null, preview: null, connected: false };

type Action = ServerMsg | { type: "connected"; value: boolean } | { type: "clear_error" };

export function roomReducer(state: RoomState, msg: Action): RoomState {
  switch (msg.type) {
    case "snapshot":
      return { ...state, snapshot: msg.data, error: null };
    case "error":
      return { ...state, error: { code: msg.code, message: msg.message } };
    case "preview":
      return { ...state, preview: msg.score };
    case "connected":
      return { ...state, connected: msg.value };
    case "clear_error":
      return { ...state, error: null };
    default:
      return state;
  }
}

export function reconnectDelay(attempt: number): number {
  return Math.min(8000, 1000 * 2 ** Math.min(attempt, 3));
}

export function useRoom(code: string, participantId: string | null) {
  const [state, dispatch] = useReducer(roomReducer, initialRoomState);
  const wsRef = useRef<WebSocket | null>(null);

  useEffect(() => {
    if (!participantId) return;
    let attempt = 0;
    let closed = false;
    let timer: number | undefined;
    let ping: number | undefined;

    const connect = () => {
      const ws = new WebSocket(wsUrl(`/ws/${code}/${participantId}`));
      wsRef.current = ws;
      ws.onopen = () => {
        attempt = 0;
        dispatch({ type: "connected", value: true });
        ping = window.setInterval(() => ws.readyState === 1 && ws.send(JSON.stringify({ type: "ping" })), 25000);
      };
      ws.onmessage = (ev) => dispatch(JSON.parse(ev.data) as ServerMsg);
      ws.onclose = () => {
        dispatch({ type: "connected", value: false });
        window.clearInterval(ping);
        if (!closed) timer = window.setTimeout(connect, reconnectDelay(attempt++));
      };
    };
    connect();
    return () => {
      closed = true;
      window.clearTimeout(timer);
      window.clearInterval(ping);
      wsRef.current?.close();
    };
  }, [code, participantId]);

  const send = useCallback((msg: object) => {
    const ws = wsRef.current;
    if (ws && ws.readyState === WebSocket.OPEN) ws.send(JSON.stringify(msg));
  }, []);
  const clearError = useCallback(() => dispatch({ type: "clear_error" }), []);

  return { ...state, send, clearError };
}
