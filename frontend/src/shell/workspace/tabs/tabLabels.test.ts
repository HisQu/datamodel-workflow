import { beforeEach, describe, expect, it } from "vitest";
import i18n from "../../../i18n";
import type { ProjectAnswer } from "../../../projects/projectBelief";
import { freshLayout, tabsOf, titled } from "./tabLayout";
import { closedTabLabel, layoutString, tabLabel } from "./tabLabels";

const NAMES: Readonly<Record<string, string>> = { "project-a": "Fictional project A" };
const projectName = (projectId: string) => NAMES[projectId] ?? null;

// Spec: the orchestrator's decision 5 of 19 Nov: a refused project's name shows in no chip, hover, title or
// chooser; the fix check's P2: nor in Recently closed, whose titles were saved while the project could be opened.
describe("Recently closed", () => {
  beforeEach(async () => {
    await i18n.changeLanguage("en");
  });

  it("names a closed tab by its saved title while its project can be opened, and only by its kind of page once it can't", () => {
    expect(
      closedTabLabel(
        { route: "/p/project-a/documents", name: "Documents of Fictional project A" },
        projectName,
        i18n.t,
      ),
    ).toBe("Documents of Fictional project A");
    const refused = closedTabLabel(
      { route: "/p/project-b/documents", name: "Documents of Fictional project B" },
      projectName,
      i18n.t,
    );
    expect(refused).not.toContain("Fictional project B");
    expect(refused).toBe(i18n.t("sections.sources"));
    // A page outside every project names no project.
    expect(closedTabLabel({ route: "/profile", name: "Fictional profile" }, projectName, i18n.t)).toBe(
      "Fictional profile",
    );
    // Sol r1 S2: a title saved before addresses named their project may name one the person can't open now.
    expect(
      closedTabLabel({ route: "/documents/doc-1@v1", name: "Fictional entry of project B" }, projectName, i18n.t),
    ).toBe(i18n.t("shell.tabs.page.document"));
    // Sol r2 S2: the old settings address names its project, and outside every project only to redirect.
    expect(
      closedTabLabel(
        { route: "/projects/project-b/settings", name: "Settings of Fictional project B" },
        projectName,
        i18n.t,
      ),
    ).not.toContain("Fictional project B");
    expect(
      closedTabLabel(
        { route: "/projects/project-a/settings", name: "Settings of Fictional project A" },
        projectName,
        i18n.t,
      ),
    ).toBe("Settings of Fictional project A");
  });
});

// Spec: visual review of 25 Nov (SHELL-R2-2): a section's thing never carries the title of the section's list while it loads.
describe("a tab whose page has not named itself", () => {
  beforeEach(async () => {
    await i18n.changeLanguage("en");
  });

  it("is named by the kind of thing it shows in a section, and a section's own page by the section", () => {
    expect(layoutString("/p/project-a/workflows/schema-1@v1", i18n.t)).toBe("Process schema");
    expect(layoutString("/p/project-a/workflows", i18n.t)).toBe("Process schemas");
    expect(layoutString("/p/project-a/documents/doc-1@v1", i18n.t)).toBe("Document");
    expect(layoutString("/p/project-a/threads/t-1", i18n.t)).toBe("Run");
  });
});

/** An open tab on `route` whose page titled it `title`. */
function openTab(route: string, title: string) {
  const model = freshLayout(route);
  const [tab] = tabsOf(model);
  const action = tab === undefined ? null : titled(tab, title);
  if (tab === undefined || action === null) throw new Error("no tab to title");
  model.doAction(action);
  return model.getNodeById(tab.getId());
}

const SUMMARY = { projectId: "project-b", name: "Fictional project B", installationOwned: false, basis: null };
const BELIEFS: readonly [string, ProjectAnswer | null][] = [
  ["no answer yet", null],
  ["believed open", { kind: "open", sentAt: 1, arrivedAfter: 1, summary: SUMMARY }],
  ["believed refused", { kind: "refused", arrivedAfter: 2, error: null }],
];

// Spec: GS-8 ("A refusal shows group and people names only to someone who may already read the project") and the
// lead's answer of 22 Dec: before the window has any answer about a tab's project the tab keeps its saved title; from
// the first answer on, only for a project believed open or a page outside every project.
describe("an open tab's name, by what the window believes about its project", () => {
  beforeEach(async () => {
    await i18n.changeLanguage("en");
  });

  it.each(BELIEFS)("%s", (_, answer) => {
    const believed = (projectId: string) => (projectId === "project-b" ? answer : null);
    const label = (route: string, title: string) => tabLabel(openTab(route, title), believed, i18n.t);
    const named = answer?.kind !== "refused";
    expect(label("/p/project-b/documents", "Documents of Fictional project B")).toBe(
      named ? "Documents of Fictional project B" : i18n.t("sections.sources"),
    );
    // The old settings address names its project too.
    expect(label("/projects/project-b/settings", "Settings of Fictional project B")).toBe(
      named ? "Settings of Fictional project B" : i18n.t("projects.title"),
    );
    // A page outside every project names none; an address from before Q-37 may name any, so it shows its kind.
    expect(label("/profile", "Fictional profile")).toBe("Fictional profile");
    expect(label("/documents/doc-1@v1", "Fictional entry of project B")).toBe(i18n.t("shell.tabs.page.document"));
  });

  it("names a tab without a place by the app alone", () => {
    expect(tabLabel(undefined, () => null, i18n.t)).toBe(i18n.t("app.title"));
  });
});
