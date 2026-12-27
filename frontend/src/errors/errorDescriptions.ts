import type { ApiSchema } from "../api/apiSchema";
import { RETRY_HELPS_CODES } from "../api/generated/problemCodes";
import type { ProblemDetails } from "../api/http/problemDetails";
import { causeOf } from "./problemCauses";
import { isFaultOfDmw, type SignInRefusal, type UiError } from "./uiError";

/**
 * Problem codes of the DMW server (`server/src/dmw/kernel/error_codes.py`, `ErrorCode`) that the
 * web app has its own wording for. Each has `errors.problem.<code>.title` and `.message`
 * in every locale; the locale test checks that. Other codes get a generic text that names
 * the code, so a new server code is never mistaken for a known one.
 */
export const DESCRIBED_PROBLEM_CODES = [
  "internal_error",
  "configuration_invalid",
  "dependency_unavailable",
  "storage_low",
  "invalid_identifier",
  "invalid_version_reference",
  "illegal_state_transition",
  "request_validation_failed",
  "malformed_request",
  "route_not_found",
  "method_not_allowed",
  "resource_not_found",
  "resource_already_exists",
  "invalid_value",
  "authentication_required",
  "invalid_credentials",
  "account_disabled",
  "permission_denied",
  "csrf_token_invalid",
  "last_project_administrator",
  "last_administrator",
  "group_order_conflict",
  "first_administrator_setup_closed",
  "account_pending",
  "self_registration_closed",
  "email_link_invalid",
  "email_link_conflict",
  "project_creation_not_allowed",
  "project_limit_reached",
  "account_limit_reached",
  "project_restore_period_running",
  "project_purge_unavailable",
  "rate_limited",
  "content_version_conflict",
  "corpus_import_invalid",
  "import_kind_mismatch",
  "segmentation_configuration_invalid",
  "content_limit_exceeded",
  "stored_content_invalid",
  "content_store_failed",
  "connector_limit_reached",
  "definition_invalid",
  "review_decision_stale",
  "review_approvals_missing",
  "review_acknowledgement_required",
  "merge_blocked_by_shape_violations",
  "merge_blocked_by_maintained_items",
  "merge_blocked_by_inconsistency",
  "merge_blocked_unchecked",
  "change_set_merge_conflict",
  "rdf_syntax_invalid",
  "repository_reference_unreadable",
  "maintained_item_edited",
  "acceptance_blocked_by_checks",
  "dataset_version_conflict",
  "dataset_member_invalid",
  "dataset_checks_failed",
  "ontology_release_checks_failed",
  "dataset_version_unchecked",
  "export_target_failed",
  "stored_data_invalid",
  "thread_log_conflict",
  "idempotency_key_conflict",
  "thread_not_live",
  "thread_busy",
  "invalid_fork_point",
  "capability_mismatch",
  "context_limit_exceeded",
  "secret_detected",
  "output_invalid",
  "output_missing",
  "predecessor_failed",
  "failure_unclassified",
  "item_withdrawn",
  "thread_log_invalid",
  "connector_offline",
  "connector_lost",
  "connector_busy",
  "agent_unavailable",
  "model_unavailable",
  "permission_profile_unknown",
  "agent_session_unavailable",
  "agent_failed",
  "turn_interrupted",
  "turn_timed_out",
  "provider_rate_limited",
  "provider_request_failed",
  "tool_not_allowed",
  "tool_call_limit_exceeded",
  "tool_consent_required",
  "tool_failed",
  // Thread and tool turns (live round, 29 Oct): a plain sentence, the next action, details folded.
  "connector_revoked",
  "skill_server_unavailable",
  "provider_authentication_failed",
  "provider_insufficient_credits",
  "tool_not_reviewed",
  "tool_runtime_unavailable",
  "tool_timed_out",
  "tool_output_too_large",
  "item_tools_denied",
  "workspace_access_denied",
  "tool_input_unavailable",
  "tool_environment_failed",
  "tool_model_unavailable",
  "tool_output_upload_failed",
] as const satisfies readonly ServerProblemCode[];

type DescribedProblemCode = (typeof DESCRIBED_PROBLEM_CODES)[number];

