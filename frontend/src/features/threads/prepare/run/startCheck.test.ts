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
  expect(startCheck("release@1", loaded(REFUSED), retry, ALLOWED)).toEqual({ status: "refused", decision: REFUSED });
  expect(startCheck("release@1", loaded(ALLOWED), retry, REFUSED).status).toBe("clear");
});

// Spec: audit C4 and IM-PROJECTS 24 Nov: a free Run needs `propose_change` (`_start_action`), so its Start follows the
// project's served decision on it, before anything is typed, rather than failing late.
it("checks a free Run's start against the project's decision on proposing a change", () => {
  const MAY_NOT_PROPOSE = refused({ needs: "propose", holders: [], deciders: [], canRequest: true }, "fictional-project");
  expect(startCheck(null, loaded(null), retry, MAY_NOT_PROPOSE)).toEqual({ status: "refused", decision: MAY_NOT_PROPOSE });
  expect(startCheck(null, loaded(null), retry, ALLOWED).status).toBe("clear");
  expect(startCheck(null, { status: "loading" }, retry, null).status).toBe("checking");
});

// Sol r1 R1 and r2 R1 of 12 Nov: Start must not open before the answer is known, nor after it failed.
it("holds the start while the decision is unknown, and offers a retry when it couldn't be read", () => {
  expect(startCheck("release@1", { status: "loading" }, retry, ALLOWED).status).toBe("checking");
  expect(startCheck("release@1", loaded(null), retry, ALLOWED).status).toBe("checking");
  expect(startCheck("release@1", { status: "failed", error: OUTAGE }, retry, ALLOWED)).toEqual({ status: "failed", error: OUTAGE, retry });
});
