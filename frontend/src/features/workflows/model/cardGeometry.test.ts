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
  return { header, chips, chevron: true, ports: new Map(card.ports.map((port) => [port.id, names[port.id] ?? port.name.length])) };
}

describe("cardGeometry's words", () => {
  it("keeps the base width when the words fit", () => {
    const review = node("review_annotations");
    expect(cardGeometry(review, { density: "standard", open: false, words: words(review, 13, []) }).width).toBe(CARD.mainWidth);
  });

  it("widens a card so that its kind and chips are not cut, and its anchors move with its edge", () => {
    const assess = node("assess");
    // "6 Agent step" with an "On request" chip and the chevron.
    const geometry = cardGeometry(assess, { density: "standard", open: false, words: words(assess, 12, [10]) });
    const { characterWidth, chipCharacterWidth, chip, chevron } = CARD.words;
    expect(geometry.width).toBeGreaterThan(CARD.mainWidth);
    expect(geometry.width).toBeGreaterThanOrEqual(2 * CARD.paddingX + 12 * characterWidth + 10 * chipCharacterWidth + chip + chevron - 1);
    for (const row of geometry.right) {
      expect(geometry.anchors.get(row.port.id)?.x).toBe(geometry.width);
    }
  });

  // Spec: WD-1+3's finding at 1280 px, German: "Agentenschritt" was cut beside its icon and the raised hand. The kind
  // mark's icons share the header row, so a card is wide enough for them too.
  it("widens a card for its kind mark's icons, so the kind's word beside them is not cut", () => {
    const assess = node("assess");
    // "6 Agentenschritt", its icon and the raised hand, Edit and the chevron.
    const withIcons = cardGeometry(assess, { density: "standard", open: false, words: { ...words(assess, 16, []), icons: 2, edit: true } });
    const { characterWidth, chevron, icon } = CARD.words;
    expect(withIcons.headerLines).toBe(1);
    expect(withIcons.width).toBeGreaterThanOrEqual(2 * CARD.paddingX + 16 * characterWidth + 2 * icon + 2 * chevron - 1);
  });

  // Spec: taste r2, T1-1 (WD-4): on the run graph a card's line says what its step waits for, so it shows whole in its two
  // lines: "Waits for an answer from someone who may write in this Run." was cut after "thi…" at the base width.
  it("widens a run graph card so its line fits its two lines, up to the widest card", () => {
    const review = node("review_annotations");
    const waits = "Waits for an answer from someone who may write in this Run.";
    const { characterWidth } = CARD.words;
    const widened = cardGeometry(review, { density: "standard", open: false, words: { ...words(review, 13, []), line: waits.length } });
    expect(widened.width).toBeGreaterThan(CARD.mainWidth);
    expect((widened.width - 2 * CARD.paddingX) / characterWidth).toBeGreaterThanOrEqual(waits.length / 2);
    const endless = cardGeometry(review, { density: "standard", open: false, words: { ...words(review, 13, []), line: 400 } });
    expect(endless.width).toBe(CARD.mainWidth + CARD.words.maxWiden);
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
    const long = cardGeometry(propose, { density: "standard", open: false, words: words(propose, 14, [], { [into]: 24, [out]: 14 }) });
    const [input, output] = [long.left[0], long.right[0]];
    expect(input?.width).toBeGreaterThanOrEqual(24 * CARD.words.characterWidth + CARD.paddingX);
    expect(output?.width).toBeGreaterThanOrEqual(14 * CARD.words.characterWidth + CARD.paddingX);
    expect((input?.width ?? 0) + (output?.width ?? 0) + CARD.words.rowGap).toBeCloseTo(long.width);
    const endless = cardGeometry(propose, { density: "standard", open: false, words: words(propose, 14, [], { [out]: 200 }) });
    expect(endless.width).toBe(CARD.mainWidth + CARD.words.maxWiden);
  });
});
