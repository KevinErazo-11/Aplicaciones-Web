import { useEffect } from "react";
import { useQueryClient } from "@tanstack/react-query";

export function useKanbanSocket() {
  const queryClient = useQueryClient();
  useEffect(() => {
    const url = new URL("/ws/kanban/", window.location.href);
    url.protocol = location.protocol === "https:" ? "wss:" : "ws:";
    let socket: WebSocket;
    let retry: number;
    let attempts = 0;

    function connect() {
      socket = new WebSocket(url);
      socket.onopen = () => {
        attempts = 0;
        void queryClient.invalidateQueries({ queryKey: ["kanban"] });
      };
      socket.onmessage = () => {
        void queryClient.invalidateQueries({ queryKey: ["kanban"] });
      };
      socket.onclose = () => {
        retry = window.setTimeout(connect, Math.min(30000, 1000 * 2 ** attempts++));
      };
    }
    connect();

    return () => {
      window.clearTimeout(retry);
      socket.onclose = null;
      socket.close();
    };
  }, [queryClient]);
}
