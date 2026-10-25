import { useEffect } from "react";
import { useSearchParams } from "react-router";
import { readAuthoredItem } from "../../../api/content/authoring/processAuthoringApi";
import { WORKFLOW_ADD_PARAMETER } from "../../../shared/routing/appPaths";
import { reportUiError, toUiError } from "../../../errors/uiError";
import { parseDocumentVersionRef } from "../../../shared/references/contentReferences";
import type { WorkflowRole } from "../model/workflowDraft";
import type { PaletteItem } from "./paletteDrag";

/** Resolve the pinned handoff, never replace it with the library's newer version. */
export async function carriedItem(reference: string, selfItemId: string, signal: AbortSignal): Promise<PaletteItem | null> {
  if (parseDocumentVersionRef(reference) === null) return null;
  const item = await readAuthoredItem(reference, signal);
  if (item.itemId === selfItemId || (item.kind !== "step" && item.kind !== "workflow")) return null;
  return { kind: item.kind, reference: item.reference, name: item.name };
}

/** Consume once, preserving all other editor URL state. Nothing is committed here. */
export function useCarriedItem(selfItemId: string, add: (item: PaletteItem, role: WorkflowRole) => void, invalid: () => void): void {
  const [parameters, setParameters] = useSearchParams();
  const reference = parameters.get(WORKFLOW_ADD_PARAMETER);
  useEffect(() => {
    if (reference === null) return;
    const controller = new AbortController();
    void carriedItem(reference, selfItemId, controller.signal).then(
      (item) => {
        if (controller.signal.aborted) return;
        if (item === null) invalid();
        else add(item, "main");
        setParameters((current) => {
          const next = new URLSearchParams(current);
          next.delete(WORKFLOW_ADD_PARAMETER);
          return next;
        }, { replace: true });
      },
      (caught: unknown) => { if (!controller.signal.aborted) reportUiError(toUiError(caught)); },
    );
    return () => { controller.abort(); };
  }, [reference, selfItemId, add, invalid, setParameters]);
}
