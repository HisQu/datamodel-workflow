// @vitest-environment happy-dom
import { act, createElement, type ReactNode } from "react";
import { createRoot } from "react-dom/client";
import { expect, it, vi } from "vitest";
import type { ServedStatement } from "../../../../vendor/regest-view";
import { AskInChatButton, CHAT_SELECTION_ITEM } from "../../../chatReferences";
import { RegestActionsContext, type RegestActions } from "../../../../vendor/regest-view/actions";
import { DetailLevelContext, type DetailLevel } from "../../../knowledgeData";
import PartStatements from "../../../../vendor/regest-view/view/PartStatements";

vi.mock("../../../../api/content/ontologyApi", async (original) => ({
  ...(await original()),
  listOntologyTerms: () => Promise.resolve({ terms: [] }),
}));
vi.mock("../../../../projects/projectContext", () => ({ useProjects: () => ({ selectedProjectId: "project" }) }));
vi.mock("../../../../shell/workspace", () => ({
  WorkspaceLink: ({ children }: { children: ReactNode }) => createElement("a", null, children),
}));

// A fictional person and their attestation, laid out with the attestation as evidence; no real person or term.
const MODEL = "http://fictional.example.invalid/factoids#";
const statement: ServedStatement = {
  number: 1,
  key: "r#1",
  note: "",
  subjects: [],
  rows: [],
  evidence: [],
  anchors: [],
  triples: [],
};
const ortwin = { iri: "<urn:fictional:ortwin>", name: "Ortwin Fabelmann", words: null, classes: [`${MODEL}Person`] };
const attestation = { iri: "<urn:fictional:att>", name: null, words: null, classes: [`${MODEL}Attestation`] };
const item = {
  shown: { key: "r#1", source: "r", modelCommit: "c", view: null, accepted: true, statement },
  layout: {
    said: [{ individual: ortwin, rows: [] }],
    evidence: [
      {
        individual: attestation,
        rows: [{ property: `${MODEL}attests`, values: [{ kind: "individual" as const, individual: ortwin }] }],
      },
    ],
  },
  absorbed: [],
};

it("opens the evidence without keeping the line, which a click elsewhere on it keeps", async () => {
  // Spec: PartStatements' contract: a click on the line keeps it, one on a term, an action or, now, the evidence's
  // fold inside it does only that (the brief, 4 Nov: the evidence on demand).
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  const onSelect = vi.fn();
  const container = document.createElement("div");
  const root = createRoot(container);
  try {
    await act(async () => {
      root.render(
        createElement(PartStatements, {
          items: [item],
          cards: new Map(),
          extra: undefined,
          numbers: new Map(),
          shape: null,
          focus: { highlighted: new Set<string>(), selected: new Set<string>(), onPoint: vi.fn(), onSelect },
        }),
      );
      await Promise.resolve();
    });
    await act(async () => {
      container.querySelector("summary")?.click();
      await Promise.resolve();
    });
    expect(onSelect).not.toHaveBeenCalled();
    await act(async () => {
      container.querySelector("p")?.click();
      await Promise.resolve();
    });
    expect(onSelect).toHaveBeenCalledExactlyOnceWith(["r#1"]);
  } finally {
    await act(async () => {
      root.unmount();
      await Promise.resolve();
    });
  }
});

it("puts a part's lines that are only evidence under one fold, after the lines that say something", async () => {
  // Spec: usability round 3 (4 Nov), P2: evidence-only lines at the end of each part, each its own line named by class
  // names, "attach each to its statement or drop it; never use class names as labels". They follow under one fold.
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  const evidenceOnly = {
    ...item,
    shown: { ...item.shown, key: "result#2" },
    layout: { said: [], evidence: item.layout.evidence },
  };
  const container = document.createElement("div");
  const root = createRoot(container);
  try {
    await act(async () => {
      root.render(
        createElement(PartStatements, {
          items: [evidenceOnly, item],
          cards: new Map(),
          extra: undefined,
          numbers: new Map(),
          shape: null,
          focus: { highlighted: new Set<string>(), selected: new Set<string>(), onPoint: vi.fn(), onSelect: vi.fn() },
        }),
      );
      await Promise.resolve();
    });
    const top = [...container.querySelectorAll(":scope > ul > li")];
    expect(top).toHaveLength(2);
    expect(top[0]?.hasAttribute("data-statements")).toBe(true);
    const fold = top[1]?.querySelector(":scope > details");
    expect(fold?.querySelectorAll("li[data-statements]")).toHaveLength(1);
    expect(fold?.querySelector("li[data-statements]")?.getAttribute("data-statements")).toContain("result#2");
  } finally {
    await act(async () => {
      root.unmount();
      await Promise.resolve();
    });
  }
});

