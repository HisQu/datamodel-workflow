import type { ReviewAction, ReviewActionName, ReviewRefusal } from "../../../api/content/reviewActions";
import type { ConflictFinding, Review } from "../../../api/content/reviewDecoders";
import { NO_FINDINGS } from "../../../api/content/mergeBlockDecoders";
import type { RefusalConcern } from "../../../api/threads/liveMessages";

/** Fictional review data for tests of the review page. */
export const EX = "http://example.invalid/fictional#";

const CONCERNS: Readonly<Record<ReviewRefusal, RefusalConcern>> = {
  nothing_to_review: "state",
  change_set_state: "state",
  curates_none: "viewer",
  missing_permission: "viewer",
  step_not_answerable: "state",
  approvals_missing: "prerequisite",
  merge_blocked: "prerequisite",
};

/** Module B's decisions as the server serves them: open, but for the refusals named; resubmit waits for a send-back. */
export function servedActions(
  refusals: Partial<Record<ReviewActionName, ReviewRefusal | null>> = {},
): readonly ReviewAction[] {
  const refused: Partial<Record<ReviewActionName, ReviewRefusal | null>> = {
    resubmit: "change_set_state",
    ...refusals,
  };
  return (
    [
      "approve",
      "request_changes",
      "scrap",
      "merge",
      "resubmit",
      "edit",
      "request_review",
      "propose_candidate",
      "rerun_conflict_check",
    ] as const
  ).map((action) => {
    const refusal = refused[action] ?? null;
    return { action, refusal, concern: refusal === null ? null : CONCERNS[refusal], remedy: null };
  });
}

export function termUsedFinding(itemId: string, level: ConflictFinding["level"]): ConflictFinding {
  return {
    level,
    kind: "term_used",
    item: { kind: "few_shot_example", itemId, name: `Example ${itemId}`, reference: `${itemId}@b` },
    term: `${EX}Monk`,
    termChangeKinds: ["removed"],
    renamedTo: null,
    via: null,
    checkId: null,
  };
}

export function fictionalReview(overrides: Partial<Review> = {}): Review {
  return {
    reviewSubject: null,
    changeSet: {
      changeSetId: "cs",
      projectId: "p",
      title: "Rename monks",
      description: "",
      state: "open",
      openedBy: "u",
      openedAt: "2026-10-19T10:00:00Z",
      history: [],
      originThreadEntries: [],
      merge: null,
    },
    baseCommit: "base",
    head: "h1",
    items: [
      {
        kind: "ontology_module",
        itemId: "core",
        change: "modified",
        name: "Fictional core",
        oldReference: "core@a",
        newReference: "core@b",
        triples: null,
        changedFields: null,
        librarySource: null,
      },
    ],
    checks: { checkRunId: "run", status: "pass", results: [], processResults: null },
    conflictCheck: {
      conflictCheckId: "conflicts",
      rulesVersion: "default@1",
      baseChecked: true,
      counts: { conflict: 1, check: 1, info: 0 },
      findings: [termUsedFinding("example", "conflict"), termUsedFinding("question", "check")],
      dependents: [],
      maintainOffers: [],
      termLabels: {},
    },
    decisions: [],
    summary: {
      coverage: [],
      uncovered: [],
      callerCurates: [{ kind: "ontology_module", itemId: "core" }],
      callerCovered: [{ kind: "ontology_module", itemId: "core" }],
      callerOwnWork: [],
    },
    openFindings: {
      checkRunMissing: false,
      failingCheckIds: [],
      notRunnableCheckIds: [],
      conflictCheckMissing: false,
      conflictFindingCount: 1,
      openCandidateCount: 0,
      uncheckedQuestionIds: [],
      needsAcknowledgement: true,
    },
    maximumCommentCharacters: 10000,
    mergeBlocks: {
      blocked: false,
      unchecked: false,
      inconsistencyCheckIds: [],
      contradictingItems: [],
      shapeViolations: { ...NO_FINDINGS, nonBlocking: NO_FINDINGS },
      maintainedItems: [],
      maintainedCycle: [],
      maintainedRebuild: null,
      documentView: [],
      documentViewUpdate: null,
      remedies: {},
    },
    actions: servedActions(),
    moduleUpdates: [],
    upstreamChanges: [],
    // As module B counts the fixture: its one open conflict asks the one confirmation.
    openDecisions: { nextStep: "confirm", approvalItems: [] },
    ...overrides,
  };
}

/** R-3: a new violation blocks; the base's violation is retained separately. */
export function fictionalBlockedReview(): Review {
  const violation = {
    checkId: "shapes@b",
    checkTitle: "Fictional shapes",
    finding: { message: "Name a diocese.", focus: `<${EX}Benefice>`, rule: null, severity: "violation" as const },
  };
  return fictionalReview({
    actions: servedActions({ merge: "merge_blocked" }),
    openDecisions: { nextStep: "blocked", approvalItems: [] },
    mergeBlocks: {
      blocked: true,
      unchecked: false,
      inconsistencyCheckIds: ["consistency"],
      contradictingItems: [],
      shapeViolations: {
        introduced: [violation],
        preExisting: [
          { ...violation, finding: { ...violation.finding, focus: `<${EX}Abbey>`, message: "Name a founder." } },
        ],
        upstream: [],
        unlistedIntroduced: 2,
        uncomparedCheckIds: [],
        nonBlocking: NO_FINDINGS,
      },
      maintainedItems: [],
      maintainedCycle: [],
      maintainedRebuild: null,
      documentView: [],
      documentViewUpdate: null,
      remedies: {
        inconsistency: ["request_changes", "rerun_conflict_check"],
        shape_violations: ["request_changes", "rerun_conflict_check"],
      },
    },
  });
}
