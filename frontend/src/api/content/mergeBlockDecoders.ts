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
import { readRecordedProblem, type RecordedProblem } from "../threads/recordedProblem";
import { readFindingItem, type FindingItem } from "./conflictCheckDecoders";
import { REVIEW_ACTIONS, type ReviewActionName } from "./reviewActions";
import { readStringList } from "./contentDecoders";

/**
 * What blocks a merge (reviews.md R-3), as the review page and the editor's check read it:
 * the server's verdict and the shapes violations of a head, or of a draft, split against
 * its base. One decoder for both.
 */

export type CheckFinding = Readonly<Pick<ApiSchema<"CheckFindingBody">, "message" | "focus" | "rule" | "severity">>;
export interface ShapeViolation {
  readonly checkId: string;
  readonly checkTitle: string | null;
  readonly finding: CheckFinding;
}
/** A head's findings of one kind split against its base (R-3). */
export interface FindingSplit {
  readonly introduced: readonly ShapeViolation[];
  readonly preExisting: readonly ShapeViolation[];
  /** About terms an upstream owner brings in this change (a pin it adds or moves): theirs, never blocking. */
  readonly upstream: readonly ShapeViolation[];
  /** New findings the engine's counts prove beyond the listed ones; new violations among them block too. */
  readonly unlistedIntroduced: number;
  /** Checks neither the lists nor the counts could compare, or whose base did not run: they block nothing (R-3). */
  readonly uncomparedCheckIds: readonly string[];
}
/** A head's shapes violations split against its base (R-3), the review's and the editor's for a draft; beside them its warnings and infos, which never block. */
export interface ShapeViolations extends FindingSplit {
  readonly nonBlocking: FindingSplit;
}
export const NO_FINDINGS: FindingSplit = {
  introduced: [],
  preExisting: [],
  upstream: [],
  unlistedIntroduced: 0,
  uncomparedCheckIds: [],
};
/** The server's R-3 verdict; the web never infers it from the listed findings. */
/** An item the change keeps up to date that the merge would land out of date (ADR-0044). */
export interface MaintainedBlock {
  readonly itemId: string;
  readonly name: string | null;
  readonly fix: "rebuild" | "update_from_main" | "change_declaration";
  readonly problem: string | null;
}
/** Module C's rebuild of those items at the reviewed head: its state, its Run, and why it failed. */
export interface MaintainedRebuildStatus {
  readonly state: ApiSchema<"RebuildState"> | null;
  readonly threadId: string | null;
  readonly problem: RecordedProblem | null;
}
/** An item the change leaves as it is that states what a failing consistency check is about (R-3). */
export interface ContradictingItem {
  readonly item: FindingItem;
  /** What in it contradicts: the failing consistency findings about what it states. */
  readonly findings: readonly CheckFinding[];
  /** The change set may remove it as it stands: a kind without a lifecycle that no upstream pin names. */
  readonly retirable: boolean;
}
/** A term the bound document view names that the merged data model would lack in that role (DV-3). */
export interface DocumentViewBlock {
  /** The view's field, as the merge's refusal names it. */
  readonly field: string;
  /** Null where the bound item is no document view at all. */
  readonly term: string | null;
  /** What the view uses the term as; null with `term`. */
  readonly role: (typeof VIEW_TERM_ROLES)[number] | null;
}
export interface MergeBlocks {
  readonly blocked: boolean;
  /** No check ran on the head: it is checked again before it merges (R-3). */
  readonly unchecked: boolean;
  readonly inconsistencyCheckIds: readonly string[];
  /** With a failing consistency check: its cause, most contradictions first. */
  readonly contradictingItems: readonly ContradictingItem[];
  readonly shapeViolations: ShapeViolations;
  readonly maintainedItems: readonly MaintainedBlock[];
  /** Kept-up-to-date items built from each other. */
  readonly maintainedCycle: readonly string[];
  readonly maintainedRebuild: MaintainedRebuildStatus | null;
  readonly documentView: readonly DocumentViewBlock[];
  /** The update of the view that clears `documentView` in this change set; null where a person must revise the view (#283). */
  readonly documentViewUpdate: DocumentViewUpdate | null;
  /** Module B's review actions that move each blocking group on (R-3); the review's `actions` say which the caller
   * may take. */
  readonly remedies: Readonly<Partial<Record<BlockGroup, readonly ReviewActionName[]>>>;
}
export type BlockGroup = ApiSchema<"BlockGroup">;
const BLOCK_GROUPS = enumMembers<BlockGroup>({
  unchecked: true,
  inconsistency: true,
  shape_violations: true,
  maintained_items: true,
  document_view: true,
});
/** The bound document view's new version that drops the terms the change removes and names renamed ones anew (#283). */
export interface DocumentViewUpdate {
  readonly itemId: string;
  /** The view's version at the head, which the replace edit is based on. */
  readonly basedOn: string;
  /** The view's new definition, as the replace edit carries it: the server's own, sent back unchanged. */
  readonly content: ApiSchema<"ItemContent">;
}

export type FindingSeverity = ApiSchema<"FindingSeverity">;
const FINDING_SEVERITIES = enumMembers<FindingSeverity>({ violation: true, warning: true, info: true });

/**
 * A finding a check result lists; `severity` is `null` where the report states none: a readiness case's problems, and
 * a tool's `check_report`, whose findings need only a message (`CheckReportValue`).
 */
export interface ResultFinding {
  readonly message: string;
  readonly severity: FindingSeverity | null;
  /** The node the finding is about, in N-Triples syntax; `null` for none, absent where the report names none (a tool's `check_report`). */
  readonly focus?: string | null;
}

const readSeverity = (finding: JsonObject): FindingSeverity => readOneOf(finding, "severity", FINDING_SEVERITIES);

