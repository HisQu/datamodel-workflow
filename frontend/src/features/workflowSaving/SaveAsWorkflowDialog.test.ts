// @vitest-environment happy-dom
// Spec: reviews.md R-8: module C names the entries a save takes and the inputs the saved process schema would ask for;
// the dialog lists the entries by the Run page's step names, says under a ticked one what is asked for while no other
// ticked one fills it, and sends only what is left picked, at the entry module C names. It asks once, when it opens.
// Doubles: the network (each answer as the server writes it) and navigation. Fictional data.
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { holdProcessTerms } from "../../api/content/processTermWords";
import { processTerm } from "../../api/content/processTerms";
import i18n from "../../i18n";
import SaveAsWorkflowDialog from "./SaveAsWorkflowDialog";

vi.mock("react-router", () => ({ useNavigate: () => () => undefined }));

const STEP = `step@${"a".repeat(40)}`;
const candidate = (entry: number, kind: string, more: object) => ({
  entry,
  kind,
  tool: false,
  step_key: null,
  step: null,
  preview: "",
  default_start: "on_request",
  open_inputs: [],
  ...more,
});
const OFFER = {
  saved_at: 9,
  candidates: [
    candidate(2, "reply_turn", { preview: "Name the abbey." }),
    candidate(4, "step_turn", { step_key: "annotate", step: STEP, default_start: "automatic" }),
    candidate(7, "human_step", {
      step_key: "review",
      step: "unknown",
      open_inputs: [
        { label: "Note", filled_by: 4 },
        { label: "Focus", filled_by: null },
      ],
    }),
  ],
};

let host: HTMLDivElement;
let root: Root;
const network = vi.fn<typeof fetch>();
const asksForTheOffer = (url: string | URL | Request) =>
  (url instanceof Request ? url.url : url.toString()).includes("/workflow-saves/");
beforeEach(async () => {
  await i18n.changeLanguage("en");
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  vi.stubGlobal("fetch", network);
  network.mockImplementation((url, init) => {
    if (init?.method === "POST")
      return Promise.resolve(Response.json({ change_set: { change_set: { change_set_id: "c" } } }, { status: 201 }));
    return Promise.resolve(Response.json(asksForTheOffer(url) ? OFFER : { version: "v", workflows: [] }));
  });
  host = document.createElement("div");
  document.body.append(host);
  root = createRoot(host);
});
afterEach(() => {
  act(() => {
    root.unmount();
  });
  host.remove();
  vi.unstubAllGlobals();
  vi.clearAllMocks();
});

async function settledAfter(action: () => void) {
  await act(async () => {
    action();
    await new Promise((resolve) => setTimeout(resolve, 0));
  });
}

async function opened() {
  const stepName = (key: string | null, step: string | null) => (step === STEP ? "Annotate the entry" : (key ?? ""));
  await settledAfter(() => {
    root.render(
      createElement(SaveAsWorkflowDialog, { projectId: "p", threadId: "t", stepName, onClose: () => undefined }),
    );
  });
  return [...document.body.querySelectorAll<HTMLInputElement>('input[type="checkbox"]')];
}
const rows = () => [...document.body.querySelectorAll("ol > li")];
const askedLines = () => rows().map((row) => row.querySelector("p")?.textContent ?? null);

it("lists the entries module C names and saves those left picked, at the entry it names", async () => {
  const boxes = await opened();
  expect(rows().map((row) => row.querySelector("span.flex-1")?.textContent)).toEqual([
    "entry 2 Name the abbey.",
    "entry 4 Annotate the entry",
    "entry 7 review",
  ]);

  const name = document.body.querySelector<HTMLInputElement>("input:not([type])");
  if (name === null) throw new Error("No name field");
  await settledAfter(() => {
    boxes[0]?.click();
    Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value")?.set?.call(name, "Fictional marking");
    name.dispatchEvent(new Event("input", { bubbles: true }));
  });
  const save = [...document.body.querySelectorAll("button")].find(
    (button) => button.textContent.trim() === "Propose the process schema",
  );
  await settledAfter(() => save?.click());

  const sent = network.mock.calls.filter(([, init]) => init?.method === "POST").map(([, init]) => init?.body);
  expect(sent).toEqual([
    '{"name":"Fictional marking","description":"Saved from a Run.","saved_at":9,' +
      '"steps":[{"entry":4,"key":null,"start":"automatic"},{"entry":7,"key":null,"start":"on_request"}]}',
  ]);
  expect(network.mock.calls.filter(([url]) => asksForTheOffer(url))).toHaveLength(1);
});

it.each([
  ["en", "Asked at the start: ", /uses each step's defaults and asks for inputs that are missing.*not copied.*kept/],
  ["de", "Beim Start abgefragt: ", /Standardwerte der Schritte.*fehlende Eingaben.*nicht kopiert.*erhalten/],
])("says what the Start will ask for as makers are ticked, in %s", async (language, asked, kept) => {
  await i18n.changeLanguage(language);
  const boxes = await opened();

  expect(askedLines()).toEqual([null, null, `${asked}Focus`]);
  await settledAfter(() => boxes[1]?.click());
  expect(askedLines()).toEqual([null, null, `${asked}Note, Focus`]);
  await settledAfter(() => boxes[2]?.click());
  expect(askedLines()).toEqual([null, null, null]);
  expect(document.body.textContent).toMatch(kept);
});

it.each([
  ["en", "Tool step"],
  ["de", "Werkzeugschritt"],
])("marks a tool's step as one, in %s", async (language, chip) => {
  await i18n.changeLanguage(language);
  // The word is the process ontology's, as the server serves it.
  const iri = processTerm("ToolStepDefinition");
  const labels = [
    { text: "tool step", language: "en" },
    { text: "Werkzeugschritt", language: "de" },
  ];
  const terms = [{ iri, labels, definitions: [] }];
  holdProcessTerms({ core: "fictional", terms, itemKinds: {}, stepKinds: { tool: iri }, stepKindAxes: {} });
  const step = candidate(3, "step_turn", { tool: true, step_key: "fuse", step: "unknown" });
  network.mockImplementation(() => Promise.resolve(Response.json({ saved_at: 9, candidates: [step] })));
  await opened();

  expect(rows().map((row) => row.textContent)).toEqual([expect.stringContaining(chip)]);
});

it("says why nothing can be saved when module C names no entry", async () => {
  network.mockImplementation(() => Promise.resolve(Response.json({ saved_at: 9, candidates: [] })));
  await opened();

  expect(rows()).toEqual([]);
  expect(document.body.textContent).toContain("This Run has no step or reply that can be saved yet.");
});
