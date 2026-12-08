import { enumMembers, type ApiSchema } from "../apiSchema";
import {
  readArray,
  readBoolean,
  readInteger,
  readNullableString,
  readObject,
  readOneOf,
  readString,
  type JsonObject,
} from "../http/jsonDecoding";
import { readStringList } from "./contentDecoders";
import { readReviewAction, type ReviewAction } from "./reviewActions";
import { readListedFinding, readMergeBlocks, type MergeBlocks, type ResultFinding } from "./mergeBlockDecoders";
import {
  ITEM_KINDS,
  readConflictCheck,
  readCounts,
  readTermChange,
  type ConflictCheck,
  type ConflictLevel,
  type ItemKind,
  type TermChange,
} from "./conflictCheckDecoders";
import { readHistoricalReview, type HistoricalReview } from "./historicalReview";
import { readItemBumps, readNullableVersionBump, type VersionBump } from "./versionDecoders";

export { CONFLICT_LEVELS, ITEM_KINDS } from "./conflictCheckDecoders";
export type {
  ConflictCheck,
  ConflictFinding,
  ConflictLevel,
  DependentFinding,
  FindingItem,
  FindingKind,
  ItemKind,
  TermChangeKind,
} from "./conflictCheckDecoders";
export type { CheckFinding, FindingSeverity, MergeBlocks, ResultFinding, ShapeViolation, ShapeViolations } from "./mergeBlockDecoders";

/**
 * The review of a change set as the server sends it (`server/src/dmw/api/routes/content/
 * review_bodies.py`, `docs/components/reviews.md`), decoded into the web app's types.
 */

export type ChangeSetState = ApiSchema<"ChangeSetState">;
export type CheckStatus = ApiSchema<"CheckStatus">;
export type DecisionKind = ApiSchema<"ReviewDecisionKind">;
export type FileChangeKind = ApiSchema<"FileChangeKind">;

const CHANGE_SET_STATES = enumMembers<ChangeSetState>({ open: true, sent_back: true, merged: true, scrapped: true });
export const CHECK_STATUSES = enumMembers<CheckStatus>({ pass: true, fail: true, cannot_run: true, not_checked: true });
export type CannotRunReason = ApiSchema<"CannotRunReason">;
export const CANNOT_RUN_REASONS = enumMembers<CannotRunReason>({
  input_too_large: true, inference_too_large: true, time_limit_exceeded: true, result_too_large: true, invalid_input: true,
  invalid_shapes: true, invalid_query: true, invalid_expected_result: true, engine_failed: true, too_many_checks: true,
  report_too_large: true, profile_unavailable: true,
});
/** How far the data a question was asked over answers it, asked without its expected answer: the version's questions over a Run's extraction (K-9). */
export type QuestionAnswer = "answered" | "unanswered" | "not_runnable";
const QUESTION_ANSWERS = enumMembers<QuestionAnswer>({ answered: true, unanswered: true, not_runnable: true });
const DECISION_KINDS = enumMembers<DecisionKind>({ approve: true, request_changes: true, scrap: true, merge: true });
const FILE_CHANGE_KINDS = enumMembers<FileChangeKind>({ added: true, modified: true, removed: true });

export interface ItemLocation {
  readonly kind: ItemKind;
  readonly itemId: string;
}

export interface HistoryEntry {
  readonly event: string;
  readonly actor: string;
  readonly at: string;
  readonly reason: string;
}

export interface ChangeSetSummary {
  readonly changeSetId: string;
  readonly projectId: string;
  readonly title: string;
  /** What it is for, in Markdown, as its author wrote it: a drafted question's evidence, for one. */
  readonly description: string;
  readonly state: ChangeSetState;
  readonly openedBy: string;
  readonly openedAt: string;
  readonly history: readonly HistoryEntry[];
  /** `<thread>#<number>` of the entries it was saved from, if any. */
  readonly originThreadEntries: readonly string[];
  /** Once merged: the head that was merged and the merge commit, the content version it made. */
  readonly merge: { readonly changeSetHead: string; readonly mergeCommit: string } | null;
}

/** An upstream module the change moves to another file (an import), with the release each file names for itself. */
export type ModuleUpdate = Readonly<{
  module: string;
  name: string;
  /** The module item's version at the head (`<item id>@<blob>`); `null` if it holds none. */
  itemVersion: string | null;
  repository: string;
  oldRef: string | null;
  ref: string | null;
  oldCommit: string | null;
  newCommit: string;
  oldRelease: string | null;
  newRelease: string | null;
}>;

