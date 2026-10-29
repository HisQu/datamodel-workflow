import { createElement } from "react";
import { renderToString } from "react-dom/server";
import { describe, expect, it, vi } from "vitest";
import { ANNOTATE_AND_MODEL, fixtureCatalogue, fixtureWorkflow, GUIDELINE_ITEM } from "../model/processFixtures";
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
    canBind: () => true,
    onMove: () => undefined,
    onDrop: () => false,
    ...overrides,
  };
}

describe("cardInteraction", () => {
  it("lets a read-view card open in place, edit its item, and link its state into the Thread, and nothing more", () => {
    const annotate = node("annotate");
    const link = (key: string) => `/threads/fictional/entries/${key}`;
    expect(cardInteraction(annotate, "Annotate", undefined, { stepLinkInThread: link, edits: true })).toEqual({
      name: { kind: "open" },
      canOpen: true,
      marks: null,
      stateLink: annotate.kind === "step" && annotate.progressKey !== null ? link(annotate.progressKey) : null,
      edit: { itemKind: "step", name: "Annotate", reference: annotate.kind === "step" ? annotate.reference : "" },
      connectable: false,
      draggable: false,
    });
    expect(cardInteraction(annotate, "Annotate", undefined, { stepLinkInThread: null, edits: false })).toMatchObject({ stateLink: null, edit: null });
  });

  // F51: every card, steps and inputs alike, edits its own item; a card that names none has no Edit.
  it("gives inputs an Edit of their own item, and a card without one none", () => {
    const edit = (input: GraphNode) => cardInteraction(input, "Input", undefined, { stepLinkInThread: null, edits: true }).edit;
    const subWorkflow = node("prepare_subject");
    const artifact = node(`artifact:${GUIDELINE_ITEM}`);
    const unnamed = graph.nodes.find((candidate) => candidate.kind === "selection" && candidate.item === null);
    if (subWorkflow.kind !== "sub_workflow" || artifact.kind !== "artifact" || unnamed === undefined) {
      throw new Error("the fixture has a sub-workflow, an artifact and a selection without a named item as inputs");
    }
    expect(edit(subWorkflow)).toEqual({ itemKind: "workflow", name: "Input", reference: subWorkflow.reference });
    expect(edit(artifact)).toEqual({ itemKind: "artifact", name: "Input", reference: artifact.artifact.reference });
    expect(edit(unnamed)).toBeNull();
  });

  it("lets the editor's own steps select themselves, carry its marks, bind and move along the pipeline", () => {
    const onSelect = vi.fn();
    const own = cardInteraction(node("annotate"), "", editing({ selectedKey: "annotate", onSelect, problemsByKey: new Map([["annotate", 2]]), changedKeys: new Set(["annotate"]) }), { stepLinkInThread: null, edits: true });
    expect(own).toMatchObject({ canOpen: false, stateLink: null, edit: null, connectable: true, draggable: true, marks: { selected: true, problemCount: 2, changed: true } });
    if (own.name.kind !== "select") {
      throw new Error("an own step's name selects it");
    }
    own.name.select();
    expect(onSelect).toHaveBeenCalledWith("annotate");
    // A sub-workflow is on the main line (F61): it binds and moves along it.
    expect(cardInteraction(node("prepare_subject"), "", editing(), { stepLinkInThread: null, edits: true })).toMatchObject({ connectable: true, draggable: true, marks: { selected: false, problemCount: 0, changed: false } });
  });

  it("keeps every other card in the editor plain, so that nothing leaves it with the draft unsaved", () => {
    expect(cardInteraction(node("selection:label_list:role:label_list"), "", editing(), { stepLinkInThread: () => "/fictional", edits: true })).toEqual({
      name: { kind: "label" },
      canOpen: false,
      marks: null,
      stateLink: null,
      edit: null,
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
