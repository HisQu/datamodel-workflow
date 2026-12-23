import type { ItemAtVersion } from "../../threads/prepare";
import { stepKeyOf, type GraphNode } from "../model/workflowGraph";
import type { CanvasEditing } from "./canvasEditing";
import { editTarget } from "./editTarget";

/**
 * What a card offers, decided once at the canvas's boundary from whether the canvas edits
 * (component audit G10; review round 2, R5): the card only renders it. In the read view
 * viewing comes first (F51): a closed card opens in place when clicked, an open card's name
 * opens what it names, Edit opens the edit Thread on its item, and a Thread's state links to
 * the step's latest entry. In the editor the Workflow's own steps select
 * themselves for the inspector, carry the editor's marks, bind and move; other cards are
 * plain, so that nothing leaves the editor with the draft unsaved.
 */

/** What a card's name does. */
export type CardNameAction =
  | { readonly kind: "open" }
  | { readonly kind: "select"; readonly selected: boolean; readonly select: () => void }
  | { readonly kind: "label" };

/** The editor's marks on a card. */
export interface CardMarks {
  readonly selected: boolean;
  readonly problemCount: number;
  readonly changed: boolean;
}

export interface CardInteraction {
  readonly name: CardNameAction;
  /** The chevron: open the card's settings, or an input into its frame. */
  readonly canOpen: boolean;
  readonly marks: CardMarks | null;
  /** In a Thread: the step's latest entry, which its state chip opens. */
  readonly stateLink: string | null;
  /** The item its Edit opens the edit Thread on (F51); `null`: no Edit. */
  readonly edit: ItemAtVersion | null;
  /** Its bindable ports take a binding dragged from one to another. */
  readonly connectable: boolean;
  /** It moves along the pipeline. */
  readonly draggable: boolean;
}

/** The key of one of the Workflow's own steps, the ones the editor edits; `null` for any other node. */
function ownStepKey(node: GraphNode): string | null {
  return node.parentId === null ? stepKeyOf(node) : null;
}

/** What the read view offers beyond the card itself. */
export interface ReadViewOffers {
  /** In a Thread: the address of a step's latest entry, or `null` while it has none; `null` outside a Thread. */
  readonly stepLinkInThread: ((progressKey: string) => string | null) | null;
  /** Cards offer Edit: the view has a project to edit in. */
  readonly edits: boolean;
}

export function cardInteraction(
  node: GraphNode,
  title: string,
  editing: CanvasEditing | undefined,
  offers: ReadViewOffers,
): CardInteraction {
  if (editing === undefined) {
    const { stepLinkInThread } = offers;
    const stateLink =
      node.kind === "step" && node.progressKey !== null && stepLinkInThread !== null
        ? stepLinkInThread(node.progressKey)
        : null;
    const edit = offers.edits ? editTarget(node, title) : null;
    return {
      name: { kind: "open" },
      canOpen: true,
      marks: null,
      stateLink,
      edit,
      connectable: false,
      draggable: false,
    };
  }
  const key = ownStepKey(node);
  if (key === null) {
    return {
      name: { kind: "label" },
      canOpen: false,
      marks: null,
      stateLink: null,
      edit: null,
      connectable: false,
      draggable: false,
    };
  }
  const selected = key === editing.selectedKey;
  return {
    name: {
      kind: "select",
      selected,
      select: () => {
        editing.onSelect(key);
      },
    },
    canOpen: false,
    marks: { selected, problemCount: editing.problemsByKey.get(key) ?? 0, changed: editing.changedKeys.has(key) },
    stateLink: null,
    edit: null,
    connectable: true,
    draggable: node.band === "main",
  };
}
