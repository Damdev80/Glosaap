"use client";

import React from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import type {
  DiferenciaMensualItem,
  ResumenEntidad,
  ResumenMotivoGeneral,
} from "@/lib/types";
import { formatCop, formatCopCompact } from "@/lib/format";
import { useTheme } from "@/components/ThemeProvider";

interface ChartsOverviewProps {
  entities: ResumenEntidad[];
  motivos: ResumenMotivoGeneral[];
  diferencias?: DiferenciaMensualItem[];
}

export function ChartsOverview({
  entities,
  motivos,
  diferencias = [],
}: ChartsOverviewProps) {
  const { theme } = useTheme();
  const isDark = theme === "dark";
  const gridColor = isDark ? "#1e293b" : "#f1f5f9";
  const tickColor = isDark ? "#94a3b8" : "#475569";

  const topEntities = entities.slice(0, 7).map((item) => ({
    name:
      item.entidad.length > 18 ? `${item.entidad.slice(0, 16)}..` : item.entidad,
    valor: item.valor_glosado,
    glosas: item.cantidad_glosas,
  }));

  const topMotivos = motivos.map((item) => ({
    codigo: item.codigo_motivo,
    nombre: item.motivo_general,
    valor: item.total_valor_glosado,
    glosas: item.cantidad_glosas,
  }));

  return (
    <div className="grid flex-1 grid-cols-1 gap-4 xl:grid-cols-2">
      {/* Entidades */}
      <div className="flex flex-col rounded-none border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900">
        <div className="mb-4 flex items-center justify-between">
          <div>
            <h3 className="text-sm font-bold text-slate-900 dark:text-white">
              Top Entidades por Valor Glosado
            </h3>
            <p className="text-xs text-slate-400">Comparativo en pesos COP</p>
          </div>
          <span className="rounded-none bg-[#EAF5FC] px-2 py-0.5 text-[11px] font-bold text-[#188DCC] dark:bg-slate-800">
            COP
          </span>
        </div>

        <div className="min-h-[260px] flex-1">
          {topEntities.length === 0 ? (
            <div className="flex h-full items-center justify-center text-xs text-slate-400">
              Sin entidades para graficar
            </div>
          ) : (
            <ResponsiveContainer width="100%" height="100%">
              <BarChart
                data={topEntities}
                layout="vertical"
                margin={{ top: 4, right: 20, left: 10, bottom: 4 }}
              >
                <CartesianGrid strokeDasharray="3 3" stroke={gridColor} horizontal={false} />
                <XAxis
                  type="number"
                  tickFormatter={(v) => formatCopCompact(Number(v))}
                  tick={{ fill: tickColor, fontSize: 11 }}
                  axisLine={false}
                  tickLine={false}
                />
                <YAxis
                  type="category"
                  dataKey="name"
                  width={125}
                  tick={{ fill: tickColor, fontSize: 11 }}
                  axisLine={false}
                  tickLine={false}
                />
                <Tooltip
                  formatter={(value) => [formatCop(Number(value)), "Valor glosado"]}
                  contentStyle={{
                    backgroundColor: isDark ? "#0f172a" : "#ffffff",
                    borderColor: isDark ? "#334155" : "#e2e8f0",
                    borderRadius: "0px",
                    fontSize: "12px",
                  }}
                />
                <Bar dataKey="valor" fill="#188DCC" radius={[0, 0, 0, 0]} barSize={20} />
              </BarChart>
            </ResponsiveContainer>
          )}
        </div>
      </div>

      {/* Motivos */}
      <div className="flex flex-col rounded-none border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900">
        <div className="mb-4 flex items-center justify-between">
          <div>
            <h3 className="text-sm font-bold text-slate-900 dark:text-white">
              Distribucion por Motivo General
            </h3>
            <p className="text-xs text-slate-400">
              AU · TA · SO · CO · CL · FA
            </p>
          </div>
          <span className="rounded-none bg-[#EAF5FC] px-2 py-0.5 text-[11px] font-bold text-[#188DCC] dark:bg-slate-800">
            Res. 3047
          </span>
        </div>

        <div className="min-h-[260px] flex-1">
          {topMotivos.length === 0 ? (
            <div className="flex h-full items-center justify-center text-xs text-slate-400">
              Sin motivos clasificados
            </div>
          ) : (
            <ResponsiveContainer width="100%" height="100%">
              <BarChart
                data={topMotivos}
                margin={{ top: 8, right: 12, left: 0, bottom: 4 }}
              >
                <CartesianGrid strokeDasharray="3 3" stroke={gridColor} vertical={false} />
                <XAxis
                  dataKey="codigo"
                  tick={{ fill: tickColor, fontSize: 11, fontWeight: 600 }}
                  axisLine={false}
                  tickLine={false}
                />
                <YAxis
                  tickFormatter={(v) => formatCopCompact(Number(v))}
                  tick={{ fill: tickColor, fontSize: 11 }}
                  axisLine={false}
                  tickLine={false}
                />
                <Tooltip
                  formatter={(value) => [formatCop(Number(value)), "Total glosado"]}
                  labelFormatter={(lbl) => `Motivo ${lbl}`}
                  contentStyle={{
                    backgroundColor: isDark ? "#0f172a" : "#ffffff",
                    borderColor: isDark ? "#334155" : "#e2e8f0",
                    borderRadius: "0px",
                    fontSize: "12px",
                  }}
                />
                <Bar dataKey="valor" fill="#188DCC" radius={[0, 0, 0, 0]} barSize={36} />
              </BarChart>
            </ResponsiveContainer>
          )}
        </div>
      </div>

      {diferencias.length > 1 && (
        <div className="flex flex-col rounded-none border border-slate-200 bg-white p-5 xl:col-span-2 dark:border-slate-800 dark:bg-slate-900">
          <div className="mb-4 flex items-center justify-between">
            <div>
              <h3 className="text-sm font-bold text-slate-900 dark:text-white">
                Comparativo Mensual de Glosas ({diferencias.length} meses)
              </h3>
              <p className="text-xs text-slate-400">
                Evolucion mensual en pesos COP
              </p>
            </div>
            <span className="rounded-none bg-[#188DCC] px-2 py-0.5 text-[11px] font-bold text-white">
              Multimes
            </span>
          </div>

          <div className="min-h-[240px] flex-1">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart
                data={diferencias}
                margin={{ top: 8, right: 16, left: 0, bottom: 4 }}
              >
                <CartesianGrid strokeDasharray="3 3" stroke={gridColor} vertical={false} />
                <XAxis
                  dataKey="mes_label"
                  tick={{ fill: tickColor, fontSize: 11, fontWeight: 600 }}
                  axisLine={false}
                  tickLine={false}
                />
                <YAxis
                  tickFormatter={(v) => formatCopCompact(Number(v))}
                  tick={{ fill: tickColor, fontSize: 11 }}
                  axisLine={false}
                  tickLine={false}
                />
                <Tooltip
                  formatter={(value) => [formatCop(Number(value)), "Total glosado"]}
                  contentStyle={{
                    backgroundColor: isDark ? "#0f172a" : "#ffffff",
                    borderColor: isDark ? "#334155" : "#e2e8f0",
                    borderRadius: "0px",
                    fontSize: "12px",
                  }}
                />
                <Bar
                  dataKey="total_valor_glosado"
                  fill="#188DCC"
                  radius={[0, 0, 0, 0]}
                  barSize={42}
                />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      )}
    </div>
  );
}
