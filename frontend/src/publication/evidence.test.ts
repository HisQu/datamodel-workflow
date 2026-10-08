import { acceptedModels, reviewedPilotResults, shapeReviewText } from "./evidence";
import { model, ownerId, pilotRecording, pilotRef, recording } from "./fixtures.testSupport";

test("publication requires the exact checked owning person's acceptance, not a review decision", () => {
  expect(acceptedModels(recording, ownerId)).toEqual([model]);
  expect(acceptedModels(recording, "another-fictional-owner")).toEqual([]);
  const changed = JSON.parse(JSON.stringify(recording)) as typeof recording;
  changed.checkpoints[1].result!.payload.target = { ...model.reference, origin: { ...model.reference.origin!, item_id: "different-fictional-item" } };
  expect(acceptedModels(changed, ownerId)).toEqual([]);
  changed.checkpoints[1].result!.payload.target = model.reference;
  changed.checkpoints[1].result!.reference.kind = "decision";
  expect(acceptedModels(changed, ownerId)).toEqual([]);
});

test.each(["actor", "mode", "target", "validity", "sources"])("pilot evidence rejects changed %s", field => {
  expect(reviewedPilotResults(pilotRecording, ownerId).map(value => value.reference)).toEqual([pilotRef]);
  const changed = JSON.parse(JSON.stringify(pilotRecording)) as typeof pilotRecording;
  if (field === "actor") changed.checkpoints[1].actor_id = "another-fictional-owner";
  if (field === "mode") changed.checkpoints[1].actor_mode = "software";
  if (field === "target") changed.checkpoints[1].result!.payload.target = model.reference;
  if (field === "validity") changed.checkpoints[0].result!.report.valid = false;
  if (field === "sources") changed.prepared.documents = [];
  expect(reviewedPilotResults(changed, ownerId)).toEqual([]);
});

test("shape review preserves authored shapes and explicit removals", () => {
  expect(shapeReviewText(model)).toContain("# Fictional SHACL");
  expect(shapeReviewText(model)).toContain(model.payload.shape_removals_nt);
});
