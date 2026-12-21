import { AlertCircle, Inbox, RotateCcw } from "lucide-react";
import { SQL_DOWN_TITLE } from "@/hooks/requestUtils";

type StateMessageProps =
  | {
      variant: "empty";
      title?: string;
      message?: string;
      onClearTableFilters?: () => void;
      onResetFilters?: () => void;
    }
  | {
      variant: "error";
      sqlDown: boolean;
      message: string;
      onRetry: () => void;
    };

export function StateMessage(props: StateMessageProps) {
  if (props.variant === "error") {
    return (
      <div
        role="alert"
        className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-[var(--sev-critical-border)] bg-[var(--sev-critical-bg)] px-4 py-3 text-xs text-[var(--sev-critical-fg)]"
      >
        <div className="flex items-center gap-2">
          <AlertCircle className="h-4 w-4 shrink-0" aria-hidden="true" />
          <div>
            <strong>{props.sqlDown ? SQL_DOWN_TITLE : "No se pudieron consultar los datos"}</strong>
            <p>{props.message}</p>
          </div>
        </div>
        <button
          type="button"
          onClick={props.onRetry}
          className="focus-ring-clinical inline-flex items-center gap-1 rounded-lg border border-[var(--sev-critical-border)] bg-[var(--bg-canvas)] px-3 py-1.5 font-semibold"
        >
          <RotateCcw className="h-3.5 w-3.5" aria-hidden="true" />
          Reintentar
        </button>
      </div>
    );
  }

  const { onClearTableFilters, onResetFilters } = props;
  const clear = onClearTableFilters ?? onResetFilters;
  return (
    <div role="status" className="flex flex-col items-center gap-2 px-4 py-10 text-center text-xs text-[var(--text-muted)]">
      <Inbox className="h-6 w-6" aria-hidden="true" />
      <p className="text-sm font-semibold text-[var(--text-primary)]">
        {onClearTableFilters ? "Sin resultados para los filtros de la tabla" : props.title ?? "Sin datos en el periodo"}
      </p>
      <p>
        {onClearTableFilters
          ? "Ajusta la búsqueda o limpia los filtros para volver a ver las filas."
          : props.message ?? "Amplía el rango de fechas o quita los filtros del informe."}
      </p>
      {clear && (
        <button
          type="button"
          onClick={clear}
          className="focus-ring-clinical rounded-lg border border-[var(--border-default)] bg-[var(--bg-canvas)] px-3 py-1.5 font-medium text-[var(--accent-primary)] hover:border-[var(--accent-primary)]"
        >
          {onClearTableFilters ? "Limpiar filtros de la tabla" : "Quitar filtros"}
        </button>
      )}
    </div>
  );
}
