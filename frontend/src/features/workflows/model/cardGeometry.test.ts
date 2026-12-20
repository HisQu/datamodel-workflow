import { describe, expect, it } from "vitest";
import { CARD, cardGeometry, type CardWords } from "./cardGeometry";
import { ANNOTATE_AND_MODEL, fixtureCatalogue, fixtureWorkflow } from "./processFixtures";
import { workflowGraph, type GraphNode } from "./workflowGraph";

const graph = workflowGraph(fixtureWorkflow(ANNOTATE_AND_MODEL), fixtureCatalogue(), new Set());

function node(id: string): GraphNode {
  const found = graph.nodes.find((candidate) => candidate.id === id);
  if (found === undefined) {
    throw new Error(`no node ${id}`);
  }
  return found;
}

function words(card: GraphNode, header: number, chips: number[], names: Record<string, number> = {}): CardWords {
  return {
    header,
    chips,
    chevron: true,
    ports: new Map(card.ports.map((port) => [port.id, names[port.id] ?? port.name.length])),
  };
}

describe("cardGeometry's outputs in the vertical layout", () => {
  // Johannes, 5 Nov 06:32: "The text that was easier to place and read at the inputs, why it got removed?"; his choice at 07:26:
  // the readable output name rows inside the card come back, the dots stay on the bottom edge. Sub-schema cards name no inputs, so
  // a wired output's name must stay on its own card.
  it("names every output of a pipeline card in a row inside it, wired or not, its dot on the bottom edge; horizontal as it was", () => {
    const cards = graph.nodes.filter((candidate) => candidate.band === "main");
    const outputs = cards.flatMap((card) =>
      card.ports.filter((port) => port.direction === "output" && port.side === "right"),
    );
    expect(outputs.some((port) => port.connected)).toBe(true);
    expect(
      cards.some(
        (card) => card.kind !== "step" && card.ports.some((port) => port.direction === "output" && port.connected),
      ),
    ).toBe(true);
    for (const card of cards) {
      const vertical = cardGeometry(card, { density: "standard", open: false, orientation: "vertical" });
      const horizontal = cardGeometry(card, { density: "standard", open: false });
      const own = card.ports
        .filter((port) => port.direction === "output" && port.side === "right")
        .map((port) => port.id);
      expect(vertical.right.map((row) => row.port.id)).toEqual(own);
      expect(vertical.right.map(({ port, y, width }) => ({ port, y, width }))).toEqual(horizontal.right);
      for (const row of vertical.right) {
        expect(vertical.anchors.get(row.port.id)?.y, `${row.port.id}'s dot is on the bottom edge`).toBe(
          vertical.height,
        );
      }
      expect(horizontal.right.every((row) => row.dot === undefined)).toBe(true);
    }
  });
});

