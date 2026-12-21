// Shared constants for the report workspace tabs.

// Footer placeholder: invoice counts are never summed across rows (an invoice can repeat).
export const NO_SUM = "—";

export interface EmptyActions {
  onClearTableFilters?: () => void;
  onResetFilters?: () => void;
}
