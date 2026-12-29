import { describe, expect, it, vi } from "vitest";
import type { ProblemDetails } from "../api/http/problemDetails";
import i18n from "../i18n";
import englishErrors from "../i18n/locales/en/errors.json";
import { DESCRIBED_PROBLEM_CODES, describeUiError, UNDESCRIBED_PROBLEM_CODES } from "./errorDescriptions";
import { reportUiError, type UiError } from "./uiError";

describe("a change that does not merge or parse (REV-02, review of 10 Nov)", () => {
  // Spec: each says what happened and what to do in the reader's language; the server's own explanation
  // follows where it names what to fix (the items changed on both sides, where the Turtle fails).
  it.each([
    ["change_set_merge_conflict", 409, "English detail"],
    ["merge_blocked_by_inconsistency", 409, "English detail"],
    ["rdf_syntax_invalid", 422, "English detail"],
  ] as const)("words %s itself", (code, status, technicalDetail) => {
    expect(describeUiError({ kind: "problem", problem: problem(code, status) })).toMatchObject({
      titleKey: `errors.problem.${code}.title`,
      messageKey: `errors.problem.${code}.message`,
      technicalDetail,
    });
  });
});

function problem(code: string, status: number, requestId = ""): ProblemDetails {
  return {
    type: `urn:dmw:error:${code}`,
    title: "",
    status,
    detail: "English detail",
    instance: "/",
    code,
    requestId,
    details: {},
  };
}

describe("a repository line DMW can't read (3 Dec, Daniel's session)", () => {
  // Spec: the reader's language quotes the part DMW could not read, so the person sees what to change.
  it("quotes the unread part in its own words", () => {
    const refused = { ...problem("repository_reference_unreadable", 422), details: { unread: "blob/main/core.ttl" } };
    expect(describeUiError({ kind: "problem", problem: refused })).toMatchObject({
      titleKey: "errors.problem.repository_reference_unreadable.title",
      messageValues: { unread: "blob/main/core.ttl" },
    });
  });
});

