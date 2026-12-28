import { enumMembers, type ApiSchema } from "../apiSchema";
import {
  readArray,
  readBoolean,
  readInteger,
  readNullableString,
  readObject,
  readOneOf,
  readString,
  readStringRecord,
} from "../http/jsonDecoding";
import { readStringList } from "./contentDecoders";
import { readReviewAction, type ReviewAction } from "./reviewActions";
import { readMergeBlocks, type MergeBlocks } from "./mergeBlockDecoders";
import { CHECK_STATUSES, readCheckRun, type CheckRun, type CheckStatus } from "./checkResultDecoders";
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
export type {
  CheckFinding,
  FindingSeverity,
  MergeBlocks,
  ResultFinding,
  ShapeViolation,
  ShapeViolations,
} from "./mergeBlockDecoders";
export {
  CANNOT_RUN_REASONS,
  CHECK_STATUSES,
  readCheckReport,
  readCheckResults,
  readCheckRun,
} from "./checkResultDecoders";
export type {
  CannotRunReason,
  CheckReport,
  CheckResult,
  CheckRun,
  CheckStatus,
  QuestionAnswer,
  RuleSet,
} from "./checkResultDecoders";

/**
 * The review of a change set as the server sends it (`server/src/dmw/api/routes/content/
 * review_bodies.py`, `docs/components/reviews.md`), decoded into the web app's types.
 */

export type ChangeSetState = ApiSchema<"ChangeSetState">;
export type DecisionKind = ApiSchema<"ReviewDecisionKind">;
export type FileChangeKind = ApiSchema<"FileChangeKind">;

const CHANGE_SET_STATES = enumMembers<ChangeSetState>({ open: true, sent_back: true, merged: true, scrapped: true });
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
  /** The pin's licence before and after: an import takes the one its files declare. */
  oldLicence: string | null;
  licence: string | null;
}>;

/** The licensor's permission for a use of a pinned file beyond its licence; only `allowsPublishingChanges` covers publishing a changed copy. */
export type LicencePermission = Readonly<{
  grantedBy: string;
  grantedOn: string;
  scope: string;
  allowsPublishingChanges: boolean;
}>;

/** A pinned item a change set changes away from its upstream file. */
export type UpstreamChange = Readonly<{
  module: string;
  name: string;
  licence: string | null;
  /** Whether a publication may carry it changed: its licence allows derivatives, or its owners gave permission. */
  shareable: boolean;
  permission: LicencePermission | null;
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
  /** A process definition's name in its other languages, by language tag (P-21); empty for other items. */
  readonly translatedNames?: Readonly<Record<string, string>>;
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
  /** The changed items the caller decides as their own change, without curating them: their merge counts it (ADR-0028
   * amendment of 14 Dec), the same answer the merge reads. */
  readonly callerOwnWork: readonly ItemLocation[];
}

/** The Thread step that decides a change set (ADR-0031 D4); `null` for one made outside any Workflow. */
export interface ReviewSubject {
  readonly threadId: string;
  readonly stepKey: string;
}

export function readReviewSubject(value: unknown): ReviewSubject | null {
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
  /** The version `items` compares the head with, where what the change set removes still is: not always the one it was
   * opened on, since an update from main moves it. */
  readonly diffBase: string;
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
  readonly upstreamChanges: readonly UpstreamChange[];
  readonly openDecisions: OpenDecisions;
}

/** What merge admission leaves the viewer to do next at this head, as module B says it (`rules.open_decisions`): the
 * web says it and never works it out again. */
export interface OpenDecisions {
  readonly nextStep: ApiSchema<"NextStep">;
  /** Items still waiting for another curator's approval once the viewer merges. */
  readonly approvalItems: readonly ItemLocation[];
}

const NEXT_STEPS = enumMembers<ApiSchema<"NextStep">>({
  check: true,
  blocked: true,
  approvals: true,
  confirm: true,
  merge: true,
});

function readOpenDecisions(value: unknown): OpenDecisions {
  const decisions = readObject(value, "open decisions");
  return {
    nextStep: readOneOf(decisions, "next_step", NEXT_STEPS),
    approvalItems: readArray(decisions["approval_items"], "approval items", readItemLocation),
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

export function readModuleUpdate(value: unknown): ModuleUpdate {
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
    oldLicence: readNullableString(update, "old_licence"),
    licence: readNullableString(update, "licence"),
  };
}

function readUpstreamChange(value: unknown): UpstreamChange {
  const change = readObject(value, "upstream change");
  return {
    module: readString(change, "module"),
    name: readString(change, "name"),
    licence: readNullableString(change, "licence"),
    shareable: readBoolean(change, "shareable"),
    permission: readLicencePermission(change["permission"]),
  };
}

export function readLicencePermission(value: unknown): LicencePermission | null {
  if (value === null || value === undefined) return null;
  const permission = readObject(value, "licence permission");
  return {
    grantedBy: readString(permission, "granted_by"),
    grantedOn: readString(permission, "granted_on"),
    scope: readString(permission, "scope"),
    allowsPublishingChanges: readBoolean(permission, "allows_publishing_changes"),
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
    translatedNames: item["translated_names"] === undefined ? {} : readStringRecord(item, "translated_names"),
  };
}

function readOpenFindings(value: unknown): OpenFindings {
  const findings = readObject(value, "open findings");
  return {
    checkRunMissing: readBoolean(findings, "check_run_missing"),
    failingCheckIds: readStringList(findings, "failing_check_ids"),
    notRunnableCheckIds: readStringList(findings, "not_runnable_check_ids"),
    conflictCheckMissing: readBoolean(findings, "conflict_check_missing"),
    conflictFindingCount: readInteger(findings, "conflict_finding_count"),
    openCandidateCount:
      findings["open_candidate_count"] === undefined ? 0 : readInteger(findings, "open_candidate_count"),
    uncheckedQuestionIds:
      findings["unchecked_question_ids"] === undefined ? [] : readStringList(findings, "unchecked_question_ids"),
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
    diffBase: readString(view, "diff_base"),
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
      callerOwnWork: readArray(summary["caller_own_work"], "caller's own work", readItemLocation),
    },
    openFindings: readOpenFindings(body["open_findings"]),
    maximumCommentCharacters: readInteger(body, "maximum_comment_characters"),
    proposerName: body["proposer_name"] === undefined ? null : readNullableString(body, "proposer_name"),
    mergeBlocks: readMergeBlocks(body["merge_blocks"]),
    actions: readArray(body["actions"], "review actions", readReviewAction),
    moduleUpdates:
      body["module_updates"] === undefined ? [] : readArray(body["module_updates"], "module updates", readModuleUpdate),
    upstreamChanges:
      body["upstream_changes"] === undefined
        ? []
        : readArray(body["upstream_changes"], "upstream changes", readUpstreamChange),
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
