// @vitest-environment happy-dom
import { act, createElement, type ReactNode } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { listContentVersions } from "../../../api/content/workflowsApi";
import type { ModellingIssue } from "../../../api/content/workItemsApi";
import i18n from "../../../i18n";
import { appPaths, placeAddress } from "../../../shared/routing/appPaths";
import { ItemNameContext, type ItemNameCache } from "../../items";
import IssueFields from "./IssueFields";

// Fictional references only. This project lists OWN_VERSION; OTHER_VERSION is another project's.
const THREAD = "01a24e00-0000-7000-8000-00000000a0a1";
const OWN_VERSION = `01a24e00-0000-7000-8000-0000000c0de1@${"a".repeat(40)}`;
const OTHER_VERSION = `01a24e00-0000-7000-8000-0000000c0de2@${"b".repeat(40)}`;

vi.mock("../../../projects/projectContext", () => ({
  useProjects: () => ({ selectedProjectId: "fictional-project" }),
}));
vi.mock("../../../api/content/workflowsApi", () => ({ listContentVersions: vi.fn() }));
vi.mock("../../../shell/workspace", () => ({
  WorkspaceLink: ({ children, route }: { children: ReactNode; route: string }) =>
    createElement("a", { href: route }, children),
}));
vi.mock("../../../api/content/versionsApi", () => ({ getVersionLabels: () => Promise.resolve([]) }));

const names = { nameOf: () => Promise.resolve(null) } as unknown as ItemNameCache;
let container: HTMLDivElement;
let root: Root;
beforeEach(async () => {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  await i18n.changeLanguage("en");
  vi.mocked(listContentVersions).mockImplementation((_project, _signal, commit) =>
    Promise.resolve(
      commit !== undefined && OWN_VERSION.endsWith(`@${commit}`)
        ? ([
            { reference: OWN_VERSION, commit, committedAt: "2026-10-19T12:00:00Z", message: "Internal subject" },
          ] as never)
        : [],
    ),
  );
  container = document.createElement("div");
  document.body.append(container);
  root = createRoot(container);
});
afterEach(async () => {
  await act(async () => {
    root.unmount();
    await Promise.resolve();
  });
  container.remove();
});

async function render(issue: ModellingIssue, editing?: { resolvable: boolean }) {
  const fields = createElement(IssueFields, {
    issue,
    ...(editing === undefined ? {} : { resolvable: editing.resolvable, onChange: vi.fn() }),
  });
  await act(async () => {
    root.render(createElement(ItemNameContext.Provider, { value: names }, fields));
    await Promise.resolve();
  });
  await act(async () => {
    await Promise.resolve();
    await Promise.resolve();
  });
}

const issue: ModellingIssue = {
  problem: "No role for a fictional witness.",
  occurrences: [{ statement: `${THREAD}#4/statements/2`, quote: "Ortwin" }],
  cqs: [],
};

describe("a data model issue's view (J-XD1 A)", () => {
  it("opens an occurrence in the Run entry whose statement it cites", async () => {
    // Spec: round 3 R1-02 (reopening): a statement captured from a Run entry's output reopens that entry.
    await render(issue);
    const run = [...container.querySelectorAll("a")].find(
      (link) => link.textContent === i18n.t("authoring.artifact.issue.inItsRun"),
    );
    expect(run?.getAttribute("href")).toBe(appPaths.extraction(THREAD, 4));
  });

  it("links this project's content version by its name and leaves another project's reference unlinked", async () => {
    // Spec: round 3 R1-08 and its new P2: evidence opens only where it belongs; a reference this project does not
    // know is shown as it is, never opened under this project.
    await render({
      ...issue,
      resolution: { reason: "Modelled as the witness role.", evidence: [OWN_VERSION, OTHER_VERSION] },
    });
    // This project's version opens its overview there (the version-label owner's link).
    const overview = placeAddress("fictional-project", appPaths.ontologyVersionOverview("a".repeat(40)));
    await vi.waitFor(() => {
      expect(container.querySelector(`li a[href="${overview}"]`)).not.toBeNull();
    });
    const other = [...container.querySelectorAll("li")].find((line) => line.textContent === OTHER_VERSION);
    expect(other?.querySelector("a")).toBeNull();
  });
});

describe("a data model issue's form (J-XD1 A)", () => {
  it("asks for no resolution when the issue is first reported", async () => {
    // Spec: round 3 image check: a gap is reported, not resolved, from the statement it was seen in.
    await render(issue, { resolvable: false });
    expect(container.textContent).not.toContain(i18n.t("authoring.artifact.issue.resolution"));
  });

  it("says at the field that a resolution with a blank reason needs one", async () => {
    // Spec: round 3 R1-06: the reason is required by the server; the form says so where it is typed.
    await render({ ...issue, resolution: { reason: " ", evidence: [OWN_VERSION] } }, { resolvable: true });
    expect(container.textContent).toContain(i18n.t("authoring.artifact.issue.reasonMissing"));
    expect(container.textContent).not.toContain(i18n.t("authoring.artifact.issue.evidenceMissing"));
  });
});