describe("describeUiError", () => {
  it("keys a known problem's text on its code, not on the server's English detail", () => {
    const description = describeUiError({
      kind: "problem",
      problem: problem("dependency_unavailable", 503, "fictional-request"),
    });
    expect(description).toMatchObject({
      titleKey: "errors.problem.dependency_unavailable.title",
      messageKey: "errors.problem.dependency_unavailable.message",
      tone: "error",
      retryable: true,
      requestId: "fictional-request",
      technicalDetail: "English detail",
    });
  });

  // Spec: M1, the server's error registry decides whether trying again helps; the web app keeps no list of its own.
  it("offers a retry exactly where the server's registry says trying again helps", () => {
    expect(describeUiError({ kind: "problem", problem: problem("connector_busy", 503) }).retryable).toBe(true);
    expect(describeUiError({ kind: "problem", problem: problem("capability_mismatch", 422) }).retryable).toBe(false);
    // Spec: Sol r1 R1-03 of the run-recovery package (26 Nov): the version store's failure is on the server's side and says
    // "Try again", so a read that failed with it offers the retry (a step's plan read, A3-11).
    // offers a retry when the content store failed.
    expect(describeUiError({ kind: "problem", problem: problem("content_store_failed", 500) }).retryable).toBe(true);
  });

  // Spec: D-4 (Johannes, 2 Dec 17:22): a Run shows the agent's own failure words, redacted and bounded by the server,
  // beside DMW's classified cause; only for the code whose cause carries them.
  it("carries an agent failure's own words beside DMW's text, and no other code's", () => {
    const words = "Fictional provider error: overloaded.";
    const failed = { ...problem("agent_failed", 502), details: { reason: "error", agent_message: words } };
    const other = { ...problem("agent_unavailable", 503), details: { agent_message: words } };
    expect(describeUiError({ kind: "problem", problem: failed })).toMatchObject({
      messageKey: "errors.problem.agent_failed.message",
      agentMessage: words,
    });
    expect(describeUiError({ kind: "problem", problem: other }).agentMessage).toBeUndefined();
    expect(describeUiError({ kind: "problem", problem: problem("agent_failed", 502) }).agentMessage).toBeUndefined();
    // shows the connector's reason when an agent is unavailable, such as a missing login (F-2).
    {
      const notLoggedIn = {
        ...problem("agent_unavailable", 503),
        detail: "The agent is not logged in on the host's PC.",
      };
      expect(describeUiError({ kind: "problem", problem: notLoggedIn }).technicalDetail).toBe(
        "The agent is not logged in on the host's PC.",
      );
    }
  });

  it("names an unknown code instead of passing it off as a known one", () => {
    const description = describeUiError({ kind: "problem", problem: problem("item_not_found", 404) });
    expect(description).toMatchObject({
      titleKey: "errors.problem.unknown.title",
      messageValues: { code: "item_not_found", status: 404 },
      tone: "warning",
      retryable: false,
      requestId: null,
    });
  });

  it("says what is missing for kinds of record with their own not-found text", () => {
    const pairing = { ...problem("resource_not_found", 404), details: { resource_kind: "device_authorization" } };
    const project = { ...problem("resource_not_found", 404), details: { resource_kind: "project" } };
    expect(describeUiError({ kind: "problem", problem: pairing }).messageKey).toBe(
      "errors.problem.resource_not_found.resourceKinds.device_authorization",
    );
    expect(describeUiError({ kind: "problem", problem: project }).messageKey).toBe(
      "errors.problem.resource_not_found.message",
    );
  });

  // Spec: J2-09, PK-4+5: a refusal's reason says what to do; a library's item names its library, the server's English folds behind Details.
  it("reads a refusal by its code and reason, before its kind of record", () => {
    const library = {
      ...problem("resource_not_found", 404),
      details: { resource_kind: "item", reason: "held_by_library", owning_project_id: "fictional-library" },
    };
    expect(describeUiError({ kind: "problem", problem: library })).toMatchObject({
      titleKey: "errors.problem.resource_not_found.reasons.held_by_library.title",
      messageKey: "errors.problem.resource_not_found.reasons.held_by_library.message",
      namedProject: "fictional-library",
      technicalDetail: "English detail",
    });
    const other = { ...problem("resource_not_found", 404), details: { resource_kind: "thread", reason: "unlisted" } };
    expect(describeUiError({ kind: "problem", problem: other })).toMatchObject({
      messageKey: "errors.problem.resource_not_found.resourceKinds.thread",
    });
    expect(describeUiError({ kind: "problem", problem: other })).not.toHaveProperty("namedProject");
  });

  // Spec: PK2-T1: a connector older than the tool needs gets the one remedy, an update on its PC; any other cause keeps the code's text.
  it("reads a connector that is too old as an update on its PC, and other runtime refusals by their code", () => {
    const outdated = {
      ...problem("tool_runtime_unavailable", 422),
      details: {
        reason: "connector_outdated",
        feature: "tool_model_provisioning/1",
        connector_id: "fictional-connector",
      },
    };
    expect(describeUiError({ kind: "problem", problem: outdated })).toMatchObject({
      titleKey: "errors.problem.tool_runtime_unavailable.reasons.connector_outdated.title",
      messageKey: "errors.problem.tool_runtime_unavailable.reasons.connector_outdated.message",
      namedPc: "fictional-connector",
    });
    const noRuntime = {
      ...problem("tool_runtime_unavailable", 422),
      detail: "This PC does not offer the tool's runtime.",
    };
    expect(describeUiError({ kind: "problem", problem: noRuntime })).toMatchObject({
      titleKey: "errors.problem.tool_runtime_unavailable.title",
      messageKey: "errors.problem.tool_runtime_unavailable.message",
    });
    expect(describeUiError({ kind: "problem", problem: noRuntime })).not.toHaveProperty("namedPc");
  });

  // Spec: #206, #214: a tool's setup names its real cause; "check the internet" only for a network failure.
  it("reads a tool's failed setup by its cause, and advises the internet connection only for a network failure", () => {
    const keysOf = (reason: string | undefined) => {
      const failed = { ...problem("tool_environment_failed", 502), details: reason === undefined ? {} : { reason } };
      return describeUiError({ kind: "problem", problem: failed });
    };
    expect(keysOf("network")).toMatchObject({
      titleKey: "errors.problem.tool_environment_failed.reasons.network.title",
      messageKey: "errors.problem.tool_environment_failed.reasons.network.message",
    });
    expect(keysOf("package_not_carried")).toMatchObject({
      messageKey: "errors.problem.tool_environment_failed.reasons.package_not_carried.message",
      technicalDetail: "English detail",
    });
    expect(keysOf("tool_pin")).toMatchObject({
      messageKey: "errors.problem.tool_environment_failed.message",
      technicalDetail: "English detail",
    });
    expect(keysOf(undefined)).toMatchObject({ messageKey: "errors.problem.tool_environment_failed.message" });
    const texts = englishErrors.problem.tool_environment_failed;
    expect(texts.reasons.network.message).toMatch(/internet/);
    expect([texts.message, texts.reasons.package_not_carried.message].join(" ")).not.toMatch(/internet/);
  });

  // Spec: R-3, rule.dmw-product-defaults: a merge asked on a version no check ran on starts its checks, so it reads as
  // checks running, or as their failure with the server's reason behind Details; never as a bare refusal.
  it("reads a merge on an unchecked version as its checks running, or as why they could not run", () => {
    const refusal = (details: Record<string, string>) =>
      describeUiError({ kind: "problem", problem: { ...problem("merge_blocked_unchecked", 409), details } });
    expect(refusal({ reason: "checks_running" })).toMatchObject({
      titleKey: "errors.problem.merge_blocked_unchecked.reasons.checks_running.title",
      messageKey: "errors.problem.merge_blocked_unchecked.reasons.checks_running.message",
    });
    expect(refusal({ reason: "checks_failed", check_failure: "dependency_unavailable" })).toMatchObject({
      titleKey: "errors.problem.merge_blocked_unchecked.reasons.checks_failed.title",
      messageKey: "errors.problem.merge_blocked_unchecked.reasons.checks_failed.message",
      technicalDetail: "English detail",
    });
    const texts = englishErrors.problem.merge_blocked_unchecked.reasons;
    expect(texts.checks_running.message).toMatch(/running now/);
    expect(texts.checks_failed.message).toMatch(/administrator/);
  });

  // Spec (live, 30 Nov): a service that did not answer in time, such as GitHub in a Cloud import's
  // check, reads as having taken too long, with the server's sentence naming it; others keep theirs.
  it("reads a dependency that did not answer in time as taking too long", () => {
    const slow = { ...problem("dependency_unavailable", 503), details: { provider: "GitHub", reason: "timeout" } };
    expect(describeUiError({ kind: "problem", problem: slow })).toMatchObject({
      titleKey: "errors.problem.dependency_unavailable.reasons.timeout.title",
      messageKey: "errors.problem.dependency_unavailable.reasons.timeout.message",
      technicalDetail: "English detail",
      retryable: true,
    });
    expect(describeUiError({ kind: "problem", problem: problem("dependency_unavailable", 503) }).messageKey).toBe(
      "errors.problem.dependency_unavailable.message",
    );
  });

  // Spec: SOT-01b: a turn ended because its host may no longer read the project says so; any other refusal keeps "your role".
  it("reads a turn ended by its host's lost access as that, and other refusals by their code", () => {
    const ended = { ...problem("permission_denied", 403), details: { reason: "project_access_ended" } };
    expect(describeUiError({ kind: "problem", problem: ended }).messageKey).toBe(
      "errors.problem.permission_denied.reasons.project_access_ended.message",
    );
    expect(describeUiError({ kind: "problem", problem: problem("permission_denied", 403) }).messageKey).toBe(
      "errors.problem.permission_denied.message",
    );
  });

  // Spec: IM-THREAD (30 Nov 11:29): a turn stopped by the LLM account's limit says so, not "the agent failed".
  it("reads an agent stopped by its account's limit as that, and other agent failures by their code", () => {
    const limited = { ...problem("agent_failed", 502), details: { reason: "usage_limit", limit: "weekly" } };
    expect(describeUiError({ kind: "problem", problem: limited })).toMatchObject({
      titleKey: "errors.problem.agent_failed.reasons.usage_limit.title",
    });
    const failed = { ...problem("agent_failed", 502), details: { reason: "error" } };
    expect(describeUiError({ kind: "problem", problem: failed }).titleKey).toBe("errors.problem.agent_failed.title");
  });

  // Spec: CN-11 and F133: a turn stopped at its time limit names that limit and what to do; an older record, without
  // the limit, keeps the general words.
  it("names the time limit a turn ran past, where its record has it", () => {
    const limited = { ...problem("turn_timed_out", 504), details: { timeout_seconds: 600 } };
    expect(describeUiError({ kind: "problem", problem: limited })).toMatchObject({
      messageKey: "errors.problem.turn_timed_out.messageWithLimit",
      messageValues: { seconds: 600 },
    });
    expect(describeUiError({ kind: "problem", problem: problem("turn_timed_out", 504) }).messageKey).toBe(
      "errors.problem.turn_timed_out.message",
    );
    // Spec: threads.md T-3b: a draft-writing step whose turn timed out without a clean checked draft says nothing was
    // handed in and what to do.
    // says a timed-out turn handed in no draft, where its record says so.
    {
      const nothing = { ...problem("turn_timed_out", 504), details: { timeout_seconds: 900, draft_handed_in: false } };
      expect(describeUiError({ kind: "problem", problem: nothing })).toMatchObject({
        messageKey: "errors.problem.turn_timed_out.messageWithoutDraft",
        messageValues: { seconds: 900 },
      });
    }
  });

  it("offers a retry when the server is unreachable, not when an address is wrong", () => {
    expect(describeUiError({ kind: "serverUnreachable" }).retryable).toBe(true);
    expect(describeUiError({ kind: "invalidAddress", address: "/x" }).retryable).toBe(false);
  });
});

