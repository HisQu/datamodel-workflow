import { expect, it, vi } from "vitest";
import { ALLOWED, refused } from "../../../api/access/decisionFixtures";
import type { UiError } from "../../../errors/uiError";
import { releaseStartCheck } from "./releasePermission";

const REFUSED = refused({ needs: "release", holders: [], deciders: [], canRequest: false }, "fictional-project");
const GIVING = { status: "loaded", value: new Set(["release@1"]) } as const;
const retry = vi.fn();

// Spec: Johannes, 12 Nov 10:38 (todo 3.1.2): a Run whose first step its starter cannot answer
// says so before it starts. A Workflow that gives a release asks releasing of its person steps.
it("refuses the start of a releasing Workflow to whoever may not release, and nothing else", () => {
  expect(releaseStartCheck("release@1", REFUSED, GIVING, retry)).toEqual({ status: "refused", decision: REFUSED });
  expect(releaseStartCheck("annotate@1", REFUSED, GIVING, retry).status).toBe("clear");
  expect(releaseStartCheck("release@1", ALLOWED, GIVING, retry).status).toBe("clear");
  expect(releaseStartCheck(null, REFUSED, GIVING, retry).status).toBe("clear");
});

// Sol r1 R1: Start must not open for a refused starter before the answer is known, nor after it failed.
it("holds the start while the starter's releasing or the releasing Workflows are unknown, and offers a retry when they couldn't be read", () => {
  expect(releaseStartCheck("release@1", "loading", GIVING, retry).status).toBe("checking");
  expect(releaseStartCheck("release@1", REFUSED, { status: "loading" }, retry).status).toBe("checking");
  expect(releaseStartCheck("release@1", REFUSED, { status: "loaded", value: null }, retry).status).toBe("checking");
  const error: UiError = { kind: "serverUnreachable" };
  expect(releaseStartCheck("release@1", REFUSED, { status: "failed", error }, retry)).toEqual({ status: "failed", error, retry });
});

it("doesn't guess a refusal beside the chosen project, whose decisions aren't known here", () => {
  expect(releaseStartCheck("release@1", "unknown", GIVING, retry).status).toBe("clear");
});
