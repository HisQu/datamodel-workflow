import type { ConflictFinding, Review } from "../../../api/content/reviewDecoders";

/** Fictional review data for tests of the review page. */
export const EX = "http://example.invalid/fictional#";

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
      state: "open",
      openedBy: "u",
      openedAt: "2026-10-19T10:00:00Z",
      history: [],
      originThreadEntries: [],
    },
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
      },
    ],
    checks: { checkRunId: "run", status: "pass", results: [], processResults: null },
    conflictCheck: {
      conflictCheckId: "conflicts",
      rulesVersion: "default@1",
      baseChecked: true,
      counts: { conflict: 1, check: 1, info: 0 },
      findings: [termUsedFinding("example", "conflict"), termUsedFinding("question", "check")],
      termLabels: {},
    },
    decisions: [],
    summary: { coverage: [], uncovered: [], callerCovered: [{ kind: "ontology_module", itemId: "core" }], callerCanMerge: true },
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
    mergeBlocks: { blocked: false, inconsistencyCheckIds: [], shapeViolations: { introduced: [], preExisting: [], unlistedIntroduced: 0, uncomparedCheckIds: [] } },
    ...overrides,
  };
}

/** R-3: a new violation blocks; the base's violation is retained separately. */
export function fictionalBlockedReview(): Review {
  const violation = {
    checkId: "shapes@b", checkTitle: "Fictional shapes",
    finding: { message: "Name a diocese.", focus: `<${EX}Benefice>`, rule: null, severity: "violation" as const },
  };
  return fictionalReview({ mergeBlocks: {
    blocked: true, inconsistencyCheckIds: ["consistency"],
    shapeViolations: {
      introduced: [violation],
      preExisting: [{ ...violation, finding: { ...violation.finding, focus: `<${EX}Abbey>`, message: "Name a founder." } }],
      unlistedIntroduced: 2,
      uncomparedCheckIds: [],
    },
  } });
}
