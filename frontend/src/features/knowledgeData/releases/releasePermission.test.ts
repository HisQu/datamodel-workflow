import { expect, it, vi } from "vitest";
import { ALLOWED, refused } from "../../../api/access/decisionFixtures";
import type { Decision } from "../../../api/access/decisions";
import type { UiError } from "../../../errors/uiError";
import type { LoadState } from "../../../shared/loading/useLoad";
import { releaseStartCheck } from "./releasePermission";

const REFUSED = refused({ needs: "release", holders: [], deciders: [], canRequest: false }, "fictional-project");
const MAY_NOT: LoadState<Decision> = { status: "loaded", value: REFUSED };
const MAY: LoadState<Decision> = { status: "loaded", value: ALLOWED };
const GIVING = { status: "loaded", value: new Set(["release@1"]) } as const;
const OUTAGE: UiError = { kind: "serverUnreachable" };
const retry = vi.fn();

// Spec: Johannes, 12 Nov 10:38 (todo 3.1.2): a Run whose first step its starter cannot answer
// says so before it starts. A Workflow that gives a release asks releasing of its person steps.
it("refuses the start of a releasing Workflow to whoever may not release, and nothing else", () => {
  expect(releaseStartCheck("release@1", MAY_NOT, GIVING, retry)).toEqual({ status: "refused", decision: REFUSED });
  expect(releaseStartCheck("annotate@1", MAY_NOT, GIVING, retry).status).toBe("clear");
  expect(releaseStartCheck("release@1", MAY, GIVING, retry).status).toBe("clear");
  expect(releaseStartCheck(null, MAY_NOT, GIVING, retry).status).toBe("clear");
});

// Sol r1 R1: Start must not open for a refused starter before the answer is known, nor after it failed.
it("holds the start while the releasing Workflows are unknown, and offers a retry when they couldn't be read", () => {
  expect(releaseStartCheck("release@1", MAY_NOT, { status: "loading" }, retry).status).toBe("checking");
  expect(releaseStartCheck("release@1", MAY_NOT, { status: "loaded", value: null }, retry).status).toBe("checking");
  expect(releaseStartCheck("release@1", MAY_NOT, { status: "failed", error: OUTAGE }, retry)).toEqual({ status: "failed", error: OUTAGE, retry });
});

// Sol r2 R1: nor while the starter's own decision in the start's project is unknown or couldn't be read.
it("holds the start while the starter's releasing is unknown, and offers a retry when it couldn't be read", () => {
  expect(releaseStartCheck("release@1", { status: "loading" }, GIVING, retry).status).toBe("checking");
  expect(releaseStartCheck("release@1", { status: "failed", error: OUTAGE }, GIVING, retry)).toEqual({ status: "failed", error: OUTAGE, retry });
});
