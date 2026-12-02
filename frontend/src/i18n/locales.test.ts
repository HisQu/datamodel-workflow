import { describe, expect, it } from "vitest";
import { ACCOUNT_STATES, type AccountRole } from "../api/accountsApi";
import type { AgentStatus, ApiRouteStatus } from "../api/connectorStatus";
import type { ImportMode } from "../api/content/corporaApi";
import type { ServerConnectionStatus } from "../serverStatus/serverConnection";
import {
  DESCRIBED_PROBLEM_CODES,
  describeUiError,
  RESOURCE_KINDS_WITH_OWN_NOT_FOUND_TEXT,
} from "../errors/errorDescriptions";
import type { UiError } from "../errors/uiError";
import type { ClosedAuthorizationState } from "../features/connectors/pairing/pairingFlow";
import { SEGMENTATION_TEMPLATES } from "../features/sources/import/corpusImport";
import { RESTRICTION_AXIOMS, RESTRICTION_CONSTRAINTS, TERM_KINDS } from "../api/content/ontologyApi";
import { DRAFT_PROBLEMS } from "../features/ontology/proposals/termEditDraft";
import { TERM_EDIT_KINDS } from "../features/ontology/proposals/termPatches";
import { APP_SECTIONS } from "../shell/appSections";
import { PERMISSION_CHANGES } from "../api/permissionHistoryApi";
import { ALLOWED_BY, BLOCKS, PERMISSIONS, SYSTEM_GROUPS } from "../api/access/accessModel";
import { PROJECT_PERMISSIONS_BY_CATEGORY } from "../features/access";
import { TURN_STATES } from "../api/threads/threadDecoders";
import type { AgentOutlook } from "../features/threads/composer/answeringState";
import { THREAD_DISPLAY_STATUSES } from "../features/threads/status/threadStatus";
import { STEP_STATE_WORDS } from "../features/threads/status/stepStateWords";
import { PROFILE_PAGES } from "../features/profile/profilePages";
import { PROCESS_DISPLAYS } from "../features/workflows/view/processDisplay";
import { REVIEWED_TEXT_FIELD_NAMES } from "../features/reviews/diff/textFields";
import { SELECTOR_KINDS, VALUE_KINDS } from "../api/content/authoring/selectorDecoders";
import { ITEM_KINDS } from "../api/content/reviewDecoders";
import { PARAMETER_PROBLEMS, STEP_FORM_KINDS } from "../features/processAuthoring/steps/stepDefinitions";
import { LIBRARY_TABS } from "../features/workflows/library/libraryTabs";
import { NEW_ITEMS } from "../features/workflows/library/newItems";
import { BIND_REFUSALS } from "../features/workflows/model/workflowPorts";
import { ENGLISH as en, ENGLISH_FILES, GERMAN as de, GERMAN_FILES } from "./localeResources";

const MOJIBAKE_MARKERS = /[ÃÂâ�]/;

/** Every leaf as `dotted.key -> text`; array items are keyed by index, as i18next reads them. */
function flatten(value: unknown, prefix = "", out = new Map<string, string>()): Map<string, string> {
  if (typeof value === "string") {
    out.set(prefix, value);
  } else if (typeof value === "object" && value !== null) {
    for (const [key, child] of Object.entries(value)) {
      flatten(child, prefix === "" ? key : `${prefix}.${key}`, out);
    }
  }
  return out;
}

const LOCALES = { en: flatten(en), de: flatten(de) };

/** Plural keys resolve through their `_one` / `_other` forms. */
function hasKey(locale: Map<string, string>, key: string): boolean {
  return locale.has(key) || locale.has(`${key}_other`);
}

// One sample of every error kind, so a new kind without wording fails here.
const SAMPLE_ERRORS: Record<UiError["kind"], UiError> = {
  problem: {
    kind: "problem",
    problem: {
      type: "urn:dmw:error:not_a_known_code",
      title: "",
      status: 400,
      detail: "",
      instance: "/",
      code: "not_a_known_code",
      requestId: "",
      details: {},
    },
  },
  serverUnreachable: { kind: "serverUnreachable" },
  serverTimedOut: { kind: "serverTimedOut" },
  unexpectedResponse: { kind: "unexpectedResponse", status: 502, reason: "notProblemDetails" },
  appOutdated: { kind: "appOutdated" },
  invalidAddress: { kind: "invalidAddress", address: "/nowhere" },
  unexpected: { kind: "unexpected", cause: new Error("fictional") },
};

const ACCOUNT_ROLES: readonly AccountRole[] = ["administrator", "member"];
const IMPORT_MODES: readonly ImportMode[] = ["upsert", "replace_all"];
const AGENT_STATUSES: Record<AgentStatus | ApiRouteStatus, true> = { ready: true, not_installed: true, not_logged_in: true, failed: true };
const CLOSED_AUTHORIZATION_STATES: Record<ClosedAuthorizationState, true> = { approved: true, denied: true, expired: true };

