import { expect, it } from "vitest";
import type { WorkflowSummary } from "../../api/content/workflowsApi";
import { nameOutcome, savesKnown } from "./nameOutcome";

// Spec: review of E3 round 3 (4), WN-3a and WN-4: Save as Workflow says what Save does before it proposes. Save waits until
// Content answered for the very name typed; a failed answer is said, and never lets Save continue a Workflow unseen.
const held = { reference: "own@1", name: "Straße lesen", library: null } as unknown as WorkflowSummary;
const UI_ERROR = { kind: "serverUnreachable" } as const;

it("lets Save propose only once Content answered for the name typed, and says new or next version", () => {
  expect(nameOutcome("  ", { status: "loaded", value: { name: "", held: null } })).toEqual({ kind: "unnamed" });
  expect(savesKnown(nameOutcome("STRASSE lesen", { status: "loading" }))).toBe(false);
  // Content's answer for an earlier name while the new one is asked: still asking.
  expect(savesKnown(nameOutcome("STRASSE lesen", { status: "loaded", value: { name: "STRASSE", held: null } }))).toBe(
    false,
  );
  expect(nameOutcome("STRASSE lesen ", { status: "loaded", value: { name: "STRASSE lesen", held } })).toEqual({
    kind: "continues",
    held,
  });
  expect(nameOutcome("Read the street", { status: "loaded", value: { name: "Read the street", held: null } })).toEqual({
    kind: "new",
  });
  const failed = nameOutcome("STRASSE lesen", { status: "failed", error: UI_ERROR });
  expect(failed).toEqual({ kind: "failed" });
  expect(savesKnown(failed)).toBe(false);
});
