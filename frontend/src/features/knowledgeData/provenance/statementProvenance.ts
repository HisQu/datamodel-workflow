import type { CurationDecision, Extraction, Statement } from "../../../api/knowledgeData/knowledgeDataDecoders";
import { parseContentAddress } from "../../../shared/references/contentReferences";

/**
 * The provenance of one extracted statement, as rows the panel shows: its exact source,
 * the Thread entry that holds it, the versions the step used, the model and the people
 * (knowledge-data.md K-2, K-3). Every value is a recorded fact; nothing is derived from
 * what the model wrote. Pure, so the panel only renders.
 */

export type ProvenanceLink =
  | { readonly kind: "segment"; readonly documentId: string; readonly version: string; readonly segmentPath: string }
  | { readonly kind: "threadEntry"; readonly threadId: string; readonly entry: number }
  | { readonly kind: "item"; readonly reference: string }
  | { readonly kind: "person"; readonly userId: string };

export interface ProvenanceRow {
  /** The row's label key under `data.provenance.rows`. */
  readonly key: ProvenanceRowKey;
  readonly value: string;
  readonly link: ProvenanceLink | null;
}

export type ProvenanceRowKey =
  | "segment"
  | "span"
  | "quote"
  | "label"
  | "ontologyTerms"
  | "threadEntry"
  | "generatedBy"
  | "stepKey"
  | "workflow"
  | "step"
  | "prompt"
  | "contentVersion"
  | "corpusVersion"
  | "model"
  | "agent"
  | "route"
  | "host"
  | "requestedBy"
  | "started"
  | "finished"
  | "inputDigest"
  | "referencesRead"
  | "reviewer"
  | "reviewedOutput"
  | "curator"
  | "mapping";

export function statementProvenance(extraction: Extraction, statement: Statement): readonly ProvenanceRow[] {
  return [
    ...sourceRows(extraction, statement),
    ...generationRows(extraction),
    ...curationRows(extraction.decisions),
    { key: "mapping", value: extraction.mappingVersion, link: null },
  ];
}

function sourceRows(extraction: Extraction, statement: Statement): ProvenanceRow[] {
  const address = parseContentAddress(statement.segment);
  const segmentLink: ProvenanceLink | null =
    address?.document.version != null && address.segmentPath !== null
      ? { kind: "segment", documentId: address.document.documentId, version: address.document.version, segmentPath: address.segmentPath }
      : null;
  return [
    { key: "segment", value: statement.segment, link: segmentLink },
    { key: "span", value: `${String(statement.start)}–${String(statement.end)}`, link: null },
    { key: "quote", value: statement.quote, link: null },
    { key: "label", value: statement.label, link: null },
    ...(statement.ontologyTerms.length > 0 ? [{ key: "ontologyTerms" as const, value: statement.ontologyTerms.join(", "), link: null }] : []),
    {
      key: "threadEntry",
      value: `${extraction.threadId}#${String(extraction.outputEntry)}`,
      link: { kind: "threadEntry", threadId: extraction.threadId, entry: extraction.outputEntry },
    },
  ];
}

function generationRows(extraction: Extraction): ProvenanceRow[] {
  const generation = extraction.generation;
  if (generation.kind === "carried_forward") {
    return [
      { key: "generatedBy", value: "carried_forward", link: null },
      { key: "reviewedOutput", value: generation.revises, link: null },
      { key: "curator", value: "carried_forward", link: { kind: "person", userId: generation.curator } },
      { key: "finished", value: generation.at, link: null },
    ];
  }
  if (generation.kind === "human_review") {
    const reviewed = generation.reviewedOutput === null ? null : parseEntry(generation.reviewedOutput);
    return [
      { key: "generatedBy", value: "human_review", link: null },
      { key: "stepKey", value: generation.stepKey, link: null },
      { key: "step", value: generation.step, link: { kind: "item", reference: generation.step } },
      { key: "reviewer", value: generation.reviewer, link: { kind: "person", userId: generation.reviewer } },
      ...(generation.reviewedOutput !== null
        ? [{ key: "reviewedOutput" as const, value: generation.reviewedOutput, link: reviewed }]
        : []),
    ];
  }
  const ran = generation.ran;
  const model = ran?.model ?? generation.route.requestedModel ?? null;
  const optional = (key: ProvenanceRowKey, value: string | null, link: ProvenanceLink | null = null): ProvenanceRow[] =>
    value === null ? [] : [{ key, value, link }];
  return [
    { key: "generatedBy", value: "agent_turn", link: null },
    ...optional("stepKey", generation.stepKey),
    ...optional("workflow", generation.workflow, itemLink(generation.workflow)),
    ...optional("step", generation.step, itemLink(generation.step)),
    ...optional("prompt", generation.prompt, itemLink(generation.prompt)),
    { key: "contentVersion", value: generation.contentVersion, link: null },
    ...optional("corpusVersion", generation.corpusVersion),
    ...optional("model", model),
    ...optional("agent", ran === null ? null : [ran.name, ran.version].filter((part) => part !== null).join(" ")),
    { key: "route", value: `${generation.route.kind}: ${generation.route.name}`, link: null },
    { key: "host", value: generation.host, link: { kind: "person", userId: generation.host } },
    ...optional("requestedBy", generation.requestedBy, generation.requestedBy === null ? null : { kind: "person", userId: generation.requestedBy }),
    ...optional("started", generation.startedAt),
    ...optional("finished", generation.finishedAt),
    { key: "inputDigest", value: generation.inputDigest, link: null },
    { key: "referencesRead", value: String(generation.referencesRead.length), link: null },
  ];
}

function curationRows(decisions: readonly CurationDecision[]): ProvenanceRow[] {
  return decisions.map((decision) => ({
    key: "curator",
    value: decision.kind,
    link: { kind: "person", userId: decision.curator },
  }));
}

function itemLink(reference: string | null): ProvenanceLink | null {
  return reference === null ? null : { kind: "item", reference };
}

function parseEntry(text: string): ProvenanceLink | null {
  // A carried revision (`<thread>#<n>/r<k>`) lives in its output entry.
  const [threadId, reference = ""] = text.split("#");
  const number = Number(reference.split("/r")[0]);
  return threadId === undefined || !Number.isInteger(number) || number < 1 ? null : { kind: "threadEntry", threadId, entry: number };
}
