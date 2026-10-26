import { createElement } from "react";
import { renderToString } from "react-dom/server";
import { describe, expect, it, vi } from "vitest";
import { ANNOTATE_AND_MODEL, fixtureCatalogue, fixtureWorkflow } from "../model/processFixtures";
import { workflowGraph, type GraphNode } from "../model/workflowGraph";
import type { CanvasEditing } from "./canvasEditing";
import { cardInteraction } from "./cardInteraction";
import { useGraphActions } from "./graphActions";

const graph = workflowGraph(fixtureWorkflow(ANNOTATE_AND_MODEL), fixtureCatalogue(), new Set(), { allOutputs: true });

function node(id: string): GraphNode {
  const found = graph.nodes.find((candidate) => candidate.id === id);
  if (found === undefined) {
    throw new Error(`no node ${id}`);
  }
  return found;
}

function editing(overrides: Partial<CanvasEditing> = {}): CanvasEditing {
  return {
    selectedKey: null,
    onSelect: () => undefined,
    problemsByKey: new Map(),
    changedKeys: new Set(),
    onBind: () => undefined,
    onMove: () => undefined,
    onDrop: () => false,
    ...overrides,
  };
}

describe("cardInteraction", () => {
  it("lets a read-view card open what it names and link its state into the Thread, and nothing more", () => {
    const annotate = node("annotate");
    const link = (key: string) => `/threads/fictional/entries/${key}`;
    expect(cardInteraction(annotate, undefined, link)).toEqual({
      name: { kind: "open" },
      canOpen: true,
      marks: null,
      stateLink: annotate.kind === "step" && annotate.progressKey !== null ? link(annotate.progressKey) : null,
      connectable: false,
      draggable: false,
    });
    expect(cardInteraction(annotate, undefined, null).stateLink).toBeNull();
  });

  it("lets the editor's own steps select themselves, carry its marks, bind and move along the pipeline", () => {
    const onSelect = vi.fn();
    const own = cardInteraction(node("annotate"), editing({ selectedKey: "annotate", onSelect, problemsByKey: new Map([["annotate", 2]]), changedKeys: new Set(["annotate"]) }), null);
    expect(own).toMatchObject({ canOpen: false, stateLink: null, connectable: true, draggable: true, marks: { selected: true, problemCount: 2, changed: true } });
    if (own.name.kind !== "select") {
      throw new Error("an own step's name selects it");
    }
    own.name.select();
    expect(onSelect).toHaveBeenCalledWith("annotate");
    // An input step binds, but stays above the pipeline.
    expect(cardInteraction(node("prepare_subject"), editing(), null)).toMatchObject({ connectable: true, draggable: false, marks: { selected: false, problemCount: 0, changed: false } });
  });

  it("keeps every other card in the editor plain, so that nothing leaves it with the draft unsaved", () => {
    expect(cardInteraction(node("selection:label_list:role:label_list"), editing(), () => "/fictional")).toEqual({
      name: { kind: "label" },
      canOpen: false,
      marks: null,
      stateLink: null,
      connectable: false,
      draggable: false,
    });
  });
});

describe("useGraphActions", () => {
  it("says so when a control asks for the graph's actions without a provider", () => {
    function Control() {
      useGraphActions();
      return null;
    }
    expect(() => renderToString(createElement(Control))).toThrow(/GraphActionsContext provider/);
  });
});
