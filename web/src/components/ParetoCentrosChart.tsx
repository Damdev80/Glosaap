"use client";

import React, { useMemo, useState } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ComposedChart,
  Line,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { BarChart2, FilterX, TrendingUp } from "lucide-react";
import type { ResumenCentroCosto } from "@/lib/types";
import { formatCop, formatCopCompact, formatInt, formatPct } from "@/lib/format";
import { useTheme } from "@/components/ThemeProvider";

export interface CentroParetoPoint {
  codigo: string;
  nombre: string;
  shortName: string;
  valor: number;
  glosas: number;
  facturas: number;
  pct: number;
  cumulativePct: number;
  inPareto80: boolean;
  isUnclassified: boolean;
}

function abbreviateCentroLabel(raw: string): string {
  const upper = raw.toUpperCase().trim();
  if (upper.includes("SIN CENTRO")) return "Sin clasificar";
  const shortened = upper
    .replace(/HOSPITALIZACION/g, "HOSP.")
    .replace(/LABORATORIO/g, "LAB.")
    .replace(/URGENCIA/g, "URG.")
    .replace(/CONSULTA EXTERNA/g, "CONS. EXT.")
    .replace(/IMAGENOLOGIA/g, "IMAGEN.")
    .replace(/PROCEDIMIENTOS/g, "PROC.")
    .replace(/TERAPIA/g, "TER.")
    .replace(/PISO /g, "P.");
  return shortened.length > 16 ? `${shortened.slice(0, 15)}…` : shortened;
}

interface ParetoCentrosChartProps {
  centros: ResumenCentroCosto[];
  selectedCentro: string | null;
  onSelectCentro: (nombre: string | null) => void;
}

export function buildParetoSeries(centros: ResumenCentroCosto[]): CentroParetoPoint[] {
  const sorted = [...centros].sort(
    (a, b) => Number(b.total_valor_glosado || 0) - Number(a.total_valor_glosado || 0)
  );
  const totalVal = sorted.reduce(
    (acc, item) => acc + Number(item.total_valor_glosado || 0),
    0
  );

  let running = 0;
  return sorted.map((item) => {
    const val = Number(item.total_valor_glosado || 0);
    const pct = totalVal > 0 ? (val / totalVal) * 100 : Number(item.participacion_pct || 0);
    running += pct;
    const clampedCum = Math.min(Number(running.toFixed(1)), 100);
    const name = item.nombre_centro_costo || "SIN CENTRO";
    const isUnclassified = name.toUpperCase().includes("SIN CENTRO");
    return {
      codigo: item.codigo_centro_costo,
      nombre: name,
      shortName: abbreviateCentroLabel(name),
      valor: val,
      glosas: item.cantidad_glosas,
      facturas: item.facturas_afectadas,
      pct: Number(pct.toFixed(1)),
      cumulativePct: clampedCum,
      inPareto80: clampedCum - pct < 80,
      isUnclassified,
    };
  });
}

