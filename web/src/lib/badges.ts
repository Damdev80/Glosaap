export type SeverityLevel = "critical" | "high" | "medium" | "low";

export interface BadgeStylePair {
  idle: string;
  active: string;
  dot: string;
  label?: string;
}

export const MOTIVO_HEX: Record<string, string> = {
  AU: "#188DCC",
  TA: "#059669",
  SO: "#D97706",
  CO: "#6D28D9",
  CL: "#BE185D",
  FA: "#DC2626",
  DE: "#E11D48",
  OT: "#475569",
};

export const TIPO_HEX: Record<string, string> = {
  Medicamento: "#059669",
  Insumo: "#D97706",
  Consulta: "#188DCC",
  Estancia: "#6D28D9",
  Procedimiento: "#BE185D",
  Servicio: "#0F766E",
};

export function getSeverityFromShare(pct: number): SeverityLevel {
  if (pct >= 30) return "critical";
  if (pct >= 15) return "high";
  if (pct >= 5) return "medium";
  return "low";
}

export function getSeverityColors(level: SeverityLevel): BadgeStylePair & { barHex: string } {
  switch (level) {
    case "critical":
      return {
        label: "Critico",
        barHex: "var(--sev-critical-bar)",
        idle: "border-[var(--sev-critical-border)] bg-[var(--sev-critical-bg)] text-[var(--sev-critical-fg)]",
        active: "border-[#DC2626] bg-[#DC2626] text-white",
        dot: "bg-[#DC2626]",
      };
    case "high":
      return {
        label: "Alto",
        barHex: "var(--sev-high-bar)",
        idle: "border-[var(--sev-high-border)] bg-[var(--sev-high-bg)] text-[var(--sev-high-fg)]",
        active: "border-[#D97706] bg-[#D97706] text-white",
        dot: "bg-[#D97706]",
      };
    case "medium":
      return {
        label: "Medio",
        barHex: "var(--sev-medium-bar)",
        idle: "border-[var(--sev-medium-border)] bg-[var(--sev-medium-bg)] text-[var(--sev-medium-fg)]",
        active: "border-[#188DCC] bg-[#188DCC] text-white",
        dot: "bg-[#188DCC]",
      };
    case "low":
      return {
        label: "Bajo",
        barHex: "var(--sev-low-bar)",
        idle: "border-[var(--sev-low-border)] bg-[var(--sev-low-bg)] text-[var(--sev-low-fg)]",
        active: "border-[#059669] bg-[#059669] text-white",
        dot: "bg-[#059669]",
      };
  }
}

export function getEstadoColors(estado: string): BadgeStylePair {
  const norm = String(estado || "").toLowerCase();
  if (norm.includes("confirm") || norm.includes("acept") || norm.includes("cerrad")) {
    return {
      idle: "bg-[#ECFDF5] text-[#15803D] dark:bg-emerald-950/60 dark:text-emerald-300",
      active: "bg-[#059669] text-white",
      dot: "bg-[#059669]",
    };
  }
  if (norm.includes("pend") || norm.includes("radic") || norm.includes("abiert")) {
    return {
      idle: "bg-[#FEF3C7]/75 text-[#B45309] dark:bg-amber-950/60 dark:text-amber-300",
      active: "bg-[#D97706] text-white",
      dot: "bg-[#D97706]",
    };
  }
  if (norm.includes("resp") || norm.includes("proc") || norm.includes("audit")) {
    return {
      idle: "bg-[#EFF6FF] text-[#2563EB] dark:bg-blue-950/60 dark:text-blue-300",
      active: "bg-[#2563EB] text-white",
      dot: "bg-[#2563EB]",
    };
  }
  if (norm.includes("anul") || norm.includes("rechaz") || norm.includes("devol")) {
    return {
      idle: "bg-[#FEE2E2]/80 text-[#DC2626] dark:bg-rose-950/60 dark:text-rose-300",
      active: "bg-[#DC2626] text-white",
      dot: "bg-[#DC2626]",
    };
  }
  if (norm.includes("concil") || norm.includes("subsan")) {
    return {
      idle: "bg-[#F3E8FF]/85 text-[#7C3AED] dark:bg-violet-950/60 dark:text-violet-300",
      active: "bg-[#7C3AED] text-white",
      dot: "bg-[#7C3AED]",
    };
  }
  return {
    idle: "bg-[#EFF6FF] text-[#2563EB] dark:bg-blue-950/60 dark:text-blue-300",
    active: "bg-[#2563EB] text-white",
    dot: "bg-[#2563EB]",
  };
}

