import { createContext, useContext, type ReactNode } from "react";
import type { ChatReference, TermCards } from "./host";

/** A term the view names: its IRI, the data-model version it is read in, and that version's terms. */
export interface TermLinkProps {
  readonly iri: string;
  readonly commit: string | null;
  readonly cards: TermCards | null;
  /** The words a text links with instead of the term's name. */
  readonly children?: ReactNode;
}

/** What a statement is asked about: the result it belongs to, named as the reader sees it. */
export type AskSubject = Omit<ChatReference, "quote">;

/**
 * What the page that shows the view does when a reader acts (M4 P7): the view raises these and draws nothing of the
 * app's own; the page wires them to its routes, its agent and its rights. Each is absent where the page offers none.
 */
export interface RegestActions {
  /** A term's name as a link that opens it; absent, the name alone. */
  readonly termLink?: (props: TermLinkProps) => ReactNode;
  /** Asking about a statement: its card, whose selected words a question quotes, and the button that asks about it. */
  readonly ask?: {
    readonly selectable: (subject: AskSubject, card: ReactNode) => ReactNode;
    readonly button: (subject: AskSubject) => ReactNode;
    /** The attribute that marks a card's element as one a selection is asked about. */
    readonly selectionItem: string;
  };
  /** Correcting a chosen statement with the agent that wrote it, with a request whose opening names it. */
  readonly correct?: (opening: string) => void;
  /** A segment path as readers name it ("Regest 2"). */
  readonly nameSegment: (segmentPath: string) => string;
  /**
   * A jump the reader makes on the page, kept so it can be taken back (#266): `move` makes it, once the page has
   * noted the way back; `back` returns to where it started. Absent, the view just moves.
   */
  readonly jump?: (move: () => void, back: () => void) => void;
  /** Where a jump lands: in view, marked as the page marks a landing; absent, it is scrolled to. */
  readonly land?: (target: HTMLElement, block: ScrollLogicalPosition, takeFocus: boolean) => void;
}

const NONE: RegestActions = { nameSegment: (segmentPath) => segmentPath };

export const RegestActionsContext = createContext<RegestActions>(NONE);

export function useRegestActions(): RegestActions {
  return useContext(RegestActionsContext);
}