const CONNECTION_STATUSES: Record<ServerConnectionStatus, true> = {
  checking: true,
  connected: true,
  databaseUnavailable: true,
  unreachable: true,
  timedOut: true,
  faulty: true,
};

// The outlook with module C's reason is worded by its key, the reason by `threads.hosting.unavailable`.
const AGENT_OUTLOOKS: Record<Extract<AgentOutlook, string> | keyof Extract<AgentOutlook, object>, true> = {
  cannotRun: true,
  runsWhenYouHost: true,
  joinsNextTurn: true,
  joinsAfterApproval: true,
  joinsAfterSlot: true,
  waitsForHost: true,
  needsRoute: true,
};

/** Keys the Thread views build from server enums and their own states. */
const KEY_GROUPS_BUILT_AT_RUN_TIME: Record<string, readonly string[]> = {
  "administration.accounts.states": ACCOUNT_STATES,
  "threads.composer.cannotWrite": ["closed", "savedNotHost"],
  // No agent chosen is a button or the host's name (`ChooseAgent`), not an outlook text.
  "threads.composer.outlook": Object.keys(AGENT_OUTLOOKS).filter((outlook) => outlook !== "needsRoute"),
  "threads.events.hosting": ["went_live", "saved", "closed", "reopened"],
  "threads.events.hostingReasons": [
    "attached",
    "detached",
    "connector_offline",
    "connector_returned",
    "connector_revoked",
    "hand_off",
    "closed_by_participant",
    "reopened_by_host",
  ],
  "threads.events.workflow": ["started", "skipped", "left", "resumed", "completed"],
  "threads.handOff.offerStates": ["pending", "accepted", "declined", "withdrawn", "expired"],
  "threads.hosting.unavailable": ["not_installed", "not_logged_in", "failed", "no_key"],
  "threads.hosting.fit": ["no", "unknown"],
  "threads.hosting.capabilities": ["text", "reasoning", "tools", "skills", "image_input", "context_tokens"],
  "threads.progress.planStatus": ["pending", "in_progress", "completed"],
  "threads.progress.toolStatus": ["pending", "in_progress", "completed", "failed"],
  "threads.turn.inputPurposes": ["agent_instructions", "history_preamble", "pending_messages", "step_instructions", "step_prompt", "turn_note"],
  "threads.turn.outcomes": ["completed", "failed", "cancelled"],
  "threads.turn.providerContacts": ["none", "possible", "confirmed"],
  "threads.turn.sessionModes": ["continue", "fresh", "isolated"],
  "threads.turnStates": TURN_STATES,
  "threads.versions": [
    "workflow",
    "step",
    "prompt",
    "corpusVersion",
    "subject",
    "historyPreamble",
  ],
  "threads.stepStates": STEP_STATE_WORDS,
  "profile.pages": PROFILE_PAGES.map((page) => page.id),
  "threads.toolTurn.valueKinds": VALUE_KINDS,
  "reviews.item.textFields": REVIEWED_TEXT_FIELD_NAMES,
  "authoring.library.tabs": LIBRARY_TABS,
  "authoring.library.new": NEW_ITEMS.map((item) => item.key),
  "authoring.step.kindHints": STEP_FORM_KINDS,
  "authoring.step.parameter.problems": PARAMETER_PROBLEMS,
  "authoring.selector.kinds": SELECTOR_KINDS,
  "authoring.ask.kinds": ITEM_KINDS,
  "workflows.edit.refusals": BIND_REFUSALS,
  "workflows.node.kinds": ["sub_workflow", "artifact", "unreadable"],
  "workflows.view.displays": PROCESS_DISPLAYS,
  "permissionHistory.changes": PERMISSION_CHANGES,
  "access.permissions": PERMISSIONS,
  "access.short": PERMISSIONS,
  "access.systemGroups": SYSTEM_GROUPS,
  "access.blocks": BLOCKS,
  "access.allowedBy": ALLOWED_BY,
  "access.categories": PROJECT_PERMISSIONS_BY_CATEGORY.map(({ category }) => category),
  "permissionHistory.roles": ["reader", "contributor", "project_administrator"],
  "ontologyViewer.termKinds": TERM_KINDS,
  "ontologyViewer.restrictions.axioms": RESTRICTION_AXIOMS,
  "ontologyViewer.restrictions.constraints": RESTRICTION_CONSTRAINTS,
  "ontologyViewer.proposals.titles": TERM_EDIT_KINDS,
  "ontologyViewer.proposals.problems": DRAFT_PROBLEMS,
};

