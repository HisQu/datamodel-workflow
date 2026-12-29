// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { MemoryRouter, Route, Routes } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { BARE_QUESTION } from "../../api/content/questionFixtures";
import i18n from "../../i18n";
import { readableJsonText } from "../../shared/formatting/readableJson";
import { withWorkspace } from "../../shell/workspace/workspaceTestFixture";
import ItemPage from "./ItemPage";

// A fictional Python tool, as the server serves it: the parsed definition and the stored file.
const reference = "0192f0d2-7b1e-7c4d-9b1a-3f5e6d7c8bb4@1111111111111111111111111111111111111111";
const code = [
  "# /// script",
  '# requires-python = "==3.13.*"',
  '# dependencies = ["dmw-fictional-converter==1.0.0"]',
  "#",
  "# [tool.uv]",
  '# exclude-newer = "2026-10-01T00:00:00Z"',
  "# ///",
  "from dmw_tool_sdk import read_request, write_result",
  "",
].join("\n");
const definition = {
  kind: "tool",
  name: "convert_fictional_register",
  description: "Convert a fictional register file into corpus documents.",
  runtime: "python",
  model_use: "none",
  inputs: { source: { accepts: ["workspace_file"], required: true, description: "The register file." } },
  parameters: { keep_layout: { type: "boolean", default: false, description: "Keep the register's line breaks." } },
  outputs: { corpus: { kind: "corpus_import" } },
  limits: { timeout_seconds: 600, memory_megabytes: 512, output_megabytes: 64 },
  code,
};
const storedFile = `# /// dmw-tool\n# name = "convert_fictional_register"\n# ///\n${code}`;

vi.mock("../../projects/projectContext", () => ({ useProjects: () => ({ selectedProjectId: named.project }) }));
vi.mock("../../api/content/itemsApi", () => ({
  getItemVersion: () =>
    Promise.resolve({
      reference,
      itemId: reference.split("@")[0],
      kind: "tool",
      name: definition.name,
      description: definition.description,
      text: readableJsonText(definition),
      textIsTurtle: false,
      definition,
      markdown: named.markdown,
      question: { ...BARE_QUESTION, example_answer: "The register of Sonstwo." },
      environment: {
        requires_python: "==3.13.*",
        dependencies: ["dmw-fictional-converter==1.0.0"],
        exclude_newer: "2026-10-01T00:00:00Z",
      },
      // The parts' texts as the server gives them in the page's language; the output has none.
      toolTexts: {
        inputs: { source: { label: "Register file", description: "The register file." } },
        settings: { keep_layout: { label: null, description: "Keep the register's line breaks." } },
        outputs: { corpus: { label: null, description: null } },
      },
      ...named.version,
    }),
  readItemFile: () => Promise.resolve(storedFile),
}));
// The viewer module B names for the version (#287): a tool's script, unless a test says otherwise.
const { named } = vi.hoisted(() => ({
  named: { viewer: "tool_script", project: "fictional-project", markdown: null as string | null, version: {} },
}));
vi.mock("../../api/content/typePresentations", async (original) => ({
  ...(await original()),
  getItemViewer: () => Promise.resolve(named.viewer),
}));
// The page's other parts read the server; they are not what this test is about.
vi.mock("./ItemLifecycleBadge", () => ({ default: () => null }));
vi.mock("./KindOfLine", () => ({ default: () => null }));
vi.mock("./home/ItemOrigin", () => ({ ItemOriginLine: () => null }));
vi.mock("./ProcessItemActions", () => ({ default: () => null }));
vi.mock("../discussion", () => ({ DiscussionPanel: () => null }));
vi.mock("./artifact/ArtifactDetails", () => ({ default: () => createElement("article") }));
vi.mock("./ItemVersions", () => ({
  default: ({ shown }: { shown: string }) => createElement("section", { "data-versions-of": shown }),
}));
// The code view: which language it shows, and what.
vi.mock("../../ui/content/source/monaco/MonacoSource", () => ({
  default: ({ language, value }: { language: string; value: string }) =>
    createElement("pre", { "data-testid": "code-view", "data-language": language }, value),
}));