// Spec: PRV-182 (A-B26): the description, not the notice, says whether an error is a fault of DMW to report: a
// crash, an answer the app cannot read, a server error (5xx); never a value a person corrects or a refusal. What is
// offered for a report is exactly what is logged as DMW's fault, so the two can't disagree.
describe("an error to report (PRV-182)", () => {
  const notFound = problem("resource_not_found", 404, "fictional-request");
  it.each<[string, UiError, boolean]>([
    [
      "a mistyped pairing code",
      { kind: "problem", problem: { ...notFound, details: { resource_kind: "device_authorization" } } },
      false,
    ],
    ["a refusal", { kind: "problem", problem: problem("permission_denied", 403, "fictional-request") }, false],
    ["a value to correct", { kind: "problem", problem: problem("invalid_value", 422, "fictional-request") }, false],
    ["a server error", { kind: "problem", problem: problem("internal_error", 500, "fictional-request") }, true],
    [
      "a provider that failed",
      { kind: "problem", problem: problem("provider_request_failed", 502, "fictional-request") },
      true,
    ],
    ["a crash in the web app", { kind: "unexpected", cause: new Error("fictional") }, true],
    ["an answer the app cannot read", { kind: "unexpectedResponse", status: 200, reason: "invalidJson" }, true],
    ["no answer at all", { kind: "serverUnreachable" }, false],
    ["a newer build", { kind: "appOutdated" }, false],
  ])("%s: reportable %s, and logged alike", (_case, error, reportable) => {
    const log = vi.spyOn(console, "error").mockImplementation(() => undefined);
    expect(describeUiError(error).reportable).toBe(reportable);
    reportUiError(error);
    expect(log.mock.calls.length > 0).toBe(reportable);
    log.mockRestore();
  });
});

