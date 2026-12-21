"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { fetchJson, isAbortError } from "@/lib/api";
import { beginRequest, describeError } from "@/hooks/requestUtils";

// Generic hook for the secondary sections (devoluciones, inventario, recaudo, analytics).
// `buildParams` must be a stable reference (module-level function).
export function useSectionData<T, A>(
  endpoint: string,
  fallbackError: string,
  buildParams: (arg: A) => URLSearchParams
) {
  const [data, setData] = useState<T | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [sqlDown, setSqlDown] = useState(false);
  const abortRef = useRef<AbortController | null>(null);

  const fetchData = useCallback(
    async (arg: A, refresh = false) => {
      const controller = beginRequest(abortRef);
      setLoading(true);
      setError(null);
      setSqlDown(false);
      try {
        const params = buildParams(arg);
        if (refresh) params.set("refresh", "1");
        const json = await fetchJson<T>(`${endpoint}?${params.toString()}`, {
          signal: controller.signal,
        });
        // A newer request owns the state now
        if (abortRef.current !== controller) return;
        setData(json);
      } catch (err) {
        if (isAbortError(err) || abortRef.current !== controller) return;
        const d = describeError(err, fallbackError);
        setError(d.message);
        setSqlDown(d.sqlDown);
        if (d.sqlDown) setData(null);
      } finally {
        if (abortRef.current === controller) setLoading(false);
      }
    },
    [buildParams, endpoint, fallbackError]
  );

  // Aborts an in-flight request when the user leaves the section
  const abortIfPending = useCallback(() => {
    if (abortRef.current) {
      abortRef.current.abort();
      abortRef.current = null;
      setLoading(false);
    }
  }, []);

  // Abort on unmount
  useEffect(() => {
    return () => {
      abortRef.current?.abort();
      abortRef.current = null;
    };
  }, []);

  return { data, loading, error, sqlDown, fetchData, abortIfPending };
}
