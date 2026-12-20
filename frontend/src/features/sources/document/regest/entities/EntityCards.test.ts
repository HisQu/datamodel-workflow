// @vitest-environment happy-dom
import { act, createElement, type ReactNode } from "react";
import { createRoot } from "react-dom/client";
import { expect, it, vi } from "vitest";
import i18n from "../../../../../i18n";
import { DetailLevelContext } from "../../../../knowledgeData";
import EntityCards from "../../../../../vendor/regest-view/view/entities/EntityCards";
import { segmentDisplayName } from "../../../../../shared/formatting/segmentNames";
import { RegestActionsContext } from "../../../../../vendor/regest-view/actions";

vi.mock("../../../../../shell/workspace", () => ({
  WorkspaceLink: ({ children }: { children: ReactNode }) => createElement("a", null, children),
}));

// A fictional person with two mentions and two statements about them; no real person or term.
const MODEL = "http://fictional.example.invalid/factoids#";
const ortwin = { iri: "<urn:fictional:ortwin>", name: null, words: null, classes: [`${MODEL}Person`], lines: [] };
const card = {
  individual: ortwin,
  name: "Ortwin Fabelmann",
  mentions: [
    { key: "r#2", words: "Ortwin Fabelmann", segmentPath: "head", start: 0 },
    { key: "r#3", words: "d.", segmentPath: "subentry.1", start: 40 },
  ],
  statements: ["r#7", "r#9"],
  spans: [],
};
const labels = new Map([
  ["r#7", "#2 Provision"],
  ["r#9", "#1 incardinated in"],
]);

async function rendered(
  groups: Parameters<typeof EntityCards>[0]["groups"],
  focus: Parameters<typeof EntityCards>[0]["focus"],
) {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  const container = document.createElement("div");
  const root = createRoot(container);
  await act(async () => {
    const refOf = (key: string) => {
      const [number, ...kind] = labels.get(key)?.slice(1).split(" ") ?? [];
      return number === undefined ? undefined : { number: Number(number), kind: kind.join(" ") };
    };
    const links = {
      rows: () => [],
      labelOf: (key: string) => labels.get(key) ?? key,
      refOf,
      colourOf: () => undefined,
    };
    // Parts named as DMW names them (its container gives the view `useSegmentNamer`).
    root.render(
      createElement(
        RegestActionsContext.Provider,
        { value: { nameSegment: (path: string) => segmentDisplayName(path) } },
        createElement(EntityCards, {
          groups,
          labelOf: links.labelOf,
          links,
          classesAbove: () => new Set<string>(),
          focus,
          terms: { commit: null, cards: null },
        }),
      ),
    );
    await Promise.resolve();
  });
  return {
    container,
    unmount: () =>
      act(async () => {
        root.unmount();
        await Promise.resolve();
      }),
  };
}