// Spec: review of E3 round 3 (5): a Workflow saved as new under a held name is refused in the reader's language, naming the
// held Workflow from the refusal's details; the server's English sentence stays folded behind Details.
it("names the Workflow holding the name from the refusal's details, the English sentence folded", () => {
  const held = {
    ...problem("definition_invalid", 422),
    detail: "The name is held by own@1.",
    details: { rule: "workflow_name_held", name: "Straße lesen", workflow: "own@1" },
  };
  expect(describeUiError({ kind: "problem", problem: held })).toMatchObject({
    messageKey: "errors.problem.definition_invalid.reasons.workflow_name_held.message",
    messageValues: { name: "Straße lesen" },
  });
  expect(englishErrors.problem.definition_invalid.reasons.workflow_name_held.message).toContain("{{name}}");
});

// Spec: #227: an import from a repository that no connection or App installation grants is refused with one text, the
// repository named, on every import form: the Cloud import's refusal, a pinned modules' Run and the Cloud check's notice.
it("words an ungranted repository's refusal itself, naming the repository", () => {
  const refused = {
    ...problem("permission_denied", 403),
    details: { reason: "repository_not_granted", provider: "github", name: "other-org/letters" },
  };
  expect(describeUiError({ kind: "problem", problem: refused })).toMatchObject({
    messageKey: "errors.problem.permission_denied.reasons.repository_not_granted.message",
    messageValues: { name: "other-org/letters" },
  });
  expect(englishErrors.problem.permission_denied.reasons.repository_not_granted.message).toContain("{{name}}");
});