export function ParetoCentrosChart({
  centros,
  selectedCentro,
  onSelectCentro,
}: ParetoCentrosChartProps) {
  const { theme } = useTheme();
  const [chartView, setChartView] = useState<"pareto" | "horizontal">("pareto");
  const isDark = theme === "dark";

  const fullSeries = useMemo(() => buildParetoSeries(centros), [centros]);
  const topSeries = useMemo(() => fullSeries.slice(0, 10), [fullSeries]);
  const paretoCount = useMemo(
    () => fullSeries.filter((p) => p.inPareto80).length,
    [fullSeries]
  );

  const gridStroke = isDark ? "#1e293b" : "#e2e8f0";
  const tickFill = isDark ? "#94a3b8" : "#64748b";
  const lineStroke = isDark ? "#e2e8f0" : "#0f172a";

  const getBarFill = (entry: CentroParetoPoint, isSelected: boolean) => {
    if (isSelected) return entry.isUnclassified ? "#b45309" : "#2e3275";
    if (entry.isUnclassified) return "#d97706";
    if (entry.inPareto80) return isDark ? "#6366f1" : "#3b3f8c";
    return isDark ? "#334155" : "#cbd5e1";
  };

  const handleBarSelect = (payloadObj: unknown) => {
    const item = payloadObj as { nombre?: string; payload?: { nombre?: string } } | undefined;
    const targetName = item?.payload?.nombre || item?.nombre;
    if (!targetName) return;
    onSelectCentro(selectedCentro === targetName ? null : targetName);
  };

  return (
    <section className="rounded-xl border border-[var(--border-default)] bg-[var(--bg-surface-elevated)] p-4">
      <div className="mb-3 flex flex-wrap items-center justify-between gap-3">
        <div>
          <div className="flex flex-wrap items-center gap-2">
            <h2 className="text-sm font-semibold text-[var(--text-primary)]">
              Concentración por Centro de Costos
            </h2>
            {fullSeries.length > 0 && (
              <span className="text-xs text-[var(--text-muted)]">
                · {paretoCount} de {fullSeries.length} concentran el 80%
              </span>
            )}
            {selectedCentro && (
              <button
                type="button"
                onClick={() => onSelectCentro(null)}
                className="focus-ring-clinical inline-flex items-center gap-1 rounded-full border border-[var(--accent-border)] bg-[var(--accent-soft)] px-2.5 py-0.5 text-[11px] font-medium text-[var(--accent-primary)]"
              >
                <FilterX className="h-3 w-3" aria-hidden="true" />
                {selectedCentro} ×
              </button>
            )}
          </div>
          <div className="mt-0.5 flex flex-wrap items-center gap-3 text-[11px] text-[var(--text-muted)]">
            <span>Haz clic sobre una barra para filtrar la tabla.</span>
            <span className="inline-flex items-center gap-1">
              <span className="h-2 w-2 rounded-sm bg-[#3b3f8c] dark:bg-[#6366f1]" />
              Top 80%
            </span>
            <span className="inline-flex items-center gap-1">
              <span className="h-2 w-2 rounded-sm bg-[#cbd5e1] dark:bg-[#334155]" />
              Resto
            </span>
            <span className="inline-flex items-center gap-1">
              <span className="h-2 w-2 rounded-sm bg-[#d97706]" />
              Sin clasificar
            </span>
            <span className="inline-flex items-center gap-1">
              <span className="h-0.5 w-3 bg-[var(--text-primary)]" />
              Acumulado %
            </span>
          </div>
        </div>

        {/* Chart mode toggle */}
        <div className="inline-flex rounded-lg border border-[var(--border-default)] bg-[var(--bg-surface-1)] p-0.5">
          <button
            type="button"
            onClick={() => setChartView("pareto")}
            className={`focus-ring-clinical inline-flex items-center gap-1 rounded-md px-2.5 py-1 text-[11px] font-medium transition-colors ${
              chartView === "pareto"
                ? "bg-[var(--bg-surface-elevated)] text-[var(--text-primary)] shadow-sm"
                : "text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
            }`}
          >
            <TrendingUp className="h-3 w-3" aria-hidden="true" />
            Pareto
          </button>
          <button
            type="button"
            onClick={() => setChartView("horizontal")}
            className={`focus-ring-clinical inline-flex items-center gap-1 rounded-md px-2.5 py-1 text-[11px] font-medium transition-colors ${
              chartView === "horizontal"
                ? "bg-[var(--bg-surface-elevated)] text-[var(--text-primary)] shadow-sm"
                : "text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
            }`}
          >
            <BarChart2 className="h-3 w-3" aria-hidden="true" />
            Barras
          </button>
        </div>
      </div>

      <div className="h-[270px] w-full">
        {topSeries.length === 0 ? (
          <div className="flex h-full items-center justify-center text-xs text-[var(--text-muted)]">
            Sin centros de costo para visualizar
          </div>
        ) : chartView === "pareto" ? (
          <ResponsiveContainer width="100%" height="100%">
            <ComposedChart
              data={topSeries}
              margin={{ top: 14, right: 16, left: 0, bottom: 18 }}
            >
              <CartesianGrid strokeDasharray="3 3" stroke={gridStroke} vertical={false} />
              <XAxis
                dataKey="shortName"
                interval={0}
                angle={-26}
                textAnchor="end"
                height={54}
                tick={{ fill: tickFill, fontSize: 10 }}
                axisLine={false}
                tickLine={false}
              />
              <YAxis
                yAxisId="left"
                domain={[0, (dataMax: number) => Math.ceil(dataMax * 1.15)]}
                tickFormatter={(v) => formatCopCompact(Number(v))}
                tick={{ fill: tickFill, fontSize: 10 }}
                axisLine={false}
                tickLine={false}
              />
              <YAxis
                yAxisId="right"
                orientation="right"
                domain={[0, 100]}
                tickFormatter={(v) => `${v}%`}
                tick={{ fill: tickFill, fontSize: 10 }}
                axisLine={false}
                tickLine={false}
              />
              <Tooltip
                cursor={{
                  fill: isDark ? "rgba(24, 141, 204, 0.1)" : "rgba(24, 141, 204, 0.08)",
                }}
                formatter={(val, name) => {
                  if (name === "cumulativePct") {
                    return [`${Number(val).toFixed(1)}%`, "Acumulado Pareto"];
                  }
                  return [formatCop(Number(val)), "Valor glosado"];
                }}
                labelFormatter={(_label, payload) => {
                  const p = payload?.[0]?.payload as CentroParetoPoint | undefined;
                  if (!p) return "";
                  return `${p.codigo} · ${p.nombre} (${formatInt(p.glosas)} glosas · ${formatPct(p.pct)})`;
                }}
                contentStyle={{
                  backgroundColor: isDark ? "#151f2e" : "#ffffff",
                  borderColor: isDark ? "#293a52" : "#cedae5",
                  borderRadius: "12px",
                  fontSize: "12px",
                  boxShadow: "var(--shadow-popover)",
                }}
              />
              <ReferenceLine
                yAxisId="right"
                y={80}
                stroke="#94a3b8"
                strokeDasharray="4 4"
                label={{
                  value: "80%",
                  position: "insideTopRight",
                  fill: tickFill,
                  fontSize: 10,
                  fontWeight: 600,
                }}
              />
              <Bar
                yAxisId="left"
                dataKey="valor"
                barSize={30}
                radius={[6, 6, 0, 0]}
                className="cursor-pointer"
                onClick={handleBarSelect}
              >
                {topSeries.map((entry) => {
                  const isSelected = selectedCentro === entry.nombre;
                  const dimmed = Boolean(selectedCentro && !isSelected);
                  const fillColor = getBarFill(entry, isSelected);
                  return (
                    <Cell
                      key={entry.nombre}
                      fill={fillColor}
                      fillOpacity={dimmed ? 0.28 : 1}
                    />
                  );
                })}
              </Bar>
              <Line
                yAxisId="right"
                type="monotone"
                dataKey="cumulativePct"
                stroke={lineStroke}
                strokeWidth={2}
                dot={{ r: 3, fill: lineStroke, strokeWidth: 0 }}
                activeDot={{ r: 5, fill: "#188dcc" }}
              />
            </ComposedChart>
          </ResponsiveContainer>
        ) : (
          <ResponsiveContainer width="100%" height="100%">
            <BarChart
              data={topSeries}
              layout="vertical"
              margin={{ top: 4, right: 24, left: 16, bottom: 4 }}
            >
              <CartesianGrid strokeDasharray="3 3" stroke={gridStroke} horizontal={false} />
              <XAxis
                type="number"
                tickFormatter={(v) => formatCopCompact(Number(v))}
                tick={{ fill: tickFill, fontSize: 10 }}
                axisLine={false}
                tickLine={false}
              />
              <YAxis
                type="category"
                dataKey="shortName"
                width={130}
                tick={{ fill: tickFill, fontSize: 11 }}
                axisLine={false}
                tickLine={false}
              />
              <Tooltip
                formatter={(val) => [formatCop(Number(val)), "Valor glosado"]}
                labelFormatter={(_label, payload) => {
                  const p = payload?.[0]?.payload as CentroParetoPoint | undefined;
                  return p ? `${p.codigo} · ${p.nombre} (${formatPct(p.pct)})` : "";
                }}
                contentStyle={{
                  backgroundColor: isDark ? "#151f2e" : "#ffffff",
                  borderColor: isDark ? "#293a52" : "#cedae5",
                  borderRadius: "12px",
                  fontSize: "12px",
                  boxShadow: "var(--shadow-popover)",
                }}
              />
              <Bar
                dataKey="valor"
                barSize={16}
                radius={[0, 6, 6, 0]}
                className="cursor-pointer"
                onClick={handleBarSelect}
              >
                {topSeries.map((entry) => {
                  const isSelected = selectedCentro === entry.nombre;
                  const dimmed = Boolean(selectedCentro && !isSelected);
                  return (
                    <Cell
                      key={entry.nombre}
                      fill={getBarFill(entry, isSelected)}
                      fillOpacity={dimmed ? 0.28 : 1}
                    />
                  );
                })}
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        )}
      </div>
    </section>
  );
}