/** Every code the server may answer with: its one registry, `ErrorCode`, through the OpenAPI schema. */
type ServerProblemCode = ApiSchema<"Problem">["code"];

/**
 * Server codes the app has no wording of its own for yet: they show the generic text that
 * names the code. A ratchet (rule ratchet-baselines): this list only shrinks. A new server
 * code fails the build until it is described above or listed here with its reason.
 */
export const UNDESCRIBED_PROBLEM_CODES = [
  // Reach no person in the web app: the server's own start-up check, and the connector protocol.
  "state_machine_definition_invalid",
  "protocol_message_invalid",
  "message_type_unsupported",
  "protocol_version_unsupported",
  "turn_input_digest_mismatch",
  "no_active_turn",
  "permission_answer_impossible",
  // Content and data model changes, still to word with their pages.
  "capture_conflict",
  "companion_edit_unsupported",
  "companion_publication_unknown",
  "item_retired",
  // Releases, exports and ResearchSpace: administrators' pages, still to word.
  "correction_base_stale",
  "export_target_changed",
  "export_interrupted",
  "researchspace_not_configured",
  "researchspace_not_enabled",
  "researchspace_projects_conflict",
  "researchspace_configuration_failed",
  "researchspace_unavailable",
  "researchspace_interrupted",
] as const satisfies readonly ServerProblemCode[];

/** The compiler's check that both lists together cover every server code, and don't overlap. */
type Unlisted = Exclude<ServerProblemCode, DescribedProblemCode | (typeof UNDESCRIBED_PROBLEM_CODES)[number]>;
type ListedTwice = Extract<DescribedProblemCode, (typeof UNDESCRIBED_PROBLEM_CODES)[number]>;
export const EVERY_SERVER_CODE_LISTED: [Unlisted, ListedTwice] extends [never, never]
  ? true
  : { unlisted: Unlisted; listedTwice: ListedTwice } = true;

/**
 * Kinds of record (`details.resource_kind` of `resource_not_found`) whose absence has its
 * own message, `errors.problem.resource_not_found.resourceKinds.<kind>`, because the
 * general one ("check the link") does not say what to do.
 */
export const RESOURCE_KINDS_WITH_OWN_NOT_FOUND_TEXT = [
  "device_authorization",
  "connector",
  // Someone to be made curator of an item who may not view the project (any more).
  "membership",
  "thread",
  "entry",
  "turn",
  "host_offer",
  "ontology_term",
  "role",
] as const;

/**
 * Refusals whose reason changes what to do: each has its own title and text,
 * `errors.problem.<code>.reasons.<reason>.title` and `.message`, before any kind-of-record
 * text. Any other reason keeps its code's text. The reason is `details.reason`, or where the
 * server names it otherwise, the rule or the field it refuses (`reasonOf`).
 */