/** A finding's message, severity and node, as a check result lists it (only a violation fails a check). */
export function readListedFinding(value: unknown): ResultFinding {
  const finding = readObject(value, "finding");
  return {
    message: readString(finding, "message"),
    severity: finding["severity"] === undefined ? null : readSeverity(finding),
    ...(finding["focus"] === undefined ? {} : { focus: readNullableString(finding, "focus") }),
  };
}
function readCheckFinding(value: unknown): CheckFinding {
  const finding = readObject(value, "finding");
  return {
    message: readString(finding, "message"),
    severity: readSeverity(finding),
    focus: readNullableString(finding, "focus"),
    rule: readNullableString(finding, "rule"),
  };
}

function readShapeViolation(value: unknown): ShapeViolation {
  const violation = readObject(value, "shape violation");
  return {
    checkId: readString(violation, "check_id"),
    checkTitle: readNullableString(violation, "check_title"),
    finding: readCheckFinding(violation["finding"]),
  };
}
function readFindingSplit(shapes: JsonObject): FindingSplit {
  return {
    introduced: readArray(shapes["introduced"], "introduced findings", readShapeViolation),
    preExisting: readArray(shapes["pre_existing"], "pre-existing findings", readShapeViolation),
    upstream:
      shapes["upstream"] === undefined ? [] : readArray(shapes["upstream"], "upstream findings", readShapeViolation),
    unlistedIntroduced: readInteger(shapes, "unlisted_introduced"),
    uncomparedCheckIds: readStringList(shapes, "uncompared_check_ids"),
  };
}
export function readShapeViolations(value: unknown): ShapeViolations {
  const shapes = readObject(value, "shape violations");
  return {
    ...readFindingSplit(shapes),
    nonBlocking: readFindingSplit(readObject(shapes["non_blocking"], "non-blocking findings")),
  };
}
const MAINTAINED_FIXES = ["rebuild", "update_from_main", "change_declaration"] as const;
const VIEW_TERM_ROLES = ["class", "property"] as const;
export function readDocumentViewBlock(value: unknown): DocumentViewBlock {
  const block = readObject(value, "document view block");
  const role = block["role"] === null ? null : readOneOf(block, "role", VIEW_TERM_ROLES);
  return { field: readString(block, "field"), term: readNullableString(block, "term"), role };
}

function readDocumentViewUpdate(value: unknown): DocumentViewUpdate | null {
  if (value === undefined || value === null) return null;
  const update = readObject(value, "document view update");
  return {
    itemId: readString(update, "item_id"),
    basedOn: readString(update, "based_on"),
    content: readObject(update["content"], "view definition") as ApiSchema<"ItemContent">,
  };
}

function readMaintainedBlock(value: unknown): MaintainedBlock {
  const block = readObject(value, "maintained item block");
  return {
    itemId: readString(block, "item_id"),
    name: readNullableString(block, "name"),
    fix: readOneOf(block, "fix", MAINTAINED_FIXES),
    problem: readNullableString(block, "problem"),
  };
}

const REBUILD_STATES = enumMembers<ApiSchema<"RebuildState">>({
  running: true,
  waiting_for_host: true,
  committed: true,
  failed: true,
  superseded: true,
});
function readMaintainedRebuild(value: unknown): MaintainedRebuildStatus | null {
  if (value === undefined || value === null) return null;
  const rebuild = readObject(value, "maintained rebuild");
  return {
    state: rebuild["state"] === null ? null : readOneOf(rebuild, "state", REBUILD_STATES),
    threadId: readNullableString(rebuild, "thread_id"),
    problem: readRecordedProblem(rebuild["problem"], "rebuild problem"),
  };
}

function readContradictingItem(value: unknown): ContradictingItem {
  const entry = readObject(value, "contradicting item");
  return {
    item: readFindingItem(entry["item"]),
    findings: readArray(entry["findings"], "contradictions", readCheckFinding),
    retirable: readBoolean(entry, "retirable"),
  };
}

function readRemedies(value: unknown): MergeBlocks["remedies"] {
  if (value === undefined) return {};
  const remedies = readObject(value, "merge block remedies");
  return Object.fromEntries(
    BLOCK_GROUPS.filter((group) => remedies[group] !== undefined).map((group) => [
      group,
      readArray(remedies[group], "remedies", (action) => readOneOf({ action }, "action", REVIEW_ACTIONS)),
    ]),
  );
}

export function readMergeBlocks(value: unknown): MergeBlocks {
  const blocks = readObject(value, "merge blocks");
  return {
    blocked: readBoolean(blocks, "blocked"),
    unchecked: readBoolean(blocks, "unchecked"),
    inconsistencyCheckIds: readStringList(blocks, "inconsistency_check_ids"),
    contradictingItems:
      blocks["contradicting_items"] === undefined
        ? []
        : readArray(blocks["contradicting_items"], "contradicting items", readContradictingItem),
    shapeViolations: readShapeViolations(blocks["shape_violations"]),
    maintainedItems:
      blocks["maintained_items"] === undefined
        ? []
        : readArray(blocks["maintained_items"], "maintained items", readMaintainedBlock),
    maintainedCycle: blocks["maintained_cycle"] === undefined ? [] : readStringList(blocks, "maintained_cycle"),
    maintainedRebuild: readMaintainedRebuild(blocks["maintained_rebuild"]),
    documentView:
      blocks["document_view"] === undefined
        ? []
        : readArray(blocks["document_view"], "document view blocks", readDocumentViewBlock),
    documentViewUpdate: readDocumentViewUpdate(blocks["document_view_update"]),
    remedies: readRemedies(blocks["remedies"]),
  };
}
