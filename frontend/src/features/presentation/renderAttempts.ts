import { useState } from "react";

/**
 * What a visit already rendered by itself (IM-DOCUMENTS "There by default"): one automatic
 * render per document version and state of its results while the caller stays mounted, so
 * the place that keeps the visit holds it, above anything that replaces the presentation.
 */
export function useRenderAttempts(): Set<string> {
  return useState(() => new Set<string>())[0];
}