export const REASONS_WITH_OWN_TEXT = {
  // A library's item, which the project derives instead of replacing (ADR-0037 D7, J2-09).
  // A document of a reading round one gave something on and was taken off (C-B3): not a broken link.
  resource_not_found: ["held_by_library", "reading_document_no_longer_yours"],
  // A document added to a reading round that has it with the same result, also while nobody reads it (C-B3).
  resource_already_exists: ["reading_document_in_round"],
  // A connector older than the tool needs: the one remedy is an update on that PC (PK2-T1).
  tool_runtime_unavailable: ["connector_outdated"],
  // A tool's setup names its cause (#206, #214): only the network is told to check the internet;
  // a package the connector doesn't carry, to update it. Details say the rest.
  tool_environment_failed: ["network", "package_not_carried"],
  // A tool stopped at its own memory limit: less input at once, or a higher limit in review (#208).
  tool_failed: ["memory_exhausted"],
  // The LLM account behind the agent reached a limit (connector CN-5 step 8): another account, agent or later. A record
  // naming its agent and PC words the limit there with the sign-in (`RouteNotReady`); this is the text without them.
  agent_failed: ["usage_limit"],
  // A turn ended because its host may no longer read the project, not the reader's role (SOT-01b);
  // a person or group not below one's highest group, whatever one holds (GS-3, `outranked`);
  // a review decision on items none of which one curates, the refusal the review serves (audit C2);
  // an import from a repository no connection or App installation grants, on every import form (#227).
  permission_denied: ["project_access_ended", "rank", "curates_none", "repository_not_granted"],
  // A project held for its move to a new DMW process ontology: not a format problem of the item (audit B14);
  // a new Workflow or copy under a name the project or the chosen change set holds (E3, 25 Nov): another name, or edit that one.
  definition_invalid: ["process_ontology_upgrade", "workflow_name_held"],
  // A batch's plan without an LLM for its agent steps, or a scope with nothing in it (audit C6);
  // a reading round's refusal naming an error type not attached to that kind of statement;
  // a round's lead or reader without the project right that part asks (#288).
  invalid_value: ["thread_settings_route", "scope", "error_type_not_applicable", "round_person_not_allowed"],
  // A service that did not answer in time, such as GitHub in a Cloud import's check (live, 30 Nov):
  // it took too long, so waiting a minute helps; the server's sentence names the service.
  dependency_unavailable: ["timeout"],
  // A maintained rebuild whose Run was closed: not a PC offline, which is the code's own text (Sol round 1 of #15, P2-6).
  thread_not_live: ["run_closed"],
  // A verdict saved after its reading round's lead closed it: the round, not a stale page (workshop rehearsal, 14 Dec).
  // A round deleted after someone judged or commented in it meanwhile: it is closed instead (#292).
  illegal_state_transition: ["reading_round_closed", "reading_round_judged"],
  // A merge asked on a version no check ran on starts its checks (R-3): they run now, or the last one could not run and
  // runs again; either way the person merges once they finish, never stuck on a bare refusal.
  merge_blocked_unchecked: ["checks_running", "checks_failed"],
} as const satisfies Partial<Record<DescribedProblemCode, readonly string[]>>;

type ReasonCode = keyof typeof REASONS_WITH_OWN_TEXT;

/**
 * Own reasons whose text names the item from the problem's `details.name` in the reader's
 * language: the server's English sentence only repeats it, so it waits behind Details.
 */
const REASONS_NAMING_THEIR_ITEM: ReadonlySet<string> = new Set([
  "errors.problem.definition_invalid.reasons.workflow_name_held",
]);

/**
 * Codes whose server explanation (`detail`, in English) says what to fix, such as the line of
 * an import or the rule a password breaks. It is shown as technical detail under the text.
 */
const PROBLEM_CODES_WITH_HELPFUL_DETAIL: ReadonlySet<string> = new Set<DescribedProblemCode>([
  // The title is generic; the server names the service: the database, the sign-in engine, B's checks.
  "dependency_unavailable",
  // The server names the conflict and its remedy, such as revoking an existing server key (F124).
  "resource_already_exists",
  "invalid_value",
  // The server names what clashes, such as the items changed on both sides, or where the Turtle fails (REV-02).
  "change_set_merge_conflict",
  "rdf_syntax_invalid",
  "request_validation_failed",
  "corpus_import_invalid",
  "segmentation_configuration_invalid",
  "content_limit_exceeded",
  "connector_limit_reached",
  "project_limit_reached",
  "definition_invalid",
  "capability_mismatch",
  "context_limit_exceeded",
  "secret_detected",
  "output_invalid",
  // The server names the output the turn did not hand in, and the withdrawn items (Sol round 1 of #15, P2-6).
  "output_missing",
  "item_withdrawn",
  "agent_failed",
  // The connector says why: not logged in, adapter missing, chosen permission mode not offered (F-2).
  "agent_unavailable",
  "provider_request_failed",
  // The connector names the command that approves the tool version on the host's PC.
  "tool_consent_required",
  // The tool's own message (F-2): technical, so it is folded behind Details.
  "tool_failed",
  // The connector's or server's plain reason, which says which of two causes it was (Sol N1, N5).
  "item_tools_denied",
  "tool_timed_out",
  // What the connector or tool says went wrong: named in the text, folded behind Details.
  "tool_environment_failed",
  "tool_input_unavailable",
  "tool_model_unavailable",
  "tool_output_too_large",
  "tool_output_upload_failed",
  "tool_runtime_unavailable",
  // Why the last check of an unchecked head could not run, as the server's check start said (R-3).
  "merge_blocked_unchecked",
]);