let container: HTMLDivElement;
let root: Root;
beforeEach(async () => {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  await i18n.changeLanguage("en");
  container = document.createElement("div");
  document.body.append(container);
  root = createRoot(container);
  Object.assign(named, { viewer: "tool_script", project: "fictional-project", markdown: null, version: {} });
});
afterEach(async () => {
  await act(async () => {
    root.unmount();
    await Promise.resolve();
  });
  container.remove();
});

/** Opens the tool's page and waits until `shown` is on it: the code view unless a test names another part. */
async function openToolPage(shown = '[data-testid="code-view"]') {
  await act(async () => {
    const page = createElement(
      MemoryRouter,
      { initialEntries: [`/items/${reference}`] },
      createElement(
        Routes,
        null,
        createElement(Route, { path: "/items/:itemReference", element: createElement(ItemPage) }),
      ),
    );
    root.render(withWorkspace(page));
    await Promise.resolve();
  });
  await vi.waitFor(() => {
    expect(container.querySelector(shown)).not.toBeNull();
  });
}

describe("an item's page", () => {
  // Spec: #287 and the design note's viewer contract: the page renders the viewer module B names and chooses none.
  it("shows a version in the viewer module B names, whatever its kind", async () => {
    named.viewer = "stored_text";
    await openToolPage();
    const views = [...container.querySelectorAll<HTMLElement>('[data-testid="code-view"]')];
    expect(views.map((view) => view.dataset["language"])).toEqual(["json"]);
    expect(container.textContent).not.toContain(i18n.t("authoring.toolPage.takes"));
  });

  // Spec: C-B21: an item of any kind lists its versions on its page; an artifact's own viewer lists them once.
  it.each([
    ["stored_text", '[data-testid="code-view"]', 1],
    ["question", "dl", 1],
    ["artifact_content", "article", 0],
  ])("lists the versions beside the viewer %s", async (viewer, shown, lists) => {
    named.viewer = viewer;
    await openToolPage(shown);
    expect(container.querySelectorAll(`[data-versions-of="${reference}"]`)).toHaveLength(lists);
  });

  // Spec: C-B5 (its reading half) and P-F: a question's page reads as the question, its stored file one click away.
  it("shows a competency question in words, with its stored file in a closed fold", async () => {
    named.viewer = "question";
    await openToolPage("dl");
    expect(container.querySelector("dl")?.textContent).toContain("Example answerThe register of Sonstwo.");
    expect(container.querySelector("details")?.open).toBe(false);
  });

  // Spec: C-B6 and P-21: a label list's page reads as its labels in the words the server gives the reader, a label
  // without them in its own; examples and terms, which have no language, as stored. It showed the stored JSON.
  it("shows a label list as its labels in the reader's words, with its stored file in a closed fold", async () => {
    const term = "https://example.invalid/fictional#Person";
    const person = { key: "person", name: "Person", description: "Invented.", guidelines: "", examples: ["Ortwin"] };
    const place = { key: "place", name: "Place", description: "", guidelines: "", examples: [], ontology_terms: [] };
    const labels = [{ ...person, ontology_terms: [term] }, place];
    named.viewer = "label_list";
    named.version = {
      kind: "label_list",
      description: "Erfundene Labels.",
      definition: { kind: "label_list", name: "Fictional labels", description: "Invented labels.", labels },
      labelTexts: new Map([["person", { name: "Mensch", description: "Erfunden.", guidelines: "Nur *Namen*." }]]),
    };
    await openToolPage("h3");
    const shown = [...container.querySelectorAll("section")].map((part) => part.textContent);
    expect(shown.slice(0, 2)).toEqual([
      "MenschErfunden.GuidelinesNur Namen.ExamplesOrtwinOntology termsPerson",
      "Place",
    ]);
    expect(container.textContent).toContain("Erfundene Labels.");
    expect(container.querySelector(`[title="${term}"]`)?.textContent).toBe("Person");
    expect(container.querySelector("details")?.open).toBe(false);
  });

  // Spec: S2 review B3 (the orchestrator, 21 Dec): a named viewer that cannot show says so in its own frame; the page
  // never shows the stored text in its place as if it were the view, and keeps it one click away.
  it.each([
    { viewer: "markdown", markdown: null, project: "fictional-project", says: "authoring.item.cannotShow.noMarkdown" },
    { viewer: "markdown", markdown: "", project: "fictional-project", says: "authoring.item.cannotShow.noMarkdown" },
    { viewer: "markdown", markdown: "\n", project: "fictional-project", says: "authoring.item.cannotShow.noMarkdown" },
    {
      viewer: "markdown",
      markdown: "\u0085",
      project: "fictional-project",
      says: "authoring.item.cannotShow.noMarkdown",
    },
    { viewer: "artifact_content", markdown: null, project: null, says: "authoring.item.cannotShow.noProject" },
  ] as const)("says why $viewer cannot show the version (text $markdown, project $project)", async (shown) => {
    Object.assign(named, shown);
    await openToolPage("details");
    expect(container.textContent).toContain(i18n.t(shown.says));
    // The stored file, closed, holds the version's text.
    const fold = container.querySelector("details");
    expect(fold?.open).toBe(false);
    expect(fold?.querySelector("pre")?.textContent).toBe(readableJsonText(definition));
  });
});