it("follows a card's words and statements into the text: pointing previews, a click keeps", async () => {
  // Spec: Daniel's render_entity (each mention and statement links to its place, hovering highlights it); C-B7 AB-6
  // "follow a statement to its text"; the regest's focus contract (O-1): point previews, click keeps.
  const onPoint = vi.fn();
  const onSelect = vi.fn();
  const { container, unmount } = await rendered(
    [{ shape: { classes: [`${MODEL}Person`], title: [{ text: "Persons", language: "en" }] }, cards: [card] }],
    { highlighted: new Set<string>(), selected: new Set<string>(["r#9"]), onPoint, onSelect },
  );
  try {
    const buttons = [...container.querySelectorAll("button")];
    // Each mention shows its words and where they stand, even where they spell the card's name: a mention is the text's
    // evidence, not a repeat of the title (the orchestrator's review of 25 Nov, replacing usability round 5's P3, as
    // Daniel's page shows "Johannes Zadelman"); it leads into the text.
    expect(buttons.map((button) => button.textContent)).toEqual([
      "Ortwin Fabelmann Head",
      "d. Subentry 1",
      "#2 Provision",
      "#1 incardinated in",
    ]);
    await act(async () => {
      buttons[2]?.click();
      await Promise.resolve();
    });
    expect(onSelect).toHaveBeenCalledExactlyOnceWith(["r#7"]);
    await act(async () => {
      buttons[1]?.dispatchEvent(new MouseEvent("mouseover", { bubbles: true }));
      await Promise.resolve();
    });
    expect(onPoint).toHaveBeenLastCalledWith(["r#3"]);
    expect(buttons[3]?.getAttribute("aria-pressed")).toBe("true");
    // Every card names its kind, the class its group gathers it by, as its marks do (Daniel's `entity_kind` chip).
    expect(container.querySelector("h4")?.textContent).toBe("Persons");
    expect(container.querySelector("li > p .app-mark-chip")?.textContent).toBe("Person");
  } finally {
    await unmount();
  }
  // draws nothing for a document without entities.
  {
    // Spec: Daniel's render_entities returns "" without entities; IM-RULES: no empty frames.
    const { container, unmount } = await rendered([], {
      highlighted: new Set<string>(),
      selected: new Set<string>(),
      onPoint: vi.fn(),
      onSelect: vi.fn(),
    });
    try {
      expect(container.innerHTML).toBe("");
    } finally {
      await unmount();
    }
  }
});

it("names a related line without a number as plain words, not as a statement's chip", async () => {
  // Spec: usability round 5 (4 Nov), P3: "The chips 'attached to institution', 'located in' and 'in diocese' match no
  // card · … number those chips or make them plain text". Only numbered statements are chips, as in the text.
  const related = { ...card, statements: ["r#7", "r#11"] };
  const { container, unmount } = await rendered([{ shape: null, cards: [related] }], {
    highlighted: new Set<string>(),
    selected: new Set<string>(),
    onPoint: vi.fn(),
    onSelect: vi.fn(),
  });
  try {
    const buttons = [...container.querySelectorAll("button")];
    const numbered = buttons.find((button) => button.textContent === "#2 Provision");
    const relation = buttons.find((button) => button.textContent === "r#11");
    expect(numbered?.querySelector(".app-chip")?.textContent).toBe("Provision");
    expect(relation).toBeDefined();
    expect(relation?.querySelector(".app-chip")).toBeNull();
  } finally {
    await unmount();
  }
});

it("opens what the data says of an entity from its card's own more, as a statement card does", async () => {
  // Spec: the visual review of 25 Nov (VR13): Daniel's entity cards each have "mehr"; one mechanism for both card kinds.
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  await i18n.changeLanguage("en");
  const description = {
    individual: card.individual,
    rows: [{ property: `${MODEL}comment`, values: [{ kind: "text" as const, text: "Fictional note" }] }],
  };
  const container = document.createElement("div");
  const root = createRoot(container);
  try {
    await act(async () => {
      root.render(
        createElement(
          DetailLevelContext.Provider,
          { value: "essentials" },
          createElement(EntityCards, {
            groups: [{ shape: null, cards: [card] }],
            labelOf: (key: string) => key,
            classesAbove: () => new Set<string>(),
            focus: { highlighted: new Set<string>(), selected: new Set<string>(), onPoint: vi.fn(), onSelect: vi.fn() },
            terms: { commit: null, cards: null },
            describe: (iri: string) => (iri === card.individual.iri ? description : undefined),
          }),
        ),
      );
      await Promise.resolve();
    });
    expect(container.textContent).not.toContain("Fictional note");
    const more = container.querySelector<HTMLButtonElement>("li > p .app-more-button");
    await act(async () => {
      more?.click();
      await Promise.resolve();
    });
    expect(more?.getAttribute("aria-expanded")).toBe("true");
    expect(container.textContent).toContain("Fictional note");
  } finally {
    await act(async () => {
      root.unmount();
      await Promise.resolve();
    });
  }
});