describe("a tool that failed (tool_failed, round-B release test)", () => {
  it("has its own wording and keeps the tool's own message, folded behind Details", () => {
    const description = describeUiError({
      kind: "problem",
      problem: { ...problem("tool_failed", 502), detail: "fictional_tool.py: line 12: KeyError 'regest'" },
    });
    expect(description.titleKey).toBe("errors.problem.tool_failed.title");
    expect(description.technicalDetail).toBe("fictional_tool.py: line 12: KeyError 'regest'");
    // Spec: #208: a tool stopped at its memory limit says so in the step, not only behind Details.
    // says a tool reached its memory limit, with the limit behind Details.
    {
      const detail = "The tool reached its memory limit of 8192 MB and was stopped.";
      const description = describeUiError({
        kind: "problem",
        problem: { ...problem("tool_failed", 502), detail, details: { reason: "memory_exhausted", exit_code: 71 } },
      });
      expect(description).toMatchObject({
        titleKey: "errors.problem.tool_failed.reasons.memory_exhausted.title",
        technicalDetail: detail,
      });
    }
  });
});

// Spec: Sol round 1 of package 15, P2-6: a batch item's or rebuild's recorded problem now shows through the shared
// notice, so its text must fit what happened there.
describe("problems batches and rebuilds record", () => {
  it("reads a rebuild whose Run was closed as that, not as a PC offline", () => {
    const closed = {
      ...problem("thread_not_live", 409),
      detail: "Its Run was closed.",
      details: { reason: "run_closed" },
    };
    expect(describeUiError({ kind: "problem", problem: closed }).titleKey).toBe(
      "errors.problem.thread_not_live.reasons.run_closed.title",
    );
    expect(describeUiError({ kind: "problem", problem: problem("thread_not_live", 409) }).titleKey).toBe(
      "errors.problem.thread_not_live.title",
    );
  });

  it("keeps the output a turn did not hand in, and words it for agent and tool turns alike", () => {
    const missing = { ...problem("output_missing", 422), detail: "The rebuild's turn gave no output 'register'." };
    expect(describeUiError({ kind: "problem", problem: missing }).technicalDetail).toContain("'register'");
    expect(englishErrors.problem.output_missing.message).not.toContain("agent");
  });

  it("words a withdrawn item, never the generic text with its code", () => {
    expect(describeUiError({ kind: "problem", problem: problem("item_withdrawn", 422) })).toMatchObject({
      titleKey: "errors.problem.item_withdrawn.title",
      technicalDetail: "English detail",
    });
  });
});

