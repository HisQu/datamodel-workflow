import { describe, expect, it } from "vitest";
import { exactCheckpoint, sameResultReference } from "./exactResult";
import { recording, target } from "./threadFixtures.testSupport";

describe("exact saved result selection", () => {
  it("matches the whole result authority and recorded checkpoint", () => {
    expect(exactCheckpoint(recording, target.reference)).toBe(recording.checkpoints[0]);
    expect(sameResultReference(target.reference, { ...target.reference, producer_id: "another-producer" })).toBe(false);
    expect(sameResultReference(target.reference, { ...target.reference, origin: { ...target.reference.origin!, stage_id: "another-stage" } })).toBe(false);
    expect(() => exactCheckpoint({ ...recording, prepared: { ...recording.prepared, run_id: "latest-run" } }, target.reference)).toThrow("attempt");
    expect(() => exactCheckpoint(recording, { ...target.reference, origin: { ...target.reference.origin!, item_id: "another-item" } })).toThrow("checkpoint and hash");
    expect(() => exactCheckpoint(recording, { ...target.reference, sha256: "another-hash" })).toThrow("checkpoint and hash");
  });
});
