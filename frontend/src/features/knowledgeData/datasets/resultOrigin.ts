import type { Extraction } from "../../../api/knowledgeData/knowledgeDataDecoders";

/**
 * Who made an accepted result and who accepted it, as the release step lists each result
 * (Johannes, 12 Nov 10:50: "no overview what actually is released there"). Recorded facts
 * only (K-2, K-3), read from the result's generation and its curation decisions. Pure.
 */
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
    .reduce<Extraction["decisions"][number] | undefined>((newest, decision) => (newest === undefined || Date.parse(decision.at) > Date.parse(newest.at) ? decision : newest), undefined);
  return { made, accepted: acceptance === undefined ? null : { curator: acceptance.curator, at: acceptance.at } };
}