// Spec: #350 row 13 (NFR-5: a refusal says its own case): both refusals of a reading round state a `reason`, as
// `reading_rounds.py` builds them; a value refused without one is still read by its field.
describe("a refused value", () => {
  const refused = (details: Record<string, string | number>) =>
    describeUiError({ kind: "problem", problem: { ...problem("invalid_value", 422), details } });

  it.each([
    ["round_person_not_allowed", { annotator: "fictional-person" }],
    ["error_type_not_applicable", { error_type: "wrong_word" }],
    ["earlier_results_unavailable", {}],
    ["scope", { field: "scope" }],
    ["thread_settings_route", { field: "thread_settings.route" }],
  ])("says its own case: %s", (reason, facts) => {
    const stated = "field" in facts ? facts : { ...facts, reason };
    expect(refused(stated).messageKey).toBe(`errors.problem.invalid_value.reasons.${reason}.message`);
  });

  it("puts a stated reason before the field, and passes over one it has no text for", () => {
    expect(refused({ reason: "error_type_not_applicable", field: "scope" }).messageKey).toContain("not_applicable");
    expect(refused({ reason: "invalid_input", field: "scope" }).messageKey).toContain("reasons.scope");
  });

  // Spec: #345 row 1: the rule and its limit are worded as a definition's field checks are; where they do not say what
  // the value must be, the code's own text stands.
  it.each([
    [{ rule: "required" }, "Darf nicht leer sein."],
    [{ rule: "maximum_length", limit: 100 }, "Höchstens 100 Zeichen."],
    [{ rule: "minimum_length", limit: 12 }, "Mindestens 12 Zeichen."],
    [{ rule: "maximum_length" }, "Einer der Werte erfüllt die Regeln des Servers nicht."],
    [{ rule: "no_cycle" }, "Einer der Werte erfüllt die Regeln des Servers nicht."],
  ])("words the rule %j in the reader's language", (facts, words) => {
    const { messageKey, messageValues } = refused({ field: "display_name", ...facts });
    expect(i18n.getFixedT("de")(messageKey, messageValues)).toContain(words);
  });
});

describe("the catalogue against the server's codes (ratchet, rule ratchet-baselines)", () => {
  it("lists each code once: described, or waiting in the baseline, never both", () => {
    const described = new Set<string>(DESCRIBED_PROBLEM_CODES);
    expect(UNDESCRIBED_PROBLEM_CODES.filter((code) => described.has(code))).toEqual([]);
  });
});

// Spec: #339: a sign-in the session owner refused says why, naming only the tab's own account, in every language, and
// offers no retry: signing in again cannot help.
it.each(["en", "de"])("words a refused sign-in in %s, naming the tab's own account", (language) => {
  const t = i18n.getFixedT(language);
  const signedIn = describeUiError({ kind: "signInRefused", reason: "alreadySignedIn", email: "erika@example.org" });
  expect(t(signedIn.messageKey, signedIn.messageValues)).toContain("erika@example.org");
  const running = describeUiError({ kind: "signInRefused", reason: "signInRunning" });
  expect([signedIn.retryable, running.retryable]).toEqual([false, false]);
  for (const key of [signedIn.titleKey, signedIn.messageKey, running.titleKey, running.messageKey])
    expect(i18n.exists(key, { lng: language })).toBe(true);
});

// Spec: P-B, a refusal says why in words of its own, never as its code's general advice.
it.each([
  ["illegal_state_transition", "step_not_answerable", "This review can't be decided right now"],
  ["illegal_state_transition", "waits_for_its_review", "This result waits for its review"],
  ["thread_busy", "rebuild_running", "The rebuild is already running"],
  ["resource_already_exists", "recording_imported", "This recording was imported before"],
  ["invalid_value", "passages_unavailable", "Some passages are unavailable"],
] as const)("words %s for the reason %s", (code, reason, title) => {
  const refused = describeUiError({ kind: "problem", problem: { ...problem(code, 409), details: { reason } } });
  expect(refused.titleKey).toBe(`errors.problem.${code}.reasons.${reason}.title`);
  expect(i18n.getFixedT("en")(refused.titleKey)).toBe(title);
  expect(refused.unworded).toBeUndefined();
});
