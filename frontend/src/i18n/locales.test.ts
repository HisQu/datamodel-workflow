import { describe, expect, it } from "vitest";
import type { AccountRole } from "../api/accountsApi";
import type { ImportMode } from "../api/content/corporaApi";
import type { ServerConnectionStatus } from "../connection/serverConnection";
import { DESCRIBED_PROBLEM_CODES, describeUiError } from "../errors/errorDescriptions";
import type { UiError } from "../errors/uiError";
import { SEGMENTATION_TEMPLATES } from "../features/sources/import/corpusImport";
import { APP_SECTIONS } from "../layout/appSections";
import { PLANNED_FEATURES } from "../milestones/plannedFeatures";
import de from "./locales/de/common.json";
import en from "./locales/en/common.json";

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
  unexpectedResponse: { kind: "unexpectedResponse", status: 502, reason: "notProblemDetails" },
  featureUnavailable: { kind: "featureUnavailable", feature: "passwordReset", schedule: "unscheduled" },
  invalidAddress: { kind: "invalidAddress", address: "/nowhere" },
  unexpected: { kind: "unexpected", cause: new Error("fictional") },
};

const ACCOUNT_ROLES: readonly AccountRole[] = ["administrator", "member"];
const IMPORT_MODES: readonly ImportMode[] = ["upsert", "replace_all"];

const CONNECTION_STATUSES: Record<ServerConnectionStatus, true> = {
  checking: true,
  connected: true,
  databaseUnavailable: true,
  unreachable: true,
  faulty: true,
};

function keysBuiltAtRunTime(): string[] {
  return [
    ...PLANNED_FEATURES.flatMap((feature) => [
      `milestones.features.${feature}.summary`,
      `milestones.features.${feature}.details`,
    ]),
    ...DESCRIBED_PROBLEM_CODES.flatMap((code) => [`errors.problem.${code}.title`, `errors.problem.${code}.message`]),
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
});
