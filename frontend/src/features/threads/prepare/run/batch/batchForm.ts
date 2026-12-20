import type { TFunction } from "i18next";
import type { BatchSettings, HumanStepHandling, SourceScope } from "../../../../../api/threads/batchesApi";

/** The "Runs" choice as the form names it: one Run per document, or per unit of a type, named by `nameSegment`. */
export function runsChoiceLabel(
  unitType: string | null,
  nameSegment: (segmentType: string) => string,
  t: TFunction,
): string {
  return unitType === null
    ? t("batches.start.perDocument")
    : t("batches.start.eachUnit", { unit: nameSegment(unitType) });
}

/**
 * A batch's choices in the Run's preparation (SB-21), as the person leaves them: which documents of the corpus
 * version, optionally one Run per unit of one type in them (such as each regest of a vita), and how it runs.
 */
export interface BatchForm {
  /** `chosen`: the documents the preparation lists; `corpus`: all of its corpus version; `metadata`: those with a value. */
  readonly documents: "chosen" | "corpus" | "metadata";
  readonly field: string;
  readonly value: string;
  /** `null`: one Run per document; otherwise one per unit of this type, as the corpus declares its units. */
  readonly unitType: string | null;
  /** Empty: as many at once as the DMW Connector allows. */
  readonly concurrency: string;
  readonly humanSteps: HumanStepHandling;
  readonly grouping: "per_item" | "chunked";
  readonly chunkSize: string;
  /** Start with the vetted Run's permission profile and tools (UC-8); off: a start's defaults. */
  readonly keepsVetted: boolean;
}

export const NEW_BATCH: BatchForm = {
  documents: "chosen",
  field: "",
  value: "",
  unitType: null,
  concurrency: "",
  humanSteps: "queue",
  grouping: "per_item",
  chunkSize: "10",
  keepsVetted: true,
};

export type BatchProblem = "noDocuments" | "noMetadata" | "settings";

/** The scope (`source_scope@1`, V-1) and settings the form names, or the reason it names none yet. */
export function batchPlanOf(
  form: BatchForm,
  chosenKeys: readonly string[],
): { readonly scope: SourceScope; readonly settings: BatchSettings } | { readonly problem: BatchProblem } {
  let base: SourceScope;
  switch (form.documents) {
    case "corpus":
      base = { corpus: "bound" };
      break;
    case "chosen":
      if (chosenKeys.length === 0) return { problem: "noDocuments" };
      base = { documents: [...new Set(chosenKeys)] };
      break;
    case "metadata": {
      const field = form.field.trim();
      const value = form.value.trim();
      if (field === "" || value === "") return { problem: "noMetadata" };
      base = { metadata: { [field]: value } };
      break;
    }
  }
  const concurrency = form.concurrency.trim() === "" ? null : Number(form.concurrency);
  const chunk = Number(form.chunkSize);
  const whole = (count: number | null) => count === null || (Number.isInteger(count) && count >= 1);
  if (!whole(concurrency) || (form.grouping === "chunked" && !whole(chunk))) return { problem: "settings" };
  return {
    scope: form.unitType === null ? base : { segments: { type: form.unitType, within: base } },
    settings: {
      concurrency,
      human_steps: form.humanSteps,
      change_sets:
        form.grouping === "per_item" ? { mode: "per_item" } : { mode: "chunked", items_per_change_set: chunk },
    },
  };
}
