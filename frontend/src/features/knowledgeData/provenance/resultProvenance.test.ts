import { describe, expect, it } from "vitest";
import { readExtraction } from "../../../api/knowledgeData/knowledgeDataDecoders";
import { resultProvenance } from "./resultProvenance";

const DOCUMENT = "0192f0c1-7a3e-7c4d-9b1a-3f5e6d7c8b9a@1111111111111111111111111111111111111111";
const GUIDELINE = "0192f0c1-7a3e-7c4d-9b1a-3f5e6d7c8b9b@2222222222222222222222222222222222222222";
const THREAD = "0192f0c1-7a3e-7c4d-9b1a-3f5e6d7c8b9b";
const HOST = "0192f0c1-7a3e-7c4d-9b1a-3f5e6d7c8b9c";
const CURATOR = "0192f0c1-7a3e-7c4d-9b1a-3f5e6d7c8b9d";

/** A fictional result as the server sends it: one annotation of an invented register. */
const body = {
  lineage: { accepted_head: null, pending: [] },
  working_state_of: null,
  superseded: [],
  skipped: [],
  source: `${THREAD}#7`,
  iri: `http://dmw.example.invalid/id/extractions/${THREAD}/7`,
  provenance_graph: `http://dmw.example.invalid/id/extractions/${THREAD}/7/provenance`,
  state: "accepted",
  recorded_at: "2026-10-19T09:30:15.123Z",
  facts: {
    project_id: "0192f0c1-7a3e-7c4d-9b1a-3f5e6d7c8b9e",
    thread_id: THREAD,
    output_entry: 7,
    recorded_at: "2026-10-19T09:30:15.123Z",
    document: DOCUMENT,
    label_list: "0192f0c1-7a3e-7c4d-9b1a-3f5e6d7c8b9f@2222222222222222222222222222222222222222",
    annotations: [],
    labels: [],
    generation: {
      kind: "agent_turn",
      turn_id: "0192f0c1-7a3e-7c4d-9b1a-3f5e6d7c8ba0",
      request_entry: 5,
      result_entry: 8,
      step_key: "annotate",
      workflow: null,
      step: "0192f0c1-7a3e-7c4d-9b1a-3f5e6d7c8ba1@4444444444444444444444444444444444444444",
      prompt: null,
      content_version: "0192f0c1-7a3e-7c4d-9b1a-3f5e6d7c8ba2@7777777777777777777777777777777777777777",
      corpus_version: null,
      subject: DOCUMENT,
      references_read: [DOCUMENT, GUIDELINE],
      input_entries: [],
      input_digest: `sha256:${"a".repeat(64)}`,
      route: { kind: "agent", name: "fake-agent", requested_model: null },
      ran: { name: "fake-agent", version: "1.0.0", model: "fictional-model-1" },
      host: HOST,
      connector_id: null,
      requested_by: null,
      covered_message_authors: [],
      requested_at: "2026-10-19T09:30:00.000Z",
      started_at: null,
      finished_at: null,
      server_version: "0.1.0",
    },
  },
  instance_statements: [],
  statements: [
    {
      number: 1,
      iri: `http://dmw.example.invalid/id/extractions/${THREAD}/7/annotations/1`,
      segment: `${DOCUMENT}#head`,
      segment_iri: "http://dmw.example.invalid/id/items/x/versions/y/segments/head",
      start: 0,
      end: 14,
      quote: "Ada of Elsewhy",
      label: "person",
      label_iri: "http://dmw.example.invalid/id/items/x/versions/y/labels/person",
      ontology_terms: [],
      note: "",
    },
  ],
  decisions: [
    {
      decision_id: "0192f0c1-7a3e-7c4d-9b1a-3f5e6d7c8ba3",
      kind: "accept",
      curator: CURATOR,
      comment: "",
      at: "2026-10-19T10:00:00.000Z",
    },
  ],
  mapping_version: "dmw-provenance@1",
  assertion_digest: `sha256:${"b".repeat(64)}`,
  provenance_digest: `sha256:${"c".repeat(64)}`,
  can_decide: false,
};

