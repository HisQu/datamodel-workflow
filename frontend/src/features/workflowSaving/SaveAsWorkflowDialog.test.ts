// @vitest-environment happy-dom
// Spec: reviews.md R-8: module C names the entries a save takes and the inputs the saved process schema would ask for;
// the dialog lists the entries by the Run page's step names, says under a ticked one what is asked for while no other
// ticked one fills it, and sends only what is left picked, at the entry module C names. It asks once, when it opens.
// A short plain value a picked step was given has a box, clear at first; a tick sends its input's name (PRV-198).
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
  given: [],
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
        { name: "note", label: "Note", filled_by: 4 },
        { name: "focus", label: "Focus", filled_by: null },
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
/** Names the schema, proposes it, and gives the body of each save sent. */
async function proposed() {
  const name = document.body.querySelector<HTMLInputElement>("input:not([type])");
  if (name === null) throw new Error("No name field");
  await settledAfter(() => {
    Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value")?.set?.call(name, "Fictional marking");
    name.dispatchEvent(new Event("input", { bubbles: true }));
  });
  const save = [...document.body.querySelectorAll<HTMLButtonElement>(".app-modal-footer button")].at(-1);
  await settledAfter(() => save?.click());
  return network.mock.calls.filter(([, init]) => init?.method === "POST").map(([, init]) => init?.body);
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

  await settledAfter(() => boxes[0]?.click());
  expect(await proposed()).toEqual([
    '{"name":"Fictional marking","description":"Saved from a Run.","saved_at":9,' +
      '"steps":[{"entry":4,"key":null,"start":"automatic","keep":[]},' +
      '{"entry":7,"key":null,"start":"on_request","keep":[]}]}',
  ]);
  expect(network.mock.calls.filter(([url]) => asksForTheOffer(url))).toHaveLength(1);
});

it.each([
  ["en", "Asked at the start: "],
  ["de", "Beim Start abgefragt: "],
])("says what the Start will ask for as makers are ticked, in %s", async (language, asked) => {
  await i18n.changeLanguage(language);
  const boxes = await opened();

  expect(askedLines()).toEqual([null, null, `${asked}Focus`]);
  await settledAfter(() => boxes[1]?.click());
  expect(askedLines()).toEqual([null, null, `${asked}Note, Focus`]);
  await settledAfter(() => boxes[2]?.click());
  expect(askedLines()).toEqual([null, null, null]);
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

const gave = (name: string, label: string, value: string | null, kind = "text") => ({ name, label, value, kind });
const REMARK = { name: "remark", label: "Remark", filled_by: null };
const weighing = (entry: number, ...given: object[]) =>
  candidate(entry, "step_turn", { tool: true, step_key: "weigh", step: "unknown", open_inputs: [REMARK], given });
const GAVE = [
  weighing(
    3,
    gave("remark", "Remark", "The first"),
    gave("strict", "Strict", "false", "yes_no"),
    gave("limit", "Limit", "0"),
    gave("scale", "Scale", "very_coarse", "choice"),
    gave("aside", "Aside", null),
  ),
  weighing(5, gave("remark", "Remark", "The second")),
  candidate(8, "reply_turn", { preview: "Name the abbey." }),
];
/** The boxes under the row of the candidate at `place`: each one's name, its description, and whether it is ticked. */
const offered = (place: number) =>
  [...(rows()[place]?.querySelectorAll<HTMLInputElement>("fieldset input") ?? [])].map((box) => [
    box.closest("label")?.textContent,
    document.getElementById(box.getAttribute("aria-describedby") ?? "")?.textContent,
    box.checked,
  ]);

it.each([
  ["en", "Keep as defaults (entry 3)", "No", "Cannot be kept: Aside", "Asked at the start: Remark"],
  [
    "de",
    "Als Standardwerte übernehmen (Eintrag 3)",
    "Nein",
    "Nicht übernehmbar: Aside",
    "Beim Start abgefragt: Remark",
  ],
])("offers each value whole, clear at first, and names what can't be kept, in %s", async (language, ...words) => {
  const [legend, no, lost, asked] = words;
  await i18n.changeLanguage(language);
  network.mockImplementation(() => Promise.resolve(Response.json({ saved_at: 9, candidates: GAVE })));
  await opened();

  expect(offered(0)).toEqual([
    ["Remark", "The first", false],
    ["Strict", no, false],
    ["Limit", "0", false],
    ["Scale", "very coarse", false],
  ]);
  expect(rows()[0]?.querySelector("legend")?.textContent).toBe(legend);
  expect([...(rows()[0]?.querySelectorAll("p") ?? [])].map((line) => line.textContent)).toEqual([lost, asked]);
});

it("sends the names ticked under each picked step, and brings them back with it", async () => {
  network.mockImplementation((_, init) =>
    Promise.resolve(
      Response.json(
        init?.method === "POST"
          ? { change_set: { change_set: { change_set_id: "c" } } }
          : { saved_at: 9, candidates: GAVE, version: "v", workflows: [] },
      ),
    ),
  );
  await opened();
  const [first, second] = rows();
  const tick = (row: Element | undefined, place: number) =>
    settledAfter(() => row?.querySelectorAll<HTMLInputElement>("input[type=checkbox]")[place]?.click());

  await tick(second, 1);
  expect(askedLines()).toEqual(["Cannot be kept: Aside", null, null]);
  expect([offered(0)[0]?.[2], offered(1)[0]?.[2]]).toEqual([false, true]);
  await tick(first, 3);
  await tick(first, 2);
  await tick(first, 0);
  expect(offered(0)).toEqual([]);
  await tick(first, 0);
  await tick(first, 2);
  expect(offered(0).map(([, , ticked]) => ticked)).toEqual([false, false, true, false]);

  expect(await proposed()).toEqual([
    '{"name":"Fictional marking","description":"Saved from a Run.","saved_at":9,' +
      '"steps":[{"entry":3,"key":null,"start":"on_request","keep":["limit"]},' +
      '{"entry":5,"key":null,"start":"on_request","keep":["remark"]},' +
      '{"entry":8,"key":null,"start":"on_request","keep":[]}]}',
  ]);
});

it.each([
  ["en", "the defaults you tick", "the full messages behind selected replies", "even if the proposal is scrapped"],
  [
    "de",
    "die angekreuzten Standardwerte",
    "die vollständigen Nachrichten zu gewählten Antworten",
    "auch wenn der Vorschlag verworfen wird",
  ],
])("says who will read what is picked, and nothing where nothing is, in %s", async (language, ...words) => {
  await i18n.changeLanguage(language);
  network.mockImplementation(() => Promise.resolve(Response.json({ saved_at: 9, candidates: GAVE })));
  await opened();
  const said = () => {
    const text = document.querySelector(".app-modal-subtitle")?.textContent ?? "";
    return words.map((part) => text.includes(part));
  };
  const toggle = (place: number) =>
    settledAfter(() => rows()[place]?.querySelector<HTMLInputElement>("input[type=checkbox]")?.click());

  expect(said()).toEqual([true, true, true]);
  await toggle(2);
  expect(said()).toEqual([true, false, true]);
  await toggle(0);
  await toggle(1);
  expect(document.querySelector(".app-modal-subtitle")).toBeNull();
  await toggle(2);
  expect(said()).toEqual([false, true, true]);
});
