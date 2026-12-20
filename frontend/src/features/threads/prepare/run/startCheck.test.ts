import { expect, it, vi } from "vitest";
import { ALLOWED, refused } from "../../../../api/access/decisionFixtures";
import type { Decision } from "../../../../api/access/decisions";
import type { UiError } from "../../../../errors/uiError";
import type { LoadState } from "../../../../shared/loading/useLoad";
import type { StartHold } from "../../../../api/threads/startHoldApi";
import { freeStartCheck, startCheck, withHold, type StartCheck } from "./startCheck";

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
  expect(startCheck("release@1", { status: "failed", error: OUTAGE }, retry)).toEqual({
    status: "failed",
    error: OUTAGE,
    retry,
  });
});

// Spec: audit C4 and IM-PROJECTS 24 Nov: a free Run needs `propose_change` (`_start_action`), so its Start follows the
// project's served decision on it, before anything is typed, rather than failing late; a project that couldn't be read
// says so with its retry (Sol r1 S3 of E2).
it("checks a free Run's start against the project's decision on proposing a change", () => {
  const MAY_NOT_PROPOSE = refused(
    { needs: "propose", holders: [], deciders: [], canRequest: true },
    "fictional-project",
  );
  const project = { status: "loaded", value: null } as const;
  expect(freeStartCheck(project, MAY_NOT_PROPOSE, retry)).toEqual({ status: "refused", decision: MAY_NOT_PROPOSE });
  expect(freeStartCheck(project, ALLOWED, retry).status).toBe("clear");
  expect(freeStartCheck({ status: "loading" }, null, retry).status).toBe("checking");
  expect(freeStartCheck({ status: "failed", error: OUTAGE }, null, retry)).toEqual({
    status: "failed",
    error: OUTAGE,
    retry,
  });
});

// Spec: V21 and the image review of 25 Nov (E2-V2): a project held for the process ontology update holds every Run,
// said before Start; a refusal of the person says first, as they couldn't start once it ends either; Start waits while
// the hold is unknown, and a hold that couldn't be read offers to read it again.
it("holds a start the person may make while the project's Runs are held, and waits while that is unknown", () => {
  const hold: StartHold = { waitsForCurators: true, items: "Fictional step", changeSetId: null };
  const clear: StartCheck = { status: "clear" };
  const refusal: StartCheck = { status: "refused", decision: REFUSED };
  expect(withHold(clear, { status: "loaded", value: hold }, retry)).toEqual({ status: "held", hold });
  expect(withHold(clear, { status: "loaded", value: null }, retry)).toEqual(clear);
  expect(withHold(refusal, { status: "loaded", value: hold }, retry)).toEqual(refusal);
  expect(withHold(clear, { status: "loading" }, retry).status).toBe("checking");
  expect(withHold(clear, { status: "failed", error: OUTAGE }, retry)).toEqual({
    status: "failed",
    error: OUTAGE,
    retry,
  });
});