describe("resultProvenance", () => {
  const extraction = readExtraction(body);

  it("shows a result's Run entry, step, versions, LLM and people by what they are, and keeps each ID for Technical details", () => {
    // Spec: FR-DATA-3 (the entry, versions, LLM and people of the step that produced it); F155 (3 Nov, decided
    // 10:58): names and links instead of raw IDs, the raw IDs under "Technische Details" only.
    const byKey = new Map(resultProvenance(extraction).map((row) => [row.key, row]));

    expect(byKey.get("threadEntry")).toEqual({
      key: "threadEntry",
      shown: { kind: "entry", threadId: THREAD, entry: 7 },
      recorded: `${THREAD}#7`,
    });
    expect(byKey.get("step")?.shown).toEqual({ kind: "item", reference: body.facts.generation.step });
    expect(byKey.get("contentVersion")?.shown).toEqual({
      kind: "modelVersion",
      reference: body.facts.generation.content_version,
    });
    expect(byKey.get("model")?.shown).toEqual({ kind: "text", text: "fictional-model-1" });
    expect(byKey.get("host")?.shown).toEqual({ kind: "pc", host: HOST });
    expect(byKey.get("curator")?.shown).toEqual({ kind: "curation", curator: CURATOR, decision: "accept" });
    expect(byKey.has("workflow")).toBe(false);
    // What produced it (issue #247): the items it read by name, not the subject it read them for.
    expect(byKey.get("referencesRead")?.shown).toEqual({ kind: "itemsRead", references: [GUIDELINE] });
    // A step key, a digest and the mapping are recorded facts, not names: Technical details alone show them.
    for (const key of ["stepKey", "inputDigest", "mapping"] as const) expect(byKey.get(key)?.shown).toBeNull();
    expect(byKey.get("inputDigest")?.recorded).toBe(`sha256:${"a".repeat(64)}`);
  });

  it("distinguishes the requested LLM from the one reported for the turn", () => {
    // Spec: FR-DATA-3, K-3. A request alone is no evidence of which LLM produced an extraction.
    const generation = body.facts.generation;
    const route = { ...generation.route, requested_model: "requested-llm" };
    const rowsFor = (ran: typeof generation.ran | null) =>
      new Map(
        resultProvenance(
          readExtraction({ ...body, facts: { ...body.facts, generation: { ...generation, route, ran } } }),
        ).map((row) => [row.key, row.shown]),
      );

    const unreported = rowsFor(null);
    expect(unreported.has("model")).toBe(false);
    expect(unreported.get("requestedLlm")).toEqual({ kind: "text", text: "requested-llm" });
    const reported = rowsFor(generation.ran);
    expect(reported.get("model")).toEqual({ kind: "text", text: "fictional-model-1" });
    expect(reported.get("requestedLlm")).toEqual({ kind: "text", text: "requested-llm" });
  });

  it("names a review by its reviewer once, and links the reviewed output of a carried revision to its output entry", () => {
    const generation = {
      kind: "human_review",
      step_request_entry: 9,
      step_key: "review",
      step: body.facts.generation.step,
      reviewer: CURATOR,
      reviewed_output: `${THREAD}#7/r1`,
    };
    const rows = resultProvenance(readExtraction({ ...body, facts: { ...body.facts, generation } }));

    expect(rows.find((row) => row.key === "generatedBy")?.shown).toEqual({ kind: "review", reviewer: CURATOR });
    expect(rows.map((row) => row.key)).not.toContain("reviewer");
    expect(rows.find((row) => row.key === "reviewedOutput")).toMatchObject({
      shown: { kind: "entry", threadId: THREAD, entry: 7 },
      recorded: `${THREAD}#7/r1`,
    });
  });
});
