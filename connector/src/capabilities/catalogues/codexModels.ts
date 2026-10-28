import type { FoundFact } from "../facts/capabilityFacts.js";
import type { OfferedModel } from "../../protocol/messages.js";
import { isValidOfferedModel } from "../../protocol/validation.js";

/**
 * What a catalogue's output gave: its facts and how many rows were refused, counts only
 * (R3-6); or output that is not a catalogue at all, which is a failed read.
 */
export type CatalogueParse =
  | { readonly kind: "parsed"; readonly facts: FoundFact[]; readonly models: OfferedModel[]; readonly rejected: number }
  | { readonly kind: "malformed" };

/**
 * Codex's model catalogue as `codex debug models` prints it: `{"models": [...]}` with each
 * model's `slug`, the ID its sessions offer, and `display_name` for the picker, plus
 * `context_window`, the window the catalogue states. A hidden model (`visibility`
 * `hide`) is not offered and a model without a window states none: neither is refused. A
 * row that is not an object, has no usable `slug` or states a window that is not a positive
 * integer is refused and counted. `evidence` names the command that printed it.
 */
export function codexModelCatalogue(output: string, evidence: string): CatalogueParse {
  let parsed: unknown;
  try {
    parsed = JSON.parse(output);
  } catch {
    return { kind: "malformed" };
  }
  if (!isRecord(parsed) || !Array.isArray(parsed["models"])) return { kind: "malformed" };
  const facts: FoundFact[] = [];
  const models: OfferedModel[] = [];
  let rejected = 0;
  for (const model of parsed["models"] as unknown[]) {
    if (!isRecord(model)) {
      rejected += 1;
      continue;
    }
    if (model["visibility"] === "hide") continue;
    const slug = model["slug"];
    const name = model["display_name"];
    if (typeof slug === "string" && typeof name === "string") {
      const offered = { model_id: slug, display_name: name };
      if (isValidOfferedModel(offered)) models.push(offered);
    }
    const window = model["context_window"];
    if (typeof slug !== "string" || slug === "") rejected += 1;
    else if (window === undefined || window === null) continue;
    else if (!isPositiveInteger(window)) rejected += 1;
    else facts.push({ modelId: slug, key: "context_tokens", value: window, evidence: `${evidence}: context_window` });
  }
  return { kind: "parsed", facts, models, rejected };
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function isPositiveInteger(value: unknown): value is number {
  return typeof value === "number" && Number.isSafeInteger(value) && value > 0;
}
