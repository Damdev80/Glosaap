"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import type { HealthStatus } from "@/lib/types";
import { fetchJson, isAbortError } from "@/lib/api";
import { beginRequest } from "@/hooks/requestUtils";

export function useHealth() {
  const [health, setHealth] = useState<HealthStatus | null>(null);
  const healthAbortRef = useRef<AbortController | null>(null);

  const fetchHealth = useCallback(async () => {
    const controller = beginRequest(healthAbortRef);
    try {
      const json = await fetchJson<HealthStatus>("/api/v1/health", {
        signal: controller.signal,
      });
      setHealth(json);
    } catch (err) {
      if (isAbortError(err)) return;
      // Unknown health is surfaced by the sidebar as "no status"
      setHealth(null);
    }
  }, []);

  useEffect(() => {
    return () => {
      healthAbortRef.current?.abort();
      healthAbortRef.current = null;
    };
  }, []);

  return { health, fetchHealth };
}
