"use client";

import { useEffect, useState } from "react";
import type { Transition } from "framer-motion";

export const MOTION_TOKENS = {
  duration: {
    fast: 0.15,
    base: 0.2,
    slow: 0.25,
    entranceStep: 0.08,
    entranceMax: 0.55,
  },
  ease: {
    motionStandard: [0.2, 0, 0, 1] as const,
    motionExit: [0.4, 0, 1, 1] as const,
    gsapStandard: "power2.out",
    gsapDataDraw: "power3.out",
  },
} as const;

export const TRANSITION_FAST: Transition = {
  duration: MOTION_TOKENS.duration.fast,
  ease: MOTION_TOKENS.ease.motionStandard,
};

export const TRANSITION_BASE: Transition = {
  duration: MOTION_TOKENS.duration.base,
  ease: MOTION_TOKENS.ease.motionStandard,
};

export const TRANSITION_SLOW: Transition = {
  duration: MOTION_TOKENS.duration.slow,
  ease: MOTION_TOKENS.ease.motionStandard,
};

export function usePrefersReducedMotion(): boolean {
  const [reduced, setReduced] = useState(false);

  useEffect(() => {
    if (typeof window === "undefined" || !window.matchMedia) return;
    const mq = window.matchMedia("(prefers-reduced-motion: reduce)");
    setReduced(mq.matches);
    const handler = (event: MediaQueryListEvent) => setReduced(event.matches);
    mq.addEventListener("change", handler);
    return () => mq.removeEventListener("change", handler);
  }, []);

  return reduced;
}