it("keeps a line chosen from its words in view at every level, its fold open", async () => {
  // Spec: Sol review R11 (4 Nov), with R7 and O-1: a line chosen from its words stays in view; the essentials, which
  // leave the evidence fold out (document-view.md, "Start in Essentials"), keep it for that line, open.
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  const evidenceOnly = {
    ...item,
    shown: { ...item.shown, key: "result#2" },
    layout: { said: [], evidence: item.layout.evidence },
  };
  const container = document.createElement("div");
  const root = createRoot(container);
  const show = async (level: DetailLevel) => {
    await act(async () => {
      root.render(
        createElement(
          DetailLevelContext.Provider,
          { value: level },
          createElement(PartStatements, {
            items: [item, evidenceOnly],
            cards: new Map(),
            extra: undefined,
            numbers: new Map(),
            shape: null,
            focus: {
              highlighted: new Set<string>(),
              selected: new Set<string>(["result#2"]),
              onPoint: vi.fn(),
              onSelect: vi.fn(),
            },
          }),
        ),
      );
      await Promise.resolve();
    });
  };
  try {
    await show("details");
    expect(container.querySelector(":scope > ul > li > details")?.hasAttribute("open")).toBe(true);
    await show("essentials");
    expect(container.querySelector(":scope > ul > li > details")?.hasAttribute("open")).toBe(true);
    await show("details");
    expect(container.querySelector(":scope > ul > li > details")?.hasAttribute("open")).toBe(true);
  } finally {
    await act(async () => {
      root.unmount();
      await Promise.resolve();
    });
  }
});

it("keeps only statements in the column where the profile shapes cards; a line that only names an entity folds away", async () => {
  // Spec: usability round 4 (4 Nov), P2: "Keep only statements in the column. Put each date and archive reference on the
  // statement or text head it belongs to. Leave the entities to the end cards." Daniel's viewer lists statements only.
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  const claim = {
    ...item,
    shown: { ...item.shown, key: "r#9" },
    layout: {
      said: [
        {
          individual: ortwin,
          rows: [{ property: `${MODEL}petitions`, values: [{ kind: "text" as const, text: "for a benefice" }] }],
        },
      ],
      evidence: [],
    },
  };
  const shape = { content: new Set([`${MODEL}asserts`]), participation: null };
  const container = document.createElement("div");
  const root = createRoot(container);
  try {
    await act(async () => {
      root.render(
        createElement(PartStatements, {
          items: [item, claim],
          cards: new Map(),
          extra: undefined,
          numbers: new Map([["r#9", 1]]),
          shape,
          focus: { highlighted: new Set<string>(), selected: new Set<string>(), onPoint: vi.fn(), onSelect: vi.fn() },
        }),
      );
      await Promise.resolve();
    });
    const top = [...container.querySelectorAll(":scope > ul > li")];
    expect(top[0]?.getAttribute("data-statements")).toBe("r#9");
    expect(top[1]?.querySelector(":scope > details li[data-statements]")?.getAttribute("data-statements")).toBe("r#1");
  } finally {
    await act(async () => {
      root.unmount();
      await Promise.resolve();
    });
  }
});

it("offers a chosen statement's correction with the agent where a waiting result's talk is open, else asks in chat", async () => {
  // Spec: Johannes, 25 Nov 15:16 (N-A, "Yes!"): on a result waiting for acceptance the statement's action becomes "Mit dem
  // Agenten korrigieren" and goes to the review's talk, named by its words; elsewhere it stays "Im Chat fragen".
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  const attested = {
    ...item,
    shown: {
      ...item.shown,
      statement: { ...statement, evidence: [{ start: 0, end: 6, quote: "Ortwin", status: "placed" as const }] },
    },
  };
  const focus = {
    highlighted: new Set<string>(),
    selected: new Set<string>(["r#1"]),
    onPoint: vi.fn(),
    onSelect: vi.fn(),
  };
  const statements = createElement(PartStatements, {
    items: [attested],
    cards: new Map(),
    extra: undefined,
    numbers: new Map(),
    shape: null,
    focus,
  });
  const correct = vi.fn();
  // The page's actions, as DMW's container gives them (`TextWithStatements`): asking in chat, and correcting where a talk is open.
  const asking: RegestActions = {
    nameSegment: (path) => path,
    ask: {
      selectable: (_subject, card) => card,
      button: (subject) => createElement(AskInChatButton, { projectId: "project", subject }),
      selectionItem: CHAT_SELECTION_ITEM,
    },
  };
  const container = document.createElement("div");
  const root = createRoot(container);
  const buttons = () => [...container.querySelectorAll("button")].map((button) => button.textContent);
  try {
    await act(async () => {
      root.render(createElement(RegestActionsContext.Provider, { value: asking }, statements));
      await Promise.resolve();
    });
    expect(buttons()).toContain("chatReferences.ask");
    expect(buttons()).not.toContain("chatReferences.correct");

    await act(async () => {
      root.render(createElement(RegestActionsContext.Provider, { value: { ...asking, correct } }, statements));
      await Promise.resolve();
    });
    expect(buttons()).not.toContain("chatReferences.ask");
    const button = [...container.querySelectorAll("button")].find(
      (found) => found.textContent === "chatReferences.correct",
    );
    await act(async () => {
      button?.click();
      await Promise.resolve();
    });
    expect(correct).toHaveBeenCalledExactlyOnceWith("chatReferences.correctQuoted");
  } finally {
    await act(async () => {
      root.unmount();
      await Promise.resolve();
    });
  }
});
