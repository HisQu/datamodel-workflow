import type { FoundFact } from "../facts/capabilityFacts.js";

/**
 * Facts from Codex's model catalogue as `codex debug models` prints it: `{"models": [...]}`
 * with each model's `slug`, the ID its sessions offer. Only `context_window` is read, the
 * window the catalogue states for the model; other fields are left out. A model the
 * catalogue hides (`visibility` `hide`) is not offered, so it gets no facts. Output of
 * another shape gives no facts rather than an error: the catalogue is the agent's own.
 * `evidence` names the command that printed it.
 */
export function codexModelFacts(output: string, evidence: string): FoundFact[] {
  let parsed: unknown;
  try {
    parsed = JSON.parse(output);
  } catch {
    return [];
  }
  const models = isRecord(parsed) && Array.isArray(parsed["models"]) ? (parsed["models"] as unknown[]) : [];
  return models.flatMap((model): FoundFact[] => {
    if (!isRecord(model) || model["visibility"] === "hide") return [];
    const slug = model["slug"];
    const window = model["context_window"];
    if (typeof slug !== "string" || slug === "" || !isPositiveInteger(window)) return [];
    return [{ modelId: slug, key: "context_tokens", value: window, evidence: `${evidence}: context_window` }];
  });
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function isPositiveInteger(value: unknown): value is number {
  return typeof value === "number" && Number.isSafeInteger(value) && value > 0;
}
