// @vitest-environment happy-dom
// Spec: IM-RULES P-B ("Something unavailable says why, and where it can be done") and F133: where the server would
// refuse a version's publication to ResearchSpace (`export_release`), the release page says why before anyone asks,
// with the refusal's own code deciding the line; a version it would publish offers the button.
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { Decision } from "../../../api/access/decisions";
import type { DatasetVersionSummary } from "../../../api/knowledgeData/knowledgeDataDecoders";
import {
  readPublication,
  type ReleaseSummary,
  type ResearchSpaceProject,
} from "../../../api/knowledgeData/releaseDecoders";
import i18n from "../../../i18n";
import PublishToResearchSpace from "./PublishToResearchSpace";
import ResearchSpaceState from "./ResearchSpaceState";
import { publishRefusal, REFUSAL_TEXT, type PublishRefusal } from "./publishRefusal";

vi.mock("../../../api/knowledgeData/releasesApi", () => ({ publishToResearchSpace: () => Promise.resolve() }));
vi.mock("../../../shell/workspace", () => ({
  WorkspaceLink: ({ route, children }: { route: string; children: unknown }) =>
    createElement("a", { href: route }, children as string),
}));

const ALLOWED: Decision = { refusal: null, concern: null, remedy: null, projectId: "fictional-project" };
const VERSION: DatasetVersionSummary = {
  number: 1,
  iri: "https://example.invalid/v1",
  createdAt: "2026-12-20T10:00:00Z",
  createdBy: "fictional-user",
  members: 2,
  packageDigest: "sha256:fictional",
  packageQuads: 40,
  checksStatus: "pass",
  checkedAgainst: null,
};
const PUBLISHING: ResearchSpaceProject = { available: true, publishes: true, live: null };

/** The served facts that make the server refuse with each code, the line a reader then sees (written out, so two
 * swapped lines fail), and none for a version it publishes. */
const CASES: readonly (readonly [PublishRefusal | null, ResearchSpaceProject, DatasetVersionSummary, string])[] = [
  [
    "researchspace_not_configured",
    { ...PUBLISHING, available: false, publishes: false },
    VERSION,
    "This installation has no ResearchSpace. Download the release to load it elsewhere.",
  ],
  [
    "researchspace_not_enabled",
    { ...PUBLISHING, publishes: false },
    VERSION,
    "This project does not publish to ResearchSpace; its rules can switch it on.",
  ],
  [
    "dataset_version_unchecked",
    PUBLISHING,
    { ...VERSION, checksStatus: "fail" },
    "Only a version whose checks pass is published.",
  ],
  [
    "dataset_version_unchecked",
    PUBLISHING,
    { ...VERSION, checksStatus: null },
    "Only a version whose checks pass is published.",
  ],
  [null, PUBLISHING, VERSION, ""],
];
let host: HTMLDivElement;
let root: Root;

async function show(researchSpace: ResearchSpaceProject, version: DatasetVersionSummary, live = false) {
  const release: ReleaseSummary | null = live
    ? {
        datasetId: "fictional-series",
        title: "Fictional series",
        version,
        researchSpace: null,
        liveInResearchSpace: true,
      }
    : null;
  await act(async () => {
    root.render(
      createElement(PublishToResearchSpace, {
        datasetId: "fictional-series",
        version,
        researchSpace,
        release,
        publishing: ALLOWED,
        onPublished: () => undefined,
      }),
    );
    await Promise.resolve();
  });
}

const publishButton = () =>
  [...host.querySelectorAll("button")].find((button) => button.textContent === i18n.t("data.researchSpace.publish"));

beforeEach(async () => {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  await i18n.changeLanguage("en");
  host = document.createElement("div");
  document.body.append(host);
  root = createRoot(host);
});
afterEach(async () => {
  await act(async () => {
    root.unmount();
    await Promise.resolve();
  });
  host.remove();
});

describe("publishing a release version to ResearchSpace", () => {
  it.each(CASES)(
    "says %s's line in the button's place, or offers the button where the server publishes",
    async (code, space, version, line) => {
      expect(publishRefusal(space, version)).toBe(code);
      await show(space, version);
      if (code === null) {
        expect(publishButton()).toBeDefined();
        return;
      }
      expect(host.textContent).toContain(line);
      expect(publishButton()).toBeUndefined();
    },
  );

  it("gives every refusal code its own line, in English and German", () => {
    const keys = Object.values(REFUSAL_TEXT);
    expect(new Set(keys).size).toBe(keys.length);
    for (const language of ["en", "de"]) {
      for (const key of keys) expect(i18n.exists(key, { lng: language })).toBe(true);
    }
  });

  it("sends someone whose project does not publish to the project's rules, where it is switched on", async () => {
    await show({ ...PUBLISHING, publishes: false }, VERSION);
    const link = host.querySelector("a");
    expect(link?.textContent).toBe(i18n.t("data.researchSpace.openRules"));
    expect(link?.getAttribute("href")).toBe("/settings/rules");
  });

  it("offers nothing and gives no reason for a version that is live there already", async () => {
    await show(PUBLISHING, VERSION, true);
    expect(publishButton()).toBeUndefined();
    for (const key of Object.values(REFUSAL_TEXT)) expect(host.textContent).not.toContain(i18n.t(key));
  });
});

// Spec: #352 row 3: a failed publication says what happened and what to do in the reader's language, from the code and
// facts its record keeps, and never in the server's English.
it.each([
  ["researchspace_not_configured", "Diese Installation hat kein ResearchSpace."],
  ["researchspace_not_enabled", "seine Regeln können es einschalten"],
  ["researchspace_projects_conflict", "Seiten beider Projekte"],
  ["researchspace_configuration_failed", "technischen Details"],
  ["researchspace_unavailable", "Vielleicht startet es noch."],
  ["researchspace_interrupted", "Veröffentlichen Sie sie erneut."],
])("words a publication that failed with %s in German", async (code, words) => {
  await i18n.changeLanguage("de");
  const publication = readPublication({
    publication_id: "fictional-publication",
    dataset_id: "fictional-series",
    version: 1,
    state: "failed",
    requested_at: "2026-12-20T10:00:00Z",
    finished_at: "2026-12-20T10:01:00Z",
    problem: { code, detail: "English detail", details: { step: "compose" } },
  });
  act(() => {
    root.render(createElement(ResearchSpaceState, { publication, live: false, detailed: true }));
  });
  expect(host.querySelector("details")?.textContent).toContain("English detail");
  host.querySelector("details")?.remove();
  expect(host.textContent).toContain(words);
  expect(host.textContent).not.toContain("English detail");
});