function keysBuiltAtRunTime(): string[] {
  return [
    ...Object.entries(KEY_GROUPS_BUILT_AT_RUN_TIME).flatMap(([prefix, members]) => members.map((member) => `${prefix}.${member}`)),
    ...THREAD_DISPLAY_STATUSES.flatMap((status) => [`threads.status.${status}.label`, `threads.status.${status}.explanation`]),
    ...(["hostRole", "fork"] as const).flatMap((kind) => [`threads.handOff.kinds.${kind}.title`, `threads.handOff.kinds.${kind}.description`]),
    ...DESCRIBED_PROBLEM_CODES.flatMap((code) => [`errors.problem.${code}.title`, `errors.problem.${code}.message`]),
    ...RESOURCE_KINDS_WITH_OWN_NOT_FOUND_TEXT.map((kind) => `errors.problem.resource_not_found.resourceKinds.${kind}`),
    ...Object.values(SAMPLE_ERRORS).flatMap((error) => {
      const description = describeUiError(error);
      return [description.titleKey, description.messageKey];
    }),
    ...Object.keys(CONNECTION_STATUSES).flatMap((status) => [
      `connection.status.${status}`,
      `connection.explanation.${status}`,
    ]),
    ...APP_SECTIONS.map((section) => section.labelKey),
    ...ACCOUNT_ROLES.map((role) => `profile.accountRoles.${role}`),
    ...IMPORT_MODES.map((mode) => `sources.import.modes.${mode}`),
    ...Object.keys(AGENT_STATUSES).map((status) => `connectors.agentStatus.${status}`),
    ...Object.keys(CLOSED_AUTHORIZATION_STATES).flatMap((state) => [
      `connectors.pairing.closed.${state}.title`,
      `connectors.pairing.closed.${state}.message`,
    ]),
    ...Object.keys(SEGMENTATION_TEMPLATES).map((name) => `sources.import.templates.${name}`),
  ];
}

describe("locales", () => {
  it("have the same keys in English and German", () => {
    const englishKeys = [...LOCALES.en.keys()].sort();
    const germanKeys = [...LOCALES.de.keys()].sort();
    expect(germanKeys).toEqual(englishKeys);
  });

  it.each(Object.entries(LOCALES))("%s has no empty texts", (_language, locale) => {
    expect([...locale].filter(([, text]) => text.trim() === "").map(([key]) => key)).toEqual([]);
  });

  it.each(Object.entries(LOCALES))("%s has no mojibake", (_language, locale) => {
    expect([...locale.values()].filter((text) => MOJIBAKE_MARKERS.test(text))).toEqual([]);
  });

  it.each(Object.entries(LOCALES))("%s has every key the code builds at run time", (_language, locale) => {
    expect(keysBuiltAtRunTime().filter((key) => !hasKey(locale, key))).toEqual([]);
  });

  // Placeholders are structure, not translation: when English drops or renames one, German
  // must too, or it shows the raw `{{name}}` until the next translation pass.
  it("use the same placeholders in English and German", () => {
    const placeholders = (text: string) => [...text.matchAll(/\{\{\s*([\w.]+)[^}]*\}\}/g)].map((m) => m[1]).sort();
    const mismatched = [...LOCALES.en].filter(
      ([key, text]) => placeholders(text).join() !== placeholders(LOCALES.de.get(key) ?? "").join(),
    );
    expect(mismatched.map(([key]) => key)).toEqual([]);
  });

  // Spec: the orchestrator's item of 3 Nov ("1 neuere Vorschläge" in the knowledge data inbox): words after a count
  // agree with it, so the text has plural forms, and i18next picks one only by `count`.
  it.each(Object.entries(LOCALES))("%s has plural forms wherever a count is followed by words", (_language, locale) => {
    const withoutForms = [...locale].filter(([key, text]) => /\{\{count\}\}\s*\p{L}/u.test(text) && !/_(zero|one|two|few|many|other)$/u.test(key));
    expect(withoutForms.map(([key]) => key)).toEqual([]);
  });

  it("have the same area files in English and German", () => {
    const areas = (files: Record<string, unknown>) =>
      Object.keys(files).map((path) => path.slice(path.lastIndexOf("/") + 1)).sort();
    expect(areas(GERMAN_FILES)).toEqual(areas(ENGLISH_FILES));
  });

  it.each(Object.entries({ en: ENGLISH_FILES, de: GERMAN_FILES }))(
    "%s keeps the keys of every area file sorted",
    (_language, files) => {
      const unsorted = Object.entries(files).flatMap(([path, module]) =>
        unsortedObjects(module.default, path.slice(path.lastIndexOf("/") + 1)),
      );
      expect(unsorted).toEqual([]);
    },
  );
});

/** The paths of objects whose keys are not in sorted order, so the files stay easy to scan. */
function unsortedObjects(value: unknown, path: string): string[] {
  if (typeof value !== "object" || value === null || Array.isArray(value)) {
    return [];
  }
  const keys = Object.keys(value);
  const own = keys.join() === [...keys].sort().join() ? [] : [path];
  return own.concat(
    keys.flatMap((key) => unsortedObjects((value as Record<string, unknown>)[key], `${path} > ${key}`)),
  );
}