describe("cardGeometry's words", () => {
  it("widens a card so that its kind and chips are not cut, and its anchors move with its edge", () => {
    const assess = node("assess");
    // "6 Agent step" with an "On request" chip and the chevron.
    const geometry = cardGeometry(assess, { density: "standard", open: false, words: words(assess, 12, [10]) });
    const { characterWidth, chipCharacterWidth, chip, chevron } = CARD.words;
    expect(geometry.width).toBeGreaterThan(CARD.mainWidth);
    expect(geometry.width).toBeGreaterThanOrEqual(
      2 * CARD.paddingX + 12 * characterWidth + 10 * chipCharacterWidth + chip + chevron - 1,
    );
    for (const row of geometry.right) {
      expect(geometry.anchors.get(row.port.id)?.x).toBe(geometry.width);
    }
    // keeps the base width when the words fit.
    {
      const review = node("review_annotations");
      expect(cardGeometry(review, { density: "standard", open: false, words: words(review, 13, []) }).width).toBe(
        CARD.mainWidth,
      );
    }
    // Spec: WD-1+3's finding at 1280 px, German: "Agentenschritt" was cut beside its icon and the raised hand. The kind
    // mark's icons share the header row, so a card is wide enough for them too.
    // widens a card for its kind mark's icons, so the kind's word beside them is not cut.
    {
      const assess = node("assess");
      // "6 Agentenschritt", its icon and the raised hand, Edit and the chevron.
      const withIcons = cardGeometry(assess, {
        density: "standard",
        open: false,
        words: { ...words(assess, 16, []), icons: 2, edit: true },
      });
      const { characterWidth, chevron, icon } = CARD.words;
      expect(withIcons.headerLines).toBe(1);
      expect(withIcons.width).toBeGreaterThanOrEqual(
        2 * CARD.paddingX + 16 * characterWidth + 2 * icon + 2 * chevron - 1,
      );
    }
  });

  // Spec: taste r2 T1-1 and r3 T3-1 (WD-4): on the run graph a card's line says what its step waits for, so a long one
  // ("Waits for an answer from someone who may write in this Run.", cut after "thi…" in two lines) takes a third line; the
  // card grows down, never wider, so a narrow pane beside the Run still frames it.
  it("gives a run graph card's long line a third line at the card's own width", () => {
    const review = node("review_annotations");
    const short = cardGeometry(review, {
      density: "standard",
      open: false,
      words: { ...words(review, 13, []), line: "Done.".length },
    });
    const long = cardGeometry(review, {
      density: "standard",
      open: false,
      words: { ...words(review, 13, []), line: "Waits for an answer from someone who may write in this Run.".length },
    });
    expect([short.factShown, long.factShown]).toEqual([2, 3]);
    expect(long.width).toBe(short.width);
    expect(long.height - short.height).toBe(CARD.factLine);
  });

  it("puts the chips on a second line when the header outgrows the widest card, and moves the ports down with it", () => {
    const assess = node("assess");
    const oneLine = cardGeometry(assess, { density: "standard", open: false, words: words(assess, 14, [15]) });
    // "10 Agentenschritt" with "Auf Anforderung", "geändert" and "12 Probleme": too long for one line.
    const twoLines = cardGeometry(assess, { density: "standard", open: false, words: words(assess, 17, [15, 8, 11]) });
    expect(oneLine.headerLines).toBe(1);
    expect(twoLines.headerLines).toBe(2);
    expect(twoLines.width).toBeLessThanOrEqual(CARD.mainWidth + CARD.words.maxWiden);
    expect(twoLines.height - oneLine.height).toBe(CARD.header);
    for (const row of twoLines.right) {
      expect(twoLines.anchors.get(row.port.id)?.y).toBe((oneLine.anchors.get(row.port.id)?.y ?? NaN) + CARD.header);
    }
    expect(twoLines.thenY).toBe(oneLine.thenY);
  });

  it("splits a shared port row by what each name needs, and stops widening at the cap", () => {
    const propose = node("propose");
    const out = propose.ports.find((port) => port.direction === "output")?.id ?? "";
    const into = propose.ports.find((port) => port.side === "left")?.id ?? "";
    // 24 characters of input words beside 14 of output: half the capped card would cut the
    // input; a share by need holds both (F40: a port's type is shown whole).
    const long = cardGeometry(propose, {
      density: "standard",
      open: false,
      words: words(propose, 14, [], { [into]: 24, [out]: 14 }),
    });
    const [input, output] = [long.left[0], long.right[0]];
    expect(input?.width).toBeGreaterThanOrEqual(24 * CARD.words.characterWidth + CARD.paddingX);
    expect(output?.width).toBeGreaterThanOrEqual(14 * CARD.words.characterWidth + CARD.paddingX);
    expect((input?.width ?? 0) + (output?.width ?? 0) + CARD.words.rowGap).toBeCloseTo(long.width);
    const endless = cardGeometry(propose, {
      density: "standard",
      open: false,
      words: words(propose, 14, [], { [out]: 200 }),
    });
    expect(endless.width).toBe(CARD.mainWidth + CARD.words.maxWiden);
  });
});