/** Codes whose server explanation is technical: shown folded behind Details, not in the main text. */
const PROBLEM_CODES_WITH_TECHNICAL_DETAIL: ReadonlySet<string> = new Set<DescribedProblemCode>([
  "tool_failed",
  "tool_environment_failed",
  "tool_input_unavailable",
  "tool_model_unavailable",
  "tool_output_too_large",
  "tool_output_upload_failed",
  "tool_runtime_unavailable",
  "merge_blocked_unchecked",
]);

export interface UiErrorDescription {
  readonly titleKey: string;
  readonly messageKey: string;
  readonly messageValues: Readonly<Record<string, string | number>>;
  readonly tone: "error" | "warning";
  /** Offer "Try again" when the caller can retry. */
  readonly retryable: boolean;
  /** The text words the problem's own reason (`REASONS_WITH_OWN_TEXT`): it says more than the server's sentence. */
  readonly ownReason: boolean;
  /** A fault of DMW's own (`isFaultOfDmw`, PRV-182): the notice offers to report it, with its reference. */
  readonly reportable: boolean;
  /** Quote this when reporting the problem; it is in every server log line. */
  readonly requestId: string | null;
  /** The server's own explanation, in English, where it helps the user fix the input. */
  readonly technicalDetail: string | null;
  /** The explanation is technical, such as a tool's own message: it waits behind Details. */
  readonly technicalDetailFolded?: boolean;
  /** The agent's own failure words, redacted and bounded by the server (D-4): behind Details, beside DMW's cause. */
  readonly agentMessage?: string;
  /** A project the text names as `{{project}}`, by its ID: shown by its name (J2-09). */
  readonly namedProject?: string;
  /** The PC the text names as `{{pc}}`, by its connector's ID: shown by its name where it is the reader's own (TA-4). */
  readonly namedPc?: string;
}

/** What the user is told about an error, as i18n keys. */
export function describeUiError(error: UiError): UiErrorDescription {
  return { ...describeByKind(error), reportable: isFaultOfDmw(error) };
}

function describeByKind(error: UiError): Omit<UiErrorDescription, "reportable"> {
  switch (error.kind) {
    case "problem": {
      const { code, requestId, status, detail, details } = error.problem;
      const described = isDescribedProblemCode(code);
      const reason = ownReason(error.problem);
      const project = details["owning_project_id"];
      const connector = details["connector_id"];
      const agentMessage = causeOf(error.problem, "agent_failed")?.agent_message;
      const unread = causeOf(error.problem, "repository_reference_unreadable")?.unread;
      return {
        titleKey:
          reason !== null
            ? `${reason}.title`
            : described
              ? `errors.problem.${code}.title`
              : "errors.problem.unknown.title",
        messageKey:
          reason !== null
            ? `${reason}.message`
            : described
              ? problemMessageKey(error.problem)
              : "errors.problem.unknown.message",
        messageValues: {
          code,
          status,
          ...(reason !== null && typeof details["name"] === "string" ? { name: details["name"] } : {}),
          ...limitValues(details),
          ...(unread === undefined ? {} : { unread }),
        },
        tone: status >= 500 ? "error" : "warning",
        retryable: RETRY_HELPS_CODES.has(code),
        ownReason: reason !== null,
        requestId: requestId === "" ? null : requestId,
        technicalDetail:
          PROBLEM_CODES_WITH_HELPFUL_DETAIL.has(code) && detail !== ""
            ? withNamedItems(detail, details["items"])
            : null,
        technicalDetailFolded:
          PROBLEM_CODES_WITH_TECHNICAL_DETAIL.has(code) || (reason !== null && REASONS_NAMING_THEIR_ITEM.has(reason)),
        ...(reason !== null && typeof project === "string" ? { namedProject: project } : {}),
        ...(reason !== null && typeof connector === "string" ? { namedPc: connector } : {}),
        ...(agentMessage == null ? {} : { agentMessage }),
      };
    }
    case "serverUnreachable":
      return simpleDescription("serverUnreachable", "error", true);
    case "serverTimedOut":
      return simpleDescription("serverTimedOut", "error", true);
    case "requestTooLarge":
      // Sending the same again cannot help: the file has to be smaller, or the limit higher.
      return simpleDescription("requestTooLarge", "warning", false);
    case "unexpectedResponse":
      return {
        ...simpleDescription("unexpectedResponse", "error", true),
        messageValues: { status: error.status },
      };
    case "appOutdated":
      // Retrying can't help; `ErrorNotice` offers the reload instead.
      return simpleDescription("appOutdated", "warning", false);
    case "invalidAddress":
      return {
        ...simpleDescription("invalidAddress", "warning", false),
        messageValues: { address: error.address },
      };
    case "signInRefused":
      // Signing in again cannot help: one runs, or the tab holds a session; the text says which (#339).
      return {
        ...simpleDescription(`signInRefused.${error.reason}`, "warning", false),
        messageValues: error.reason === "alreadySignedIn" ? { email: error.email } : {},
      };
    case "unexpected":
      return simpleDescription("unexpected", "error", true);
  }
}

