import { useEffect, useRef, useState } from "react";

export interface JobEvent {
  type?: string;
  progress?: number;
  message?: string;
  status?: string;
  [k: string]: unknown;
}

/** Subscribe to live job/run updates over the backend WebSocket. */
export function useJobSocket(topic: string | null) {
  const [events, setEvents] = useState<JobEvent[]>([]);
  const [connected, setConnected] = useState(false);
  const wsRef = useRef<WebSocket | null>(null);

  useEffect(() => {
    if (!topic) return;
    const proto = window.location.protocol === "https:" ? "wss" : "ws";
    const ws = new WebSocket(`${proto}://${window.location.host}/ws/jobs/${topic}`);
    wsRef.current = ws;
    ws.onopen = () => setConnected(true);
    ws.onclose = () => setConnected(false);
    ws.onmessage = (e) => {
      try {
        setEvents((prev) => [...prev, JSON.parse(e.data) as JobEvent]);
      } catch {
        /* ignore malformed frame */
      }
    };
    return () => ws.close();
  }, [topic]);

  return { events, connected };
}
