// @vitest-environment happy-dom
// Spec: processes.md P-21: a translation naming a label the list has not is refused. So a label's German texts go
// with it when its key changes or it is removed; left behind, they blocked the save with a problem no field shows.
// The server's check is a double that applies that one rule (`label_lists.py`, tested in
// test_label_list_translations.py); the form, its check and the edit it saves are the real ones.
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import type { LabelListContent } from "../../../api/content/authoring/processContentDecoders";
import i18n from "../../../i18n";
import type { CommitBuilder } from "../../changeSets";
import { CHECK_DELAY_MILLISECONDS } from "../draft/useDefinitionCheck";
import LabelListForm from "./LabelListForm";

interface Saving {
  blockedBy: string | null;
  /** Why the server refuses the draft it checked last. */
  refusal: string | null;
  commits: (() => readonly CommitBuilder[]) | null;
}
const saving = vi.hoisted<Saving>(() => ({ blockedBy: null, refusal: null, commits: null }));
vi.mock("../draft/AddToChangeSet", () => ({
  default: (props: { blockedBy: string | null; commits: () => readonly CommitBuilder[] }) => {
    Object.assign(saving, props);
    return null;
  },
}));
vi.mock("../similar/SimilarItemsPanel", () => ({ default: () => null }));
vi.mock("../draft/DefinitionPanel", () => ({ default: () => null }));
vi.mock("../../../api/content/itemsApi", async (original) => ({
  ...(await original()),
  readItemShowing: () => Promise.resolve({ projectIds: ["project"], ownProjectId: "project" }),
}));
vi.mock("../../../api/content/authoring/processAuthoringApi", async (original) => ({
  ...(await original()),
  validateDefinition: (_project: string, content: LabelListContent) => {
    const keys = content.labels.map((label) => label.key);
    const named = Object.values(content.translations ?? {}).flatMap((translation) =>
      [translation.label_names, translation.label_descriptions, translation.label_guidelines].flatMap((texts) =>
        Object.keys(texts ?? {}),
      ),
    );
    const unknown = named.filter((key) => !keys.includes(key));
    saving.refusal = unknown.length === 0 ? null : `no label named ${unknown.join()}`;
    const problem = { path: "content.label_list", message: saving.refusal, check: null, limit: null, rule: null };
    return Promise.resolve({ problems: saving.refusal === null ? [] : [problem] });
  },
}));

const label = (key: string, name: string) => ({
  key,
  name,
  description: "",
  guidelines: "",
  examples: [],
  ontology_terms: [],
});
const LIST: LabelListContent = {
  kind: "label_list",
  name: "Fictional labels",
  description: "Of an invented register.",
  labels: [label("person", "Person"), label("place", "Place")],
  translations: {
    de: {
      name: "Erfundene Labels",
      description: "Eines erfundenen Registers.",
      label_names: { person: "Mensch", place: "Ort" },
      label_guidelines: { person: "Nur Namen." },
    },
  },
};
const ITEM = "0192f0e2-aaaa-7000-8000-000000000001";

let host: HTMLDivElement;
let root: Root;
beforeEach(async () => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  await i18n.changeLanguage("en");
  vi.useFakeTimers();
  host = document.createElement("div");
  document.body.append(host);
  root = createRoot(host);
  await open(LIST);
  // The untouched list can be saved, so what holds a save back below is the edit.
  await checked();
  expect(saving).toMatchObject({ refusal: null, blockedBy: null });
});
afterEach(async () => {
  await act(async () => {
    root.unmount();
    await Promise.resolve();
  });
  host.remove();
  vi.useRealTimers();
  vi.unstubAllGlobals();
});

async function open(content: LabelListContent): Promise<void> {
  const base = { reference: `${ITEM}@${"a".repeat(40)}`, itemId: ITEM, content };
  await act(async () => {
    root.render(createElement(LabelListForm, { key: JSON.stringify(content), projectId: "project", base }));
    await Promise.resolve();
  });
}
async function savedContent(): Promise<LabelListContent | null> {
  const [saved] = (await saving.commits?.()[0]?.(null)) ?? [];
  return saved?.operation === "replace" ? (saved.content as LabelListContent) : null;
}
/** The server's check of the draft as it stands is done and shown. */
async function checked(): Promise<void> {
  await act(async () => {
    await vi.advanceTimersByTimeAsync(CHECK_DELAY_MILLISECONDS);
  });
}
/** Writes `next` into the field that holds `value`. */
function typeOver(value: string, next: string): void {
  const field = [...host.querySelectorAll("input")].find((input) => input.value === value);
  Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value")?.set?.call(field, next);
  field?.dispatchEvent(new Event("input", { bubbles: true }));
}
function renameFirst(): void {
  typeOver("person", "individual");
}
function removeFirst(): void {
  [...host.querySelectorAll("button")].find((button) => button.textContent === "Remove label")?.click();
}

it.each([
  ["renamed", renameFirst, { individual: "Mensch", place: "Ort" }, { individual: "Nur Namen." }],
  ["removed", removeFirst, { place: "Ort" }, undefined],
] as const)("saves a list whose translated label was %s, its texts with it", async (_what, edit, names, guidelines) => {
  await act(async () => {
    edit();
    await Promise.resolve();
  });
  await checked();
  expect(saving).toMatchObject({ refusal: null, blockedBy: null });
  const content = await savedContent();
  expect(content?.translations?.["de"]?.label_names).toEqual(names);
  expect(content?.translations?.["de"]?.label_guidelines).toEqual(guidelines);
});

// Spec: ADR-0032 D8: saving keeps what the stored list holds and nobody changed, an empty member included.
it("keeps a translation's empty member while a text typed under it comes and goes around another edit", async () => {
  const german = { name: "Erfundene Labels", description: "Eines erfundenen Registers.", label_names: {} };
  const stored = { ...LIST, translations: { de: german } };
  await open(stored);
  // The first empty input is the first label's German name.
  for (const [value, next] of [
    ["", "Mensch"],
    ["Fictional labels", "Fictional register labels"],
    ["Mensch", ""],
  ] as const) {
    await act(async () => {
      typeOver(value, next);
      await Promise.resolve();
    });
  }
  await checked();
  expect(await savedContent()).toEqual({ ...stored, name: "Fictional register labels" });
});

// Spec: WD-1+3 D-9: a language that was started has both the list's name and its description, as every form asks.
it("holds the save back while a language the list was given lacks its name", async () => {
  await act(async () => {
    typeOver("Erfundene Labels", "");
    await Promise.resolve();
  });
  await checked();
  expect(saving).toMatchObject({ refusal: null, blockedBy: i18n.t("authoring.bilingual.blocked") });
  expect(host.querySelector('[role="alert"]')?.textContent).toContain("Deutsch");
});
