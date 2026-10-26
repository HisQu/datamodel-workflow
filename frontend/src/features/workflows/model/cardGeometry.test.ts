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

  it("gives each name of a shared port row its half, and stops widening at the cap", () => {
    const propose = node("propose");
    const out = propose.ports.find((port) => port.direction === "output")?.id ?? "";
    // "Änderungspaket" beside "annotations": the output's half must hold it.
    const german = cardGeometry(propose, { density: "standard", open: false, words: words(propose, 14, [], { [out]: 14 }) });
    expect(german.width / 2).toBeGreaterThanOrEqual(14 * CARD.words.characterWidth + CARD.paddingX);
    const endless = cardGeometry(propose, { density: "standard", open: false, words: words(propose, 14, [], { [out]: 200 }) });
    expect(endless.width).toBe(CARD.mainWidth + CARD.words.maxWiden);
  });
});
