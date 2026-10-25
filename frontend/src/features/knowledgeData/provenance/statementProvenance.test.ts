import { describe, expect, it } from "vitest";
import { readExtraction } from "../../../api/knowledgeData/knowledgeDataDecoders";
import { statementProvenance } from "./statementProvenance";

const DOCUMENT = "0192f0c1-7a3e-7c4d-9b1a-3f5e6d7c8b9a@1111111111111111111111111111111111111111";
const THREAD = "0192f0c1-7a3e-7c4d-9b1a-3f5e6d7c8b9b";
const HOST = "0192f0c1-7a3e-7c4d-9b1a-3f5e6d7c8b9c";
const CURATOR = "0192f0c1-7a3e-7c4d-9b1a-3f5e6d7c8b9d";

/** A fictional result as the server sends it: one annotation of an invented register. */
const body = {
  lineage: { accepted_head: null, pending: [] },
  working_state_of: null, superseded: [], skipped: [],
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
      references_read: [DOCUMENT],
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
  decisions: [{ decision_id: "0192f0c1-7a3e-7c4d-9b1a-3f5e6d7c8ba3", kind: "accept", curator: CURATOR, comment: "", at: "2026-10-19T10:00:00.000Z" }],
  mapping_version: "dmw-provenance@1",
  assertion_digest: `sha256:${"b".repeat(64)}`,
  provenance_digest: `sha256:${"c".repeat(64)}`,
  can_decide: false,
};

describe("statementProvenance", () => {
  const extraction = readExtraction(body);
  const [statement] = extraction.statements;

  it("links a statement to its exact segment, its Thread entry, its model and its curator", () => {
    expect(statement).toBeDefined();
    const rows = statement === undefined ? [] : statementProvenance(extraction, statement);
    const byKey = new Map(rows.map((row) => [row.key, row]));

    expect(byKey.get("segment")?.link).toEqual({
      kind: "segment",
      documentId: "0192f0c1-7a3e-7c4d-9b1a-3f5e6d7c8b9a",
      version: "1111111111111111111111111111111111111111",
      segmentPath: "head",
    });
    expect(byKey.get("span")?.value).toBe("0–14");
    expect(byKey.get("threadEntry")?.link).toEqual({ kind: "threadEntry", threadId: THREAD, entry: 7 });
    expect(byKey.get("model")?.value).toBe("fictional-model-1");
    expect(byKey.get("host")?.link).toEqual({ kind: "person", userId: HOST });
    expect(byKey.get("curator")?.link).toEqual({ kind: "person", userId: CURATOR });
    expect(byKey.has("workflow")).toBe(false);
  });

  it("links a review of a carried revision to the revision's output entry", () => {
    const generation = { kind: "human_review", step_request_entry: 9, step_key: "review", step: body.facts.generation.step, reviewer: CURATOR, reviewed_output: `${THREAD}#7/r1` };
    const reviewed = readExtraction({ ...body, facts: { ...body.facts, generation } });
    const rows = statement === undefined ? [] : statementProvenance(reviewed, statement);

    expect(rows.find((row) => row.key === "reviewedOutput")?.link).toEqual({ kind: "threadEntry", threadId: THREAD, entry: 7 });
  });
});
