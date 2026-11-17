import { expect, it, vi } from "vitest";
import { ALLOWED, refused } from "../../../../api/access/decisionFixtures";
import type { Decision } from "../../../../api/access/decisions";
import type { UiError } from "../../../../errors/uiError";
import type { LoadState } from "../../../../shared/loading/useLoad";
import { startCheck } from "./startCheck";

const REFUSED = refused({ needs: "release", holders: [], deciders: [], canRequest: false }, "fictional-project");
const OUTAGE: UiError = { kind: "serverUnreachable" };
const retry = vi.fn();
const loaded = (value: Decision | null): LoadState<Decision | null> => ({ status: "loaded", value });

// Spec: Johannes, 12 Nov 10:38 and 17 Nov 09:07: only people who may release start a release Run;
// the start says so before it starts, with the server's decision, never a refusal after the work.
it("refuses the start with the server's decision and opens it where the server allows it", () => {
  expect(startCheck("release@1", loaded(REFUSED), retry)).toEqual({ status: "refused", decision: REFUSED });
  expect(startCheck("release@1", loaded(ALLOWED), retry).status).toBe("clear");
  expect(startCheck(null, loaded(REFUSED), retry).status).toBe("clear");
});

// Sol r1 R1 and r2 R1 of 12 Nov: Start must not open before the answer is known, nor after it failed.
it("holds the start while the decision is unknown, and offers a retry when it couldn't be read", () => {
  expect(startCheck("release@1", { status: "loading" }, retry).status).toBe("checking");
  expect(startCheck("release@1", loaded(null), retry).status).toBe("checking");
  expect(startCheck("release@1", { status: "failed", error: OUTAGE }, retry)).toEqual({ status: "failed", error: OUTAGE, retry });
});
