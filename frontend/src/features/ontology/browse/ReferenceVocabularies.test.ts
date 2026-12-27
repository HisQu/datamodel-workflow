// @vitest-environment happy-dom
// Spec: IM-DATA-MODEL, 26 Nov (C-B12): on the Data model page one can look up the reference ontologies the project
// refers to. checks.md TA-1, TA-2: they are bound, never imported, and one that cannot be read is a vocabulary with a
// problem, never none. Fictional data only.
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import i18n from "../../../i18n";
import { withWorkspace } from "../../../shell/workspace/workspaceTestFixture";
import ReferenceVocabularies from "./ReferenceVocabularies";

const COMMIT = "a".repeat(40);
const TAXONOMY = { name: "Fictional taxonomy", version: "taxonomy@1", terms: 5, triples: 21, problem: null };
const BROKEN = { name: "Fictional thesaurus", version: null, terms: 0, triples: 0, problem: "no turtle block" };

const fetched = vi.fn<(url: string) => Response>();
let container: HTMLDivElement;
let root: Root;

beforeEach(() => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  vi.stubGlobal("fetch", (input: RequestInfo | URL) =>
    Promise.resolve(fetched(input instanceof Request ? input.url : input.toString())),
  );
  container = document.createElement("div");
  document.body.append(container);
  root = createRoot(container);
});
afterEach(() => {
  act(() => {
    root.unmount();
  });
  container.remove();
  vi.unstubAllGlobals();
  fetched.mockReset();
});

async function shown(language: "en" | "de", answer: () => Response): Promise<void> {
  await i18n.changeLanguage(language);
  fetched.mockImplementation(answer);
  const group = createElement(ReferenceVocabularies, { projectId: "harbours", commit: COMMIT });
  act(() => {
    root.render(withWorkspace(createElement(MemoryRouter, null, group)));
  });
  await vi.waitFor(() => {
    expect(fetched).toHaveBeenCalled();
  });
  await act(async () => {
    await new Promise((resolve) => setTimeout(resolve, 0));
  });
}

const served = (vocabularies: readonly unknown[]) => () =>
  Response.json({ content_version: `harbours@${COMMIT}`, vocabularies });

it.each([
  ["en", "Reference vocabularies", "Fictional taxonomy · 5 terms", "Fictional thesaurus: can't be read"],
  ["de", "Referenzvokabulare", "Fictional taxonomy · 5 Begriffe", "Fictional thesaurus: nicht lesbar"],
] as const)(
  "lists what the project binds at the version shown, and says which it cannot read and why (%s)",
  async (language, title, readable, unreadable) => {
    await shown(language, served([TAXONOMY, BROKEN]));

    expect(container.querySelector("section")?.getAttribute("aria-label")).toBe(title);
    const links = [...container.querySelectorAll("a")];
    expect(links.map((link) => link.textContent)).toEqual([readable]);
    expect(decodeURIComponent(links[0]?.getAttribute("href") ?? "")).toContain("/items/taxonomy@1");
    expect(container.textContent).toContain(unreadable);
    expect(container.textContent).toContain("no turtle block");
    expect(fetched.mock.calls[0]?.[0]).toContain(`/reference-vocabularies?version=${COMMIT}`);
  },
);

it("keeps two entries that name one artifact apart", async () => {
  const errors = vi.spyOn(console, "error").mockImplementation(() => undefined);
  await shown("en", served([TAXONOMY, { ...TAXONOMY, name: "The same, for offices" }]));

  expect(container.querySelectorAll("a")).toHaveLength(2);
  expect(errors).not.toHaveBeenCalled();
  errors.mockRestore();
});

it("names the list in the reader's language where the list itself cannot be read", async () => {
  await shown("de", served([{ ...BROKEN, name: "reference_vocabularies" }]));

  expect(container.textContent).toContain("Referenzvokabulare: nicht lesbar");
  expect(container.textContent).not.toContain("reference_vocabularies");
});

it("shows nothing in a project that binds none", async () => {
  await shown("en", served([]));

  expect(container.textContent).toBe("");
});

it("says that the list could not be read, never that there is none", async () => {
  await shown("en", () => Response.json({ code: "internal_error", status: 500 }, { status: 500 }));

  expect(container.textContent).toContain("Reference vocabularies");
  expect(container.textContent).toContain("The server ran into an error");
  fetched.mockImplementation(served([TAXONOMY]));
  await act(async () => {
    container.querySelector("button")?.click();
    await new Promise((resolve) => setTimeout(resolve, 0));
  });
  expect(container.querySelector("a")?.textContent).toBe("Fictional taxonomy · 5 terms");
});
