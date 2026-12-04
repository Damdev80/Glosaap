"use client";

import React, { useEffect, useRef, useState } from "react";
import { usePrefersReducedMotion } from "@/lib/motion";

interface CountUpProps {
  to: number;
  from?: number;
  durationMs?: number;
  formatter?: (val: number) => string;
  className?: string;
}

export function CountUp({
  to,
  from = 0,
  durationMs = 550,
  formatter,
  className = "",
}: CountUpProps) {
  const reducedMotion = usePrefersReducedMotion();
  const [display, setDisplay] = useState<number>(to);
  const prevRef = useRef<number>(from);

  useEffect(() => {
    const targetVal = Number.isFinite(to) ? to : 0;
    if (reducedMotion) {
      setDisplay(targetVal);
      prevRef.current = targetVal;
      return;
    }

    const startVal = prevRef.current;
    const startTime = performance.now();
    let frameId = 0;

    const step = (now: number) => {
      const elapsed = now - startTime;
      const progress = Math.min(elapsed / Math.max(durationMs, 100), 1);
      const eased = 1 - Math.pow(1 - progress, 3);
      const current = startVal + (targetVal - startVal) * eased;
      setDisplay(current);
      if (progress < 1) {
        frameId = requestAnimationFrame(step);
      } else {
        prevRef.current = targetVal;
      }
    };

    frameId = requestAnimationFrame(step);
    return () => cancelAnimationFrame(frameId);
  }, [to, durationMs, reducedMotion]);

  return (
    <span className={`tabular-nums ${className}`}>
      {formatter ? formatter(display) : Math.round(display).toLocaleString("es-CO")}
    </span>
  );
}
