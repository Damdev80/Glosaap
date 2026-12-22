"use client";

import React from "react";
import { AnimatePresence, motion } from "framer-motion";
import { AlertCircle, CheckCircle2, X } from "lucide-react";
import { TRANSITION_FAST } from "@/lib/motion";

interface ShortcutsDialogProps {
  open: boolean;
  reducedMotion: boolean;
  onClose: () => void;
}

// Keyboard Shortcuts Help Popover
export function ShortcutsDialog({ open, reducedMotion, onClose }: ShortcutsDialogProps) {
  return (
    <AnimatePresence>
      {open && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/35 p-4"
          role="dialog"
          aria-modal="true"
          aria-label="Atajos de teclado"
        >
          <motion.div
            initial={reducedMotion ? false : { opacity: 0, scale: 0.98 }}
            animate={{ opacity: 1, scale: 1 }}
            exit={{ opacity: 0 }}
            transition={TRANSITION_FAST}
            style={{ boxShadow: "var(--shadow-popover)" }}
            className="w-full max-w-md rounded-2xl border border-[var(--border-default)] bg-[var(--bg-surface-elevated)] p-5 text-xs"
          >
            <div className="mb-3 flex items-center justify-between border-b border-[var(--border-subtle)] pb-2">
              <span className="font-bold text-[var(--text-primary)]">
                Atajos de Teclado
              </span>
              <button
                type="button"
                onClick={onClose}
                aria-label="Cerrar ayuda"
                className="focus-ring-clinical rounded-lg p-1 text-[var(--text-muted)] hover:text-[var(--text-primary)]"
              >
                <X className="h-4 w-4" aria-hidden="true" />
              </button>
            </div>
            <div className="space-y-2">
              {[
                ["Ctrl + K", "Enfocar busqueda global"],
                ["Alt + 1", "Ir a Centros de Costo"],
                ["Alt + 2 .. 7", "Cambiar entre vistas de informe"],
                ["Alt + R", "Actualizar datos del corte"],
                ["?", "Abrir o cerrar esta guia"],
                ["Esc", "Cerrar paneles o ayuda"],
              ].map(([keyCombo, desc]) => (
                <div key={keyCombo} className="flex items-center justify-between">
                  <span className="text-[var(--text-secondary)]">{desc}</span>
                  <kbd className="rounded-md border border-[var(--border-default)] bg-[var(--bg-surface-1)] px-2 py-0.5 font-mono text-[11px] font-bold text-[var(--text-primary)]">
                    {keyCombo}
                  </kbd>
                </div>
              ))}
            </div>
          </motion.div>
        </div>
      )}
    </AnimatePresence>
  );
}

interface ExportToastsProps {
  exportError: string | null;
  exportToast: string | null;
  reducedMotion: boolean;
  onDismissError: () => void;
}

export function ExportToasts({
  exportError,
  exportToast,
  reducedMotion,
  onDismissError,
}: ExportToastsProps) {
  return (
    <>
      {/* Export Error Toast */}
      <AnimatePresence>
        {exportError && (
          <motion.div
            role="alert"
            initial={reducedMotion ? false : { opacity: 0, y: 12 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: 12 }}
            transition={TRANSITION_FAST}
            style={{ boxShadow: "var(--shadow-popover)" }}
            className="fixed bottom-4 right-4 z-50 flex max-w-md items-center gap-2 rounded-2xl border border-[var(--sev-critical-border)] bg-[var(--sev-critical-bg)] px-4 py-2.5 text-xs font-semibold text-[var(--sev-critical-fg)]"
          >
            <AlertCircle className="h-4 w-4 shrink-0" aria-hidden="true" />
            <span>{exportError}</span>
            <button
              type="button"
              onClick={onDismissError}
              aria-label="Cerrar aviso"
              className="focus-ring-clinical rounded-lg p-0.5 hover:opacity-80"
            >
              <X className="h-3.5 w-3.5" aria-hidden="true" />
            </button>
          </motion.div>
        )}
      </AnimatePresence>

      {/* Export Confirmation Toast */}
      <AnimatePresence>
        {exportToast && (
          <motion.div
            initial={reducedMotion ? false : { opacity: 0, y: 12 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: 12 }}
            transition={TRANSITION_FAST}
            style={{ boxShadow: "var(--shadow-popover)" }}
            className="fixed bottom-4 right-4 z-50 flex items-center gap-2 rounded-2xl border border-emerald-500 bg-[var(--bg-surface-elevated)] px-4 py-2.5 text-xs font-semibold text-[var(--text-primary)]"
          >
            <CheckCircle2 className="h-4 w-4 text-[var(--sev-low-bar)]" aria-hidden="true" />
            <span>{exportToast}</span>
          </motion.div>
        )}
      </AnimatePresence>
    </>
  );
}