export interface TripleChanges {
  readonly added: readonly string[];
  readonly removed: readonly string[];
  readonly addedCount: number;
  readonly removedCount: number;
  readonly touchedTerms: readonly string[];
  /** For an ontology module, the terms its own change adds, changes or removes; else empty. */
  readonly termChanges: readonly TermChange[];
}

export interface ItemChange {
  readonly kind: ItemKind;
  readonly itemId: string;
  readonly change: FileChangeKind;
  readonly name: string;
  readonly oldReference: string | null;
  readonly newReference: string | null;
  readonly triples: TripleChanges | null;
  readonly changedFields: readonly string[] | null;
  /** For an added Workflow or step that is the project's own version of a library item (ADR-0037 D7): that library version, which `changedFields` compares with. */
  readonly librarySource: string | null;
}

/** What a reasoning check ran, as the engine names it (checks.md): a pass shows no more. */
export interface RuleSet {
  readonly name: string;
  readonly rules: readonly string[];
}

export interface CheckResult {
  readonly checkId: string;
  readonly kind: string;
  readonly status: CheckStatus;
  /** What the check is, in words: a competency question's text, a shapes item's or test data's name (H-01); `null` for the engine's own checks and in results stored before titles. */
  readonly title: string | null;
  /** The server's English sentence, for agents; the screen words the engine's own checks from the typed fields (checkSummary.ts). */
  readonly summary: string;
  /** Why a `cannot_run` check stopped; `null` otherwise and where a body does not carry it. */
  readonly cannotRunReason: CannotRunReason | null;
  /** How many solutions a question's query gave; `null` for other checks and where a body does not carry it. */
  readonly solutionCount: number | null;
  readonly findings: readonly ResultFinding[];
  /** Every finding the check found; `findings` lists at most the engine's limit, a stored report fewer. */
  readonly findingCount: number;
  /** `null` for shapes and questions, and in runs stored before the engine named its rules. */
  readonly ruleSet: RuleSet | null;
  /** A consolidation's relation of a question to the data model's (such as `possible_duplicate`): no query check; `null` for a check that ran. */
  readonly consolidation: string | null;
  /** A question asked over a Run's extraction: whether that data answers it; `null` for any other result, and in reports stored before. */
  readonly answer: QuestionAnswer | null;
}

export interface CheckRun {
  readonly checkRunId: string;
  /** Of the model's and the process graph's checks together. */
  readonly status: CheckStatus;
  readonly results: readonly CheckResult[];
  /** The process graph's checks (process-governance.md PG-3); `null` if none ran. */
  readonly processResults: readonly CheckResult[] | null;
}

export interface OpenFindings {
  readonly checkRunMissing: boolean;
  readonly failingCheckIds: readonly string[];
  readonly notRunnableCheckIds: readonly string[];
  readonly conflictCheckMissing: boolean;
  readonly conflictFindingCount: number;
  /** Open possible duplicates at or above the review threshold (curation-ui.md CU-6). */
  readonly openCandidateCount: number;
  /** Competency questions the change set adds or changes that check nothing (reviews.md R-3). */
  readonly uncheckedQuestionIds: readonly string[];
  readonly needsAcknowledgement: boolean;
}


export interface Decision {
  readonly decisionId: string;
  readonly kind: DecisionKind;
  readonly reviewer: string;
  readonly outdated: boolean;
  readonly coveredItems: readonly ItemLocation[];
  readonly comment: string;
  readonly acknowledgementNote: string | null;
  /** For a merge: the change line and the bumps the person merging confirmed (ADR-0033 D3). */
  readonly changeLine: string;
  /** For the project content as a whole. */
  readonly versionBump: VersionBump | null;
  readonly itemBumps: Readonly<Record<string, VersionBump>>;
  /** For a merge: who approved the merged head before it; empty when the merge was the only approval. */
  readonly mergeApprovers: readonly string[] | null;
  readonly at: string;
}

export interface ReviewSummary {
  readonly coverage: readonly { readonly item: ItemLocation; readonly approvedBy: readonly string[] }[];
  readonly uncovered: readonly ItemLocation[];
  /** The changed items the caller curates: what they may decide on and mark. */
  readonly callerCurates: readonly ItemLocation[];
  /** What the caller's approval counts for: four eyes takes out their own executable items (R-2). */
  readonly callerCovered: readonly ItemLocation[];
}

/** The Thread step that decides a change set (ADR-0031 D4); `null` for one made outside any Workflow. */
export interface ReviewSubject {
  readonly threadId: string;
  readonly stepKey: string;
}

