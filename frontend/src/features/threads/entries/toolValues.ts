import { enumMembers } from "../../../api/apiSchema";
import { readCheckRun, type CheckRun } from "../../../api/content/reviewDecoders";
import { isJsonObject, JsonContractError } from "../../../api/http/jsonDecoding";
import type { ToolValueOutput } from "../../../api/threads/liveMessages";

/**
 * How a tool run's values read in the Thread (processes.md P-6, P-7): what each value kind
 * shows at a glance, and how long a run took. The full value stays one click away as JSON,
 * so nothing a tool produced is hidden.
 */

export type ValueKind = ToolValueOutput["value_kind"];

export const VALUE_KINDS = enumMembers<ValueKind>({
  text: true,
  choice: true,
  annotations: true,
  change_set: true,
  text_units: true,
  item: true,
  item_refs: true,
  term_cards: true,
  check_report: true,
  derived: true,
  workspace_file: true,
  corpus_import: true,
});

/** At most this many units or references are listed; the rest are counted. */
export const PREVIEW_ITEMS = 5;

export type ValuePreview =
  | { readonly kind: "text"; readonly text: string }
  | { readonly kind: "units"; readonly units: readonly { readonly reference: string; readonly text: string }[]; readonly more: number }
  | { readonly kind: "references"; readonly references: readonly string[]; readonly more: number }
  | { readonly kind: "item"; readonly reference: string | null; readonly itemKind: string | null }
  | { readonly kind: "checks"; readonly run: CheckRun; readonly changeSetId: string | null }
  | { readonly kind: "documents"; readonly count: number }
  | { readonly kind: "none" };

/** A short view of a value; `none` when only the JSON says it well. */
export function valuePreview(kind: ValueKind, value: unknown): ValuePreview {
  if ((kind === "text" || kind === "choice") && typeof value === "string") {
    return { kind: "text", text: value };
  }
  if (kind === "text_units" && Array.isArray(value)) {
    const units = value.flatMap((unit) =>
      isJsonObject(unit) && typeof unit["unit"] === "string" && typeof unit["text"] === "string" ? [{ reference: unit["unit"], text: unit["text"] }] : [],
    );
    return { kind: "units", units: units.slice(0, PREVIEW_ITEMS), more: Math.max(0, units.length - PREVIEW_ITEMS) };
  }
  if (kind === "item_refs" && Array.isArray(value)) {
    const references = value.filter((reference): reference is string => typeof reference === "string");
    return { kind: "references", references: references.slice(0, PREVIEW_ITEMS), more: Math.max(0, references.length - PREVIEW_ITEMS) };
  }
  if (kind === "item" && isJsonObject(value)) {
    const reference = value["ref"];
    const itemKind = value["kind"];
    return { kind: "item", reference: typeof reference === "string" ? reference : null, itemKind: typeof itemKind === "string" ? itemKind : null };
  }
  if (kind === "check_report") {
    return checksPreview(value);
  }
  if (kind === "workspace_file" && isJsonObject(value) && typeof value["path"] === "string") {
    return { kind: "text", text: value["path"] };
  }
  if (kind === "corpus_import" && isJsonObject(value) && typeof value["document_count"] === "number") {
    return { kind: "documents", count: value["document_count"] };
  }
  return { kind: "none" };
}

/** A check report reads like the review's checks; one that does not fit stays JSON. */
function checksPreview(value: unknown): ValuePreview {
  try {
    const changeSetId = isJsonObject(value) ? value["change_set_id"] : null;
    return { kind: "checks", run: readCheckRun(value), changeSetId: typeof changeSetId === "string" ? changeSetId : null };
  } catch (error) {
    if (error instanceof JsonContractError) {
      return { kind: "none" };
    }
    throw error;
  }
}

/** Milliseconds between two ISO 8601 times, or `null` if either is missing or unreadable. */
export function runDurationMilliseconds(startedAt: string | null, finishedAt: string | null): number | null {
  if (startedAt === null || finishedAt === null) {
    return null;
  }
  const duration = Date.parse(finishedAt) - Date.parse(startedAt);
  return Number.isNaN(duration) || duration < 0 ? null : duration;
}

/** "850 ms", "1.1 s", "2 min 5 s", in the user's language. */
export function formatDuration(milliseconds: number, language: string | undefined): string {
  if (milliseconds < 1000) {
    return new Intl.NumberFormat(language, { style: "unit", unit: "millisecond", maximumFractionDigits: 0 }).format(milliseconds);
  }
  if (milliseconds < 60_000) {
    return new Intl.NumberFormat(language, { style: "unit", unit: "second", maximumFractionDigits: 1 }).format(milliseconds / 1000);
  }
  const minutes = Math.floor(milliseconds / 60_000);
  const seconds = Math.round((milliseconds % 60_000) / 1000);
  const unit = (value: number, name: "minute" | "second") => new Intl.NumberFormat(language, { style: "unit", unit: name, unitDisplay: "short" }).format(value);
  return seconds === 0 ? unit(minutes, "minute") : `${unit(minutes, "minute")} ${unit(seconds, "second")}`;
}
