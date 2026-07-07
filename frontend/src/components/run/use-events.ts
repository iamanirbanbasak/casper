"use client";

import { useEffect, useRef, useState } from "react";
import { api } from "@/lib/api";
import type { RunEvent } from "@/lib/types";

/** Subscribe to the run's SSE stream. Accumulates events; closes on `complete`. */
export function useRunEvents(runId: string, active: boolean) {
  const [events, setEvents] = useState<RunEvent[]>([]);
  const [connected, setConnected] = useState(false);
  const sourceRef = useRef<EventSource | null>(null);

  useEffect(() => {
    if (!active || typeof window === "undefined") return;
    const es = new EventSource(api.eventsUrl(runId));
    sourceRef.current = es;

    es.onopen = () => setConnected(true);
    es.onmessage = (e) => {
      try {
        const data = JSON.parse(e.data) as RunEvent;
        setEvents((prev) => (data.type === "snapshot" ? prev : [...prev, data]));
        if (data.type === "complete") {
          es.close();
          setConnected(false);
        }
      } catch {
        /* ignore malformed frame */
      }
    };
    es.onerror = () => {
      // Browser will retry automatically; reflect the gap in the UI.
      setConnected(false);
    };

    return () => {
      es.close();
      setConnected(false);
    };
  }, [runId, active]);

  return { events, connected };
}
