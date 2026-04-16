import { useEffect, useRef, useState } from "react";
import type { RunEventProjection } from "../api/types";

function streamUrl(runId: string): string {
  const base = import.meta.env.VITE_API_BASE?.replace(/\/$/, "") ?? "";
  return `${base}/api/application-runs/${runId}/events/stream`;
}

/**
 * Subscribes to SSE `run_event` for a run. Browser sends Last-Event-ID on reconnect per SSE spec.
 * Merge live events with replay by `event_id` in the parent component.
 */
export function useRunEventStream(runId: string | undefined, enabled: boolean) {
  const [liveEvents, setLiveEvents] = useState<RunEventProjection[]>([]);
  const [connected, setConnected] = useState(false);
  const seen = useRef<Set<string>>(new Set());

  useEffect(() => {
    if (!runId || !enabled) return;
    seen.current = new Set();
    setLiveEvents([]);
    const es = new EventSource(streamUrl(runId));
    es.addEventListener("open", () => setConnected(true));
    es.addEventListener("error", () => setConnected(false));
    es.addEventListener("run_event", (ev: MessageEvent<string>) => {
      try {
        const row = JSON.parse(ev.data) as RunEventProjection;
        const id = row.event_id;
        if (seen.current.has(id)) return;
        seen.current.add(id);
        setLiveEvents((prev) => [...prev, row]);
      } catch {
        /* ignore malformed chunk */
      }
    });
    return () => {
      es.close();
      setConnected(false);
    };
  }, [runId, enabled]);

  return { liveEvents, connected };
}