function simpleDescription(
  key: Exclude<UiError["kind"], "problem" | "signInRefused"> | `signInRefused.${SignInRefusal["reason"]}`,
  tone: UiErrorDescription["tone"],
  retryable: boolean,
): Omit<UiErrorDescription, "reportable"> {
  return {
    titleKey: `errors.${key}.title`,
    messageKey: `errors.${key}.message`,
    messageValues: {},
    tone,
    retryable,
    ownReason: false,
    requestId: null,
    technicalDetail: null,
  };
}

function problemMessageKey(problem: ProblemDetails): string {
  const resourceKind = problem.details["resource_kind"];
  const ownText = RESOURCE_KINDS_WITH_OWN_NOT_FOUND_TEXT.find((kind) => kind === resourceKind);
  if (problem.code === "resource_not_found" && ownText !== undefined)
    return `errors.problem.resource_not_found.resourceKinds.${ownText}`;
  // A turn stopped at its time limit names it, where its record does (CN-11); older records keep the general text. A
  // step that writes a draft says that none was handed in (threads.md T-3b).
  if (problem.code === "turn_timed_out" && "seconds" in limitValues(problem.details)) {
    return problem.details["draft_handed_in"] === false
      ? "errors.problem.turn_timed_out.messageWithoutDraft"
      : "errors.problem.turn_timed_out.messageWithLimit";
  }
  return `errors.problem.${problem.code}.message`;
}

/** The time limit a problem names, as the text's `{{seconds}}`. */
function limitValues(details: ProblemDetails["details"]): { readonly seconds?: number } {
  const seconds = details["timeout_seconds"];
  return typeof seconds === "number" ? { seconds } : {};
}

/** The i18n key prefix of a refusal's own reason text, `errors.problem.<code>.reasons.<reason>`; `null` for any other. */
function ownReason(problem: ProblemDetails): string | null {
  const reason = reasonOf(problem);
  if (!(problem.code in REASONS_WITH_OWN_TEXT) || typeof reason !== "string") return null;
  const listed: readonly string[] = REASONS_WITH_OWN_TEXT[problem.code as ReasonCode];
  return listed.includes(reason) ? `errors.problem.${problem.code}.reasons.${reason}` : null;
}

/** What a problem names as its reason: the process ontology upgrade names its `rule`, a refused value its `field`
 * (as a key: `thread_settings.route` is `thread_settings_route`), a refusal without a reason its `refusal`, any
 * other its `reason`. */
function reasonOf(problem: ProblemDetails): unknown {
  const { details } = problem;
  if (problem.code === "definition_invalid") return details["rule"];
  const field = details["field"];
  if (problem.code === "invalid_value") return typeof field === "string" ? field.replaceAll(".", "_") : null;
  return details["reason"] ?? details["refusal"];
}

/** The server's sentence with the items it names in `details.items`, such as those a process ontology hold waits on,
 * which the sentence itself leaves out. */
function withNamedItems(detail: string, items: unknown): string {
  return typeof items === "string" && items !== "" ? `${detail} (${items})` : detail;
}

function isDescribedProblemCode(code: string): code is DescribedProblemCode {
  return (DESCRIBED_PROBLEM_CODES as readonly string[]).includes(code);
}
