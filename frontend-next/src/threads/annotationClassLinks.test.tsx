import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { annotationClassLinks } from "./annotationClassLinks";
import { RecordedResults } from "./RecordedResults";
import { recording as modelRecording } from "./threadFixtures.testSupport";
import type { JsonValue, RecordedRun } from "./threadTypes";

vi.mock("../auth", async () => {
  const { account } = await import("./threadFixtures.testSupport");
  return { useAuth: () => ({ account }) };
});
afterEach(cleanup);

function annotationRecording(labelClasses: JsonValue = { Person: "https://example.test/authored/Person" }, runId = "annotation-run"): RecordedRun {
  const result = {
    reference: { kind: "annotations", producer_id: "annotate", sha256: "c".repeat(64),
      origin: { thread_id: "producer-thread", attempt_id: runId, item_id: "annotation-item", stage_id: "annotate", sha256: "c".repeat(64) } },
    report: { valid: true, issues: [] },
    payload: { header: [{ type: "Person", value: "Ada", start: 0, end: 3 }, { type: "Unknown", value: "here" }, { type: "constructor", value: "there" }], subentries: [] },
  };
  return {
    prepared: { ...modelRecording.prepared, run_id: runId, snapshot: { closure_sha256: "a".repeat(64), commit_sha: "seed-commit" },
      steps: [{ id: "annotate", kind: "annotate", context: { guidelines: { allowed_labels: ["Person"], label_classes: labelClasses } } }] },
    checkpoints: [{ ...modelRecording.checkpoints[0], run_id: runId, step_id: "annotate", result }],
  };
}

describe("annotation class links from exact frozen producer context", () => {
  it.each(['ctrl', 'middle'])('forwards %s activation from a frozen label class link', mode => {
    const recording = annotationRecording();
    const open = vi.fn();
    render(<RecordedResults recording={recording} onOpenReference={vi.fn()} onOpenOntology={open} />);
    const link = screen.getByRole('button', { name: 'Open ontology class for Person' });
    if (mode === 'middle') fireEvent(link, new MouseEvent('auxclick', { button: 1, bubbles: true }));
    else fireEvent.click(link, { ctrlKey: true });
    expect(open).toHaveBeenCalledWith({ view: 'ontology', term_iri: 'https://example.test/authored/Person', release_sha256: 'a'.repeat(64) },
      expect.objectContaining(mode === 'middle' ? { button: 1 } : { ctrlKey: true }));
  });
  it("opens only an authored mapped label in its recorded baseline closure", () => {
    const recording = annotationRecording();
    const open = vi.fn();
    render(<RecordedResults recording={recording} onOpenReference={vi.fn()} onOpenOntology={open} />);
    fireEvent.click(screen.getByRole("button", { name: "Open ontology class for Person" }));
    expect(open).toHaveBeenCalledExactlyOnceWith({ view: "ontology", term_iri: "https://example.test/authored/Person", release_sha256: "a".repeat(64) });
    expect(screen.queryByRole("button", { name: "Open ontology class for Unknown" })).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Open ontology class for constructor" })).not.toBeInTheDocument();
  });

  it.each([null, {}, { Person: ["urn:Person", "urn:Other"] }])("omits absent or ambiguous frozen bindings (%j)", labelClasses => {
    const recording = annotationRecording(labelClasses);
    expect(annotationClassLinks(recording, recording.checkpoints[0])).toBeUndefined();
    render(<RecordedResults recording={recording} onOpenReference={vi.fn()} onOpenOntology={vi.fn()} />);
    expect(screen.queryByRole("button", { name: "Open ontology class for Person" })).not.toBeInTheDocument();
    expect(screen.getByText("Person")).toBeInTheDocument();
  });

  it("uses the selected historical checkpoint's step context and closure", () => {
    const historical = annotationRecording({ Person: "urn:HistoricalPerson" }, "historical-run");
    historical.prepared.steps.push({ id: "later-annotation", kind: "annotate", context: { guidelines: { label_classes: { Person: "urn:LaterPerson" } } } });
    const current = annotationRecording({ Person: "urn:CurrentPerson" });
    current.prepared.snapshot.closure_sha256 = "b".repeat(64);
    const open = vi.fn();
    const view = render(<RecordedResults recording={current} ordinal={0} onOpenReference={vi.fn()} onOpenOntology={open} />);
    view.rerender(<RecordedResults recording={historical} ordinal={0} onOpenReference={vi.fn()} onOpenOntology={open} />);
    fireEvent.click(screen.getByRole("button", { name: "Open ontology class for Person" }));
    expect(open).toHaveBeenCalledExactlyOnceWith({ view: "ontology", term_iri: "urn:HistoricalPerson", release_sha256: "a".repeat(64) });
  });

  it("never borrows the receiving recipe's metadata for a reused result", () => {
    const receiving = annotationRecording({ Person: "urn:ReceiverPerson" }, "receiving-run");
    receiving.checkpoints[0].result = annotationRecording().checkpoints[0].result;
    expect(annotationClassLinks(receiving, receiving.checkpoints[0])).toBeUndefined();
    render(<RecordedResults recording={receiving} onOpenReference={vi.fn()} onOpenOntology={vi.fn()} />);
    expect(screen.queryByRole("button", { name: "Open ontology class for Person" })).not.toBeInTheDocument();
  });

  it("omits mappings for a different producer, unrecorded origin, or receiving review step", () => {
    for (const mismatch of ["producer", "origin", "step"] as const) {
      const recording = annotationRecording();
      const result = recording.checkpoints[0].result!;
      if (mismatch === "producer") result.reference.producer_id = "other";
      if (mismatch === "origin") result.reference.origin = null;
      if (mismatch === "step") recording.prepared.steps[0].kind = "review";
      expect(annotationClassLinks(recording, recording.checkpoints[0])).toBeUndefined();
    }
  });
});
