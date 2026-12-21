export function formatCop(value: number | null | undefined): string {
  const num = Number(value || 0);
  return new Intl.NumberFormat("es-CO", {
    style: "currency",
    currency: "COP",
    maximumFractionDigits: 0,
  }).format(Number.isFinite(num) ? num : 0);
}

export function formatCopCompact(value: number | null | undefined): string {
  const num = Number(value || 0);
  if (!Number.isFinite(num)) return "$0";
  const abs = Math.abs(num);
  if (abs >= 1_000_000_000) {
    return `$${(num / 1_000_000).toLocaleString("es-CO", {
      maximumFractionDigits: 0,
    })}M`;
  }
  if (abs >= 1_000_000) {
    return `$${(num / 1_000_000).toLocaleString("es-CO", {
      minimumFractionDigits: 1,
      maximumFractionDigits: 1,
    })}M`;
  }
  if (abs >= 1_000) {
    return `$${(num / 1_000).toFixed(0)}K`;
  }
  return formatCop(num);
}

export function formatInt(value: number | null | undefined): string {
  const num = Number(value || 0);
  return new Intl.NumberFormat("es-CO", {
    maximumFractionDigits: 0,
  }).format(Number.isFinite(num) ? Math.round(num) : 0);
}

export function formatPct(value: number | null | undefined): string {
  const num = Number(value || 0);
  return `${(Number.isFinite(num) ? num : 0).toFixed(1)}%`;
}

export function formatShortDate(value: string | null | undefined): string {
  if (!value) return "-";
  return String(value).slice(0, 10);
}