function readReviewSubject(value: unknown): ReviewSubject | null {
  if (value === null || value === undefined) {
    return null;
  }
  const subject = readObject(value, "review subject");
  return { threadId: readString(subject, "thread_id"), stepKey: readString(subject, "step_key") };
}

export interface Review {
  /** The account owner's display name, including installation accounts outside the member list. */
  readonly proposerName?: string | null;
  readonly historicalReview?: HistoricalReview | null;
  readonly reviewSubject: ReviewSubject | null;
  readonly changeSet: ChangeSetSummary;
  readonly head: string;
  readonly items: readonly ItemChange[];
  readonly checks: CheckRun | null;
  readonly conflictCheck: ConflictCheck | null;
  /** Newest first. */
  readonly decisions: readonly Decision[];
  readonly summary: ReviewSummary;
  readonly openFindings: OpenFindings;
  /** The longest comment or reason a decision takes: the server's `content.maximum_comment_characters`. */
  readonly maximumCommentCharacters: number;
  readonly mergeBlocks: MergeBlocks;
  /** What the caller may do now, and why not, as module B decides it. */
  readonly actions: readonly ReviewAction[];
  /** The upstream modules this change moves to another file; empty for any other change. */
  readonly moduleUpdates: readonly ModuleUpdate[];
  readonly openDecisions: OpenDecisions;
}

/** The decisions merge admission leaves the viewer at this head, as module B counts them (`rules.open_decisions`): the
 * web renders them and never recounts them. */
export interface OpenDecisions {
  readonly blocked: boolean;
  readonly confirmation: boolean;
  /** The open findings the one confirmation covers, without its questions. */
  readonly coveredFindings: number;
  /** The questions without an expected answer the same confirmation covers: no finding (#241). */
  readonly coveredQuestions: number;
  /** Items still waiting for another curator's approval once the viewer merges. */
  readonly approvalItems: readonly ItemLocation[];
  readonly count: number;
  readonly nextStep: ApiSchema<"NextStep">;
}

const NEXT_STEPS = enumMembers<ApiSchema<"NextStep">>({ blocked: true, approvals: true, confirm: true, merge: true });

function readOpenDecisions(value: unknown): OpenDecisions {
  const decisions = readObject(value, "open decisions");
  return {
    blocked: readBoolean(decisions, "blocked"),
    confirmation: readBoolean(decisions, "confirmation"),
    coveredFindings: readInteger(decisions, "covered_findings"),
    coveredQuestions: readInteger(decisions, "covered_questions"),
    approvalItems: readArray(decisions["approval_items"], "approval items", readItemLocation),
    count: readInteger(decisions, "count"),
    nextStep: readOneOf(decisions, "next_step", NEXT_STEPS),
  };
}

export function readItemLocation(value: unknown): ItemLocation {
  const item = readObject(value, "item");
  return { kind: readOneOf(item, "kind", ITEM_KINDS), itemId: readString(item, "item_id") };
}

export function readChangeSetSummary(value: unknown): ChangeSetSummary {
  const body = readObject(value, "change set");
  return {
    changeSetId: readString(body, "change_set_id"),
    projectId: readString(body, "project_id"),
    title: readString(body, "title"),
    description: readString(body, "description"),
    state: readOneOf(body, "state", CHANGE_SET_STATES),
    openedBy: readString(body, "opened_by"),
    openedAt: readString(body, "opened_at"),
    history: readArray(body["history"], "history", (item) => {
      const entry = readObject(item, "history entry");
      return {
        event: readString(entry, "event"),
        actor: readString(entry, "actor"),
        at: readString(entry, "at"),
        reason: readString(entry, "reason"),
      };
    }),
    originThreadEntries: readStringList(body, "origin_thread_entries"),
    merge: readMergeFacts(body["merge"]),
  };
}

function readMergeFacts(value: unknown): ChangeSetSummary["merge"] {
  if (value === null || value === undefined) return null;
  const merge = readObject(value, "merge");
  return { changeSetHead: readString(merge, "change_set_head"), mergeCommit: readString(merge, "merge_commit") };
}

function readModuleUpdate(value: unknown): ModuleUpdate {
  const update = readObject(value, "module update");
  return {
    module: readString(update, "module"),
    name: readString(update, "name"),
    itemVersion: readNullableString(update, "item_version"),
    repository: readString(update, "repository"),
    oldRef: readNullableString(update, "old_ref"),
    ref: readNullableString(update, "ref"),
    oldCommit: readNullableString(update, "old_commit"),
    newCommit: readString(update, "new_commit"),
    oldRelease: readNullableString(update, "old_release"),
    newRelease: readNullableString(update, "new_release"),
  };
}