describe("a skill's page", () => {
  // Spec: issue #350 row 1: whoever reads a long instruction text finds a word in it.
  it("finds words in the instructions it shows", async () => {
    Object.assign(named, { viewer: "markdown", markdown: "# Guide\n\nName the petitioner." });
    await openToolPage("[role=search]");
    const field = container.querySelector<HTMLInputElement>("[role=search] input");
    act(() => {
      Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value")?.set?.call(field, "petitioner");
      field?.dispatchEvent(new Event("input", { bubbles: true }));
    });
    expect(container.querySelector("[role=status]")?.textContent).toBe("1 of 1");
  });
});

describe("a tool's page", () => {
  it("shows the tool's code as code and its declaration in words, never its stored JSON", async () => {
    await openToolPage();
    const views = [...container.querySelectorAll<HTMLElement>('[data-testid="code-view"]')];
    expect(views.map((view) => [view.dataset["language"], view.textContent])).toEqual([["python", code]]);
    expect(container.textContent).not.toContain('"code":');
    expect(container.textContent).toContain(i18n.t("authoring.toolPage.takes"));
  });

  it("keeps the packages behind a closed fold that counts them (IM-RULES P-C)", async () => {
    await openToolPage();
    const fold = [...container.querySelectorAll("button")].find(
      (button) => button.textContent === i18n.t("authoring.toolPage.packages", { count: 1 }),
    );
    const section = fold?.closest("section");
    expect(section?.textContent).not.toContain("dmw-fictional-converter");
    await act(async () => {
      fold?.click();
      await Promise.resolve();
    });
    expect(section?.textContent).toContain("dmw-fictional-converter");
  });

  it("names each part by its label where it has one and explains it", async () => {
    await openToolPage();
    const titles = [...container.querySelectorAll("li .font-medium")].map((title) => title.textContent);
    expect(titles).toEqual(["Register file", "keep_layout", "corpus"]);
    expect(container.textContent).toContain("The register file.");
    expect(container.textContent).toContain("Keep the register's line breaks.");
  });

  it("says a yes-or-no setting's default in the page's language", async () => {
    await i18n.changeLanguage("de");
    await openToolPage();
    expect(container.textContent).toContain(i18n.t("authoring.toolPage.settingDefault", { value: "nein" }));
    expect(container.textContent).not.toContain("false");
  });

  it("keeps the stored file and the tool's reference inside a closed fold (P-F)", async () => {
    await openToolPage();
    const id = reference.split("@")[0] ?? reference;
    // What a person reads or hovers: text and tooltips; a link's address is not shown.
    const shows = () =>
      [...container.querySelectorAll("*")].flatMap((element) =>
        [...element.childNodes]
          .filter((node) => node.nodeType === Node.TEXT_NODE)
          .map((node) => node.textContent ?? "")
          .concat(element.getAttribute("title") ?? ""),
      );
    expect(shows().filter((text) => text.includes(id))).toEqual([]);
    const fold = [...container.querySelectorAll("button")].find(
      (button) => button.textContent === i18n.t("authoring.toolPage.storedFile"),
    );
    const section = fold?.closest("section");
    await act(async () => {
      fold?.click();
      await Promise.resolve();
    });
    await vi.waitFor(() => {
      expect(section?.textContent).toContain('# name = "convert_fictional_register"');
    });
    expect(section?.querySelector(`[aria-label="${i18n.t("common.copyReference.label")}"]`)).not.toBeNull();
  });
});
