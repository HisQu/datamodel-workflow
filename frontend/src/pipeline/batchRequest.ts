import { sameReference, type Recipe, type Schema } from "./types";

export interface BatchInputs {
  branch: string; ownerId: string; recipe: Recipe; documents: string[]; intent: string;
  references: string; selection: Schema["CompletionSelection"] | null; automation?: Schema["AutomationPolicy"];
  contextChoice?: Schema["WorkflowContextChoice"]; contextReference?: Schema["ArtifactRef"];
  resultSeed?: Schema["ArtifactRef"]; resultAlias: string; release?: Schema["ExtractionReleaseView"];
  authority?: Schema["ArtifactRef"];
}

/** Batch transport uses exact producer selectors instead of run input_references. */
export function batchRequest(inputs: BatchInputs): Schema["BatchRequest"] {
  if (inputs.contextReference) throw new Error("The batch API cannot carry recorded context. Use a single run for this exact saved context.");
  if (!inputs.documents.length || !inputs.intent.trim()) throw new Error("Select documents and enter an instruction.");
  const references: Record<string, Schema["ArtifactRef"]> = JSON.parse(inputs.references);
  if (!references || typeof references !== "object" || Array.isArray(references)) throw new Error("Enter saved-result references as an object.");
  if (inputs.resultSeed) {
    if (!inputs.resultAlias) throw new Error("Choose a saved-result input.");
    references[inputs.resultAlias] = inputs.resultSeed;
  }
  if (inputs.authority && Object.hasOwn(inputs.recipe.external_inputs ?? {}, "model") && (!references["external.model"] || !sameReference(references["external.model"], inputs.authority)))
    throw new Error("Bind the selected exact model authority before batching.");
  const selectors: Record<string, Schema["SavedArtifactSelector"]> = {};
  let release: Schema["ExtractionReleaseView"] | undefined;
  for (const [alias, reference] of Object.entries(references)) {
    if (alias === "external.model" && reference.kind === "release") {
      if (!inputs.release || !sameReference(reference, inputs.release.result_reference)) throw new Error("Select the release manifest before batching this release authority.");
      release = inputs.release;
      continue;
    }
    if (!reference.origin || reference.origin.sha256 !== reference.sha256) throw new Error(`Batch input ${alias} requires an exact recorded producer. Use a single run for this authority.`);
    selectors[alias] = { thread_id: reference.origin.thread_id, item_id: reference.origin.item_id,
      stage_id: reference.origin.stage_id, sha256: reference.sha256 };
  }
  return { branch: inputs.branch, recipe_id: inputs.recipe.id, document_ids: inputs.documents, intent: inputs.intent,
    selection: inputs.selection, automation: inputs.automation, context_choice: inputs.contextChoice,
    ...(inputs.recipe.source.scope === "personal" ? { personal_prompt: { owner_id: inputs.ownerId,
      set_id: inputs.recipe.id, commit_sha: inputs.recipe.source.commit_sha } } : {}),
    member_inputs: Object.fromEntries(inputs.documents.map(id => [id, { artifact_inputs: selectors }])),
    ...(release ? { release_sha256: release.release.release_sha256, candidate_sha256: release.release.candidate_sha256 } : {}),
  };
}