function readItemChange(value: unknown): ItemChange {
  const item = readObject(value, "item change");
  const triples = item["triples"] === null ? null : readObject(item["triples"], "triples");
  return {
    kind: readOneOf(item, "kind", ITEM_KINDS),
    itemId: readString(item, "item_id"),
    change: readOneOf(item, "change", FILE_CHANGE_KINDS),
    name: readString(item, "name"),
    oldReference: readNullableString(item, "old"),
    newReference: readNullableString(item, "new"),
    triples:
      triples === null
        ? null
        : {
            added: readStringList(triples, "added_triples"),
            removed: readStringList(triples, "removed_triples"),
            addedCount: readInteger(triples, "added_count"),
            removedCount: readInteger(triples, "removed_count"),
            touchedTerms: readStringList(triples, "touched_terms"),
            termChanges: readArray(triples["term_changes"], "term changes", readTermChange),
          },
    changedFields: item["changed_fields"] === null ? null : readStringList(item, "changed_fields"),
    librarySource: readNullableString(item, "library_source"),
  };
}

/** A check run, as the review serves it and as a check step's `check_report` value holds it. */
export function readCheckRun(value: unknown): CheckRun {
  const run = readObject(value, "check run");
  const { status, results, processResults } = readCheckReport(run);
  return { checkRunId: readString(run, "check_run_id"), status, results, processResults };
}

/** A `check_report` value as a step reads it: a check run's, or a tool's that names no run, such as a consolidation's. */
export interface CheckReport {
  readonly status: CheckStatus;
  /** The report's own summary, where it gives one. */
  readonly summary: string | null;
  readonly results: readonly CheckResult[];
  readonly processResults: readonly CheckResult[] | null;
}

export function readCheckReport(value: unknown): CheckReport {
  const report = readObject(value, "check report");
  return {
    status: readOneOf(report, "status", CHECK_STATUSES),
    summary: report["summary"] === undefined ? null : readNullableString(report, "summary"),
    results: readCheckResults(report["results"]),
    processResults: readProcessResults(report),
  };
}

/** The review serves `process: {results}` (or null); a `check_report` value holds
 * `process_results` only when the process graph was checked. */
function readProcessResults(run: JsonObject): readonly CheckResult[] | null {
  const section = run["process"];
  if (section !== undefined && section !== null) {
    return readCheckResults(readObject(section, "process checks")["results"]);
  }
  return run["process_results"] === undefined ? null : readCheckResults(run["process_results"]);
}

export function readCheckResults(value: unknown): readonly CheckResult[] {
  return readArray(value, "check results", (item) => {
    const result = readObject(item, "check result");
    return {
      checkId: readString(result, "check_id"),
      kind: readString(result, "kind"),
      status: readOneOf(result, "status", CHECK_STATUSES),
      title: result["title"] === undefined ? null : readNullableString(result, "title"),
      summary: readString(result, "summary"),
      // Hints for wording, not part of every report: a tool's own check report may name its own reasons, and then the
      // row shows the report's sentence as written instead of failing to read (Sol r1).
      cannotRunReason: CANNOT_RUN_REASONS.find((reason) => reason === result["cannot_run_reason"]) ?? null,
      solutionCount: Number.isInteger(result["solution_count"]) ? result["solution_count"] as number : null,
      findings: readArray(result["findings"], "findings", readListedFinding),
      findingCount: readInteger(result, "finding_count"),
      ruleSet: readRuleSet(result["rule_set"]),
      consolidation: result["consolidation"] === undefined ? null : readNullableString(result, "consolidation"),
      answer: result["answer"] === undefined ? null : readOneOf(result, "answer", QUESTION_ANSWERS),
    };
  });
}

function readRuleSet(value: unknown): RuleSet | null {
  if (value === undefined || value === null) return null;
  const ruleSet = readObject(value, "rule set");
  return { name: readString(ruleSet, "name"), rules: readStringList(ruleSet, "rules") };
}

function readOpenFindings(value: unknown): OpenFindings {
  const findings = readObject(value, "open findings");
  return {
    checkRunMissing: readBoolean(findings, "check_run_missing"),
    failingCheckIds: readStringList(findings, "failing_check_ids"),
    notRunnableCheckIds: readStringList(findings, "not_runnable_check_ids"),
    conflictCheckMissing: readBoolean(findings, "conflict_check_missing"),
    conflictFindingCount: readInteger(findings, "conflict_finding_count"),
    openCandidateCount: findings["open_candidate_count"] === undefined ? 0 : readInteger(findings, "open_candidate_count"),
    uncheckedQuestionIds: findings["unchecked_question_ids"] === undefined ? [] : readStringList(findings, "unchecked_question_ids"),
    needsAcknowledgement: readBoolean(findings, "needs_acknowledgement"),
  };
}

