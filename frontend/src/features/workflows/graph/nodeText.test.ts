import type { TFunction } from "i18next";
import { describe, expect, it } from "vitest";
import type { Selector } from "../../../api/content/authoring/selectorDecoders";
import type { SelectionGraphNode } from "../model/workflowGraph";
import { nodeText, propertyName } from "./nodeText";

/** Returns the key and its values, so a test sees which words were chosen. */
const t = ((key: string, values?: Record<string, unknown>) => (values === undefined ? key : `${key}${JSON.stringify(values)}`)) as unknown as TFunction;

type Questions = Extract<Selector, { kind: "competency_questions" }>;

function questions(reads: readonly Questions[]): SelectionGraphNode {
  const [first] = reads;
  if (first === undefined) {
    throw new Error("a selection has a read");
  }
  return { id: "selection:competency_questions:", parentId: null, band: "input", depth: 0, ports: [], kind: "selection", selector: first, reads, item: null, count: 4, expandable: false, expanded: false };
}

const withSparql: Questions = { kind: "competency_questions", version: 1, tags: [], include_sparql: true };
const withoutSparql: Questions = { ...withSparql, include_sparql: false };

describe("nodeText", () => {
  it("names a source's read setting when every step that reads it shares it", () => {
    expect(nodeText(questions([withoutSparql, withoutSparql]), null, t).fact).toBe('workflows.node.facts.questions{"count":4}, workflows.node.facts.withoutSparql');
  });

  it("leaves out a setting the steps that read a source do not share", () => {
    expect(nodeText(questions([withSparql, withoutSparql]), null, t).fact).toBe('workflows.node.facts.questions{"count":4}');
  });

  it("writes an annotation property's name out", () => {
    expect(propertyName("http://example.invalid/petitions#triggerPhrase")).toBe("trigger phrase");
    expect(propertyName("http://www.w3.org/2004/02/skos/core#editorialNote")).toBe("editorial note");
  });
});
