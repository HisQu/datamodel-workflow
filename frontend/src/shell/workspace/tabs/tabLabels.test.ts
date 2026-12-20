import { beforeEach, describe, expect, it } from "vitest";
import i18n from "../../../i18n";
import { closedTabLabel, layoutString } from "./tabLabels";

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