function readDecision(value: unknown): Decision {
  const decision = readObject(value, "decision");
  const acknowledgement =
    decision["acknowledgement"] === null ? null : readObject(decision["acknowledgement"], "acknowledgement");
  return {
    decisionId: readString(decision, "decision_id"),
    kind: readOneOf(decision, "kind", DECISION_KINDS),
    reviewer: readString(decision, "reviewer"),
    outdated: readBoolean(decision, "outdated"),
    coveredItems: readArray(decision["covered_items"], "covered items", readItemLocation),
    comment: readString(decision, "comment"),
    acknowledgementNote: acknowledgement === null ? null : readString(acknowledgement, "note"),
    changeLine: typeof decision["release_note"] === "string" ? decision["release_note"] : "",
    versionBump: readNullableVersionBump(decision, "version_bump"),
    itemBumps: readItemBumps(decision, "item_bumps"),
    mergeApprovers: decision["merge_approvers"] == null ? null : readStringList(decision, "merge_approvers"),
    at: readString(decision, "at"),
  };
}

export function readReview(value: unknown): Review {
  const body = readObject(value, "review");
  const view = readObject(body["review"], "change set view");
  const summary = readObject(body["summary"], "review summary");
  return {
    historicalReview: readHistoricalReview(body["historical_review"]),
    reviewSubject: readReviewSubject(body["review_subject"]),
    changeSet: readChangeSetSummary(view["change_set"]),
    head: readString(view, "head"),
    items: readArray(view["items"], "item changes", readItemChange),
    checks: view["checks"] === null ? null : readCheckRun(view["checks"]),
    conflictCheck: body["conflict_check"] === null ? null : readConflictCheck(body["conflict_check"]),
    decisions: readArray(body["decisions"], "decisions", readDecision),
    summary: {
      coverage: readArray(summary["coverage"], "coverage", (item) => {
        const coverage = readObject(item, "item coverage");
        return { item: readItemLocation(coverage["item"]), approvedBy: readStringList(coverage, "approved_by") };
      }),
      uncovered: readArray(summary["uncovered"], "uncovered items", readItemLocation),
      callerCurates: readArray(summary["caller_curates"], "caller's items", readItemLocation),
      callerCovered: readArray(summary["caller_covered"], "caller's counted items", readItemLocation),
    },
    openFindings: readOpenFindings(body["open_findings"]),
    maximumCommentCharacters: readInteger(body, "maximum_comment_characters"),
    proposerName: body["proposer_name"] === undefined ? null : readNullableString(body, "proposer_name"),
    mergeBlocks: readMergeBlocks(body["merge_blocks"]),
    actions: readArray(body["actions"], "review actions", readReviewAction),
    moduleUpdates: body["module_updates"] === undefined ? [] : readArray(body["module_updates"], "module updates", readModuleUpdate),
    openDecisions: readOpenDecisions(body["open_decisions"]),
  };
}

export interface ReviewListEntry {
  readonly changeSet: ChangeSetSummary;
  readonly head: string;
  readonly touchedCount: number;
  readonly uncoveredCount: number;
  readonly checkStatus: CheckStatus | null;
  readonly conflictCounts: Readonly<Record<ConflictLevel, number>> | null;
  readonly callerApprovedHead: boolean;
  readonly lastDecisionAt: string | null;
  readonly reviewSubject: ReviewSubject | null;
}

export function readReviewListEntry(value: unknown): ReviewListEntry {
  const entry = readObject(value, "review list entry");
  return {
    changeSet: readChangeSetSummary(entry["change_set"]),
    head: readString(entry, "head"),
    touchedCount: readInteger(entry, "touched_count"),
    uncoveredCount: readInteger(entry, "uncovered_count"),
    checkStatus: entry["check_status"] === null ? null : readOneOf(entry, "check_status", CHECK_STATUSES),
    conflictCounts: entry["conflict_counts"] === null ? null : readCounts(entry, "conflict_counts"),
    callerApprovedHead: readBoolean(entry, "caller_approved_head"),
    lastDecisionAt: readNullableString(entry, "last_decision_at"),
    reviewSubject: readReviewSubject(entry["review_subject"]),
  };
}
