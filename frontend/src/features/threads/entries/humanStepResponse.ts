import type { HumanStepRequestedPayload } from "../../../api/threads/liveMessages";
import { isJsonObject } from "../../../api/http/jsonDecoding";
import { RELEASE_PARTS, type ReleasePart } from "../../knowledgeData/releases/releaseRequest";

/**
 * A human step's response definition (workflows.md W-11), read once for the answer form
 * and for the log, which shows an answer beside what it reviewed.
 */

export type HumanStepInput = HumanStepRequestedPayload["inputs"][number];

export type ResponseDefinition =
  | { readonly kind: "text" }
  | { readonly kind: "choice"; readonly options: readonly { key: string; label: string }[] }
  | { readonly kind: "review_output"; readonly input: string; readonly commentRequired: boolean }
  | { readonly kind: "workspace_file"; readonly suffixes: readonly string[] }
  | { readonly kind: "release_part"; readonly part: ReleasePart; readonly input: string | null };

/** The step's response definition, read leniently: the entry stores it as plain JSON. */
export function responseDefinition(response: HumanStepRequestedPayload["response"]): ResponseDefinition {
  const kind = response["kind"];
  if (kind === "choice" && Array.isArray(response["options"])) {
    const options = (response["options"] as unknown[]).flatMap((option) => {
      if (!isJsonObject(option)) return [];
      const { key, label } = option;
      return typeof key === "string" && typeof label === "string" ? [{ key, label }] : [];
    });
    return { kind: "choice", options };
  }
  if (kind === "review_output" && typeof response["input"] === "string") {
    return { kind: "review_output", input: response["input"], commentRequired: response["comment"] === "required" };
  }
  if (kind === "release_part" && isReleasePart(response["part"])) {
    return { kind: "release_part", part: response["part"], input: typeof response["input"] === "string" ? response["input"] : null };
  }
  if (kind === "workspace_file") {
    const suffixes = Array.isArray(response["suffixes"]) ? (response["suffixes"] as unknown[]).filter((suffix): suffix is string => typeof suffix === "string") : [];
    return { kind: "workspace_file", suffixes };
  }
  return { kind: "text" };
}

/** The input a review step reviews, or a release step builds on, as its request froze it; `undefined` for any other step. */
export function reviewedInputOf(payload: HumanStepRequestedPayload): HumanStepInput | undefined {
  const definition = responseDefinition(payload.response);
  const slot = definition.kind === "review_output" || definition.kind === "release_part" ? definition.input : null;
  return slot === null ? undefined : payload.inputs.find((input) => input.slot === slot);
}

function isReleasePart(value: unknown): value is ReleasePart {
  return RELEASE_PARTS.some((part) => part === value);
}
