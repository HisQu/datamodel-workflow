import type { Extraction } from "../../../api/knowledgeData/knowledgeDataDecoders";

/**
 * What an accepted result is, as the release lists each one wherever it shows it: in the
 * chooser, the review and the finished Run (Johannes, 12 Nov 10:50: "no overview what actually
 * is released there"; the orchestrator, 16 Nov: one summary, carried unchanged). Recorded facts
 * only (K-2, K-3), read from the result's own record. Pure.
 */
export interface ResultSummary {
  /** `<thread>#<n>`, the result's key. */
  readonly source: string;
  readonly document: string;
  readonly kind: "annotations" | "instance_data";
  /** How many statements: annotations, or statements of instance data. */
  readonly statements: number;
  readonly recordedAt: string;
  readonly origin: ResultOrigin;
  /** The Run that produced it. */
  readonly run: string;
  /** The process schema version whose step produced it; `null` where the record names none (a carried revision, a free Run, a review recorded before W-13). */
  readonly processSchema: string | null;
}

export function resultSummary(result: Extraction): ResultSummary {
  const instanceData = result.model !== null;
  return {
    source: result.source,
    document: result.document,
    kind: instanceData ? "instance_data" : "annotations",
    statements: instanceData ? result.instanceStatements.length : result.statements.length,
    recordedAt: result.recordedAt,
    origin: resultOrigin(result),
    run: result.threadId,
    processSchema: processSchemaOf(result.generation),
  };
}

/** The process schema whose step made the result: the agent step's Workflow, or the one placing the review step. */
function processSchemaOf(generation: Extraction["generation"]): string | null {
  switch (generation.kind) {
    case "agent_turn":
      return generation.workflow;
    case "human_review":
      return generation.placement?.workflow ?? null;
    case "carried_forward":
      return null;
  }
}

/** Who made an accepted result and who accepted it. */
export interface ResultOrigin {
  readonly made: ResultMaker;
  /** The newest acceptance; `null` where none is recorded. */
  readonly accepted: { readonly curator: string; readonly at: string } | null;
}

/** An agent step, started by a person; a participant's review; or a curator carrying it forward. */
export type ResultMaker =
  | { readonly by: "agent"; readonly startedBy: string }
  | { readonly by: "review"; readonly reviewer: string }
  | { readonly by: "carried"; readonly curator: string };

export function resultOrigin(extraction: Pick<Extraction, "generation" | "decisions">): ResultOrigin {
  const { generation } = extraction;
  const made: ResultMaker =
    generation.kind === "agent_turn"
      ? // The person who asked for the step; a step nobody asked for ran for the PC's person.
        { by: "agent", startedBy: generation.requestedBy ?? generation.host }
      : generation.kind === "human_review"
        ? { by: "review", reviewer: generation.reviewer }
        : { by: "carried", curator: generation.curator };
  const acceptance = extraction.decisions
    .filter((decision) => decision.kind === "accept")
    .reduce<Extraction["decisions"][number] | undefined>(
      (newest, decision) =>
        newest === undefined || Date.parse(decision.at) > Date.parse(newest.at) ? decision : newest,
      undefined,
    );
  return { made, accepted: acceptance === undefined ? null : { curator: acceptance.curator, at: acceptance.at } };
}