export function getServiceTypeColors(tipo: string): BadgeStylePair {
  switch (String(tipo || "").trim()) {
    case "Medicamento":
      return {
        idle: "border-emerald-500/70 bg-emerald-50 text-emerald-800 dark:bg-emerald-950/50 dark:text-emerald-300",
        active: "border-[#059669] bg-[#059669] text-white",
        dot: "bg-[#059669]",
      };
    case "Insumo":
      return {
        idle: "border-amber-500/70 bg-amber-50 text-amber-800 dark:bg-amber-950/50 dark:text-amber-300",
        active: "border-[#D97706] bg-[#D97706] text-white",
        dot: "bg-[#D97706]",
      };
    case "Consulta":
      return {
        idle: "border-[var(--accent-border)] bg-[var(--accent-soft)] text-[var(--accent-primary)]",
        active: "border-[#188DCC] bg-[#188DCC] text-white",
        dot: "bg-[#188DCC]",
      };
    case "Estancia":
      return {
        idle: "border-violet-500/70 bg-violet-50 text-violet-800 dark:bg-violet-950/50 dark:text-violet-300",
        active: "border-[#6D28D9] bg-[#6D28D9] text-white",
        dot: "bg-[#6D28D9]",
      };
    case "Procedimiento":
      return {
        idle: "border-pink-500/70 bg-pink-50 text-pink-800 dark:bg-pink-950/50 dark:text-pink-300",
        active: "border-[#BE185D] bg-[#BE185D] text-white",
        dot: "bg-[#BE185D]",
      };
    default:
      return {
        idle: "border-teal-500/70 bg-teal-50 text-teal-800 dark:bg-teal-950/50 dark:text-teal-300",
        active: "border-[#0F766E] bg-[#0F766E] text-white",
        dot: "bg-[#0F766E]",
      };
  }
}

export function getMotivoColors(codigo: string): BadgeStylePair {
  switch (String(codigo || "").trim().toUpperCase()) {
    case "AU":
      return {
        idle: "border-[var(--accent-border)] bg-[var(--accent-soft)] text-[var(--accent-primary)]",
        active: "border-[#188DCC] bg-[#188DCC] text-white",
        dot: "bg-[#188DCC]",
      };
    case "DE":
      return {
        idle: "border-rose-500/70 bg-rose-50 text-rose-800 dark:bg-rose-950/50 dark:text-rose-300",
        active: "border-[#E11D48] bg-[#E11D48] text-white",
        dot: "bg-[#E11D48]",
      };
    case "TA":
      return {
        idle: "border-emerald-500/70 bg-emerald-50 text-emerald-800 dark:bg-emerald-950/50 dark:text-emerald-300",
        active: "border-[#059669] bg-[#059669] text-white",
        dot: "bg-[#059669]",
      };
    case "SO":
      return {
        idle: "border-amber-500/70 bg-amber-50 text-amber-800 dark:bg-amber-950/50 dark:text-amber-300",
        active: "border-[#D97706] bg-[#D97706] text-white",
        dot: "bg-[#D97706]",
      };
    case "CO":
      return {
        idle: "border-violet-500/70 bg-violet-50 text-violet-800 dark:bg-violet-950/50 dark:text-violet-300",
        active: "border-[#6D28D9] bg-[#6D28D9] text-white",
        dot: "bg-[#6D28D9]",
      };
    case "CL":
      return {
        idle: "border-pink-500/70 bg-pink-50 text-pink-800 dark:bg-pink-950/50 dark:text-pink-300",
        active: "border-[#BE185D] bg-[#BE185D] text-white",
        dot: "bg-[#BE185D]",
      };
    case "FA":
      return {
        idle: "border-[var(--sev-critical-border)] bg-[var(--sev-critical-bg)] text-[var(--sev-critical-fg)]",
        active: "border-[#DC2626] bg-[#DC2626] text-white",
        dot: "bg-[#DC2626]",
      };
    default:
      return {
        idle: "border-[var(--border-default)] bg-[var(--bg-surface-1)] text-[var(--text-secondary)]",
        active: "border-[#475569] bg-[#475569] text-white",
        dot: "bg-[#475569]",
      };
  }
}
