import type { ItemKind } from "../../../api/content/reviewDecoders";
import type { SearchSnippet } from "../../../api/content/searchApi";
import type { DocumentVersionRef } from "../../../shared/references/contentReferences";
import type { ThreadSettings } from "../../../api/threads/liveMessages";
import type { AppPath } from "../../../shell/workspace";

/**
 * What work a feature asks to start (web-app.md WA-11, proposed). Published by the
 * workspace package (P1) as the contract; the Thread preparation package (P2) owns this
 * folder and builds `prepare`. Features supply context only: they don't choose Workflows,
 * store first messages or create Threads.
 *
 * An intent is plain JSON data, because the preparation view may open in the other pane,
 * which is another window (WA-10's frame).
 */

/** A document, or one segment of it, at an exact version: what the work is about. */
export interface ThreadSubject {
  readonly document: DocumentVersionRef;
  readonly label: string;
  readonly segmentPath?: string;
  /** The segment the server names as its context, such as a vita's head for a regest (#104): the Run reads it with this entry. */
  readonly context?: string;
  /** The passage the search found it by, with its matches (TR-A2-07); absent where it came another way. */
  readonly passage?: SearchSnippet;
}

/** A quoted passage of a Thread entry, as memory.md MEM-1 cites it. */
export interface EntryPassageRef {
  /** The entry's `ThreadEntryRef` in the Thread it was selected in, a fork's inherited entry too (`entryReferenceIn`). */
  readonly entry: string;
  readonly quote: string;
  readonly occurrence: number;
}

interface IntentBase {
  readonly projectId: string;
  /** Where the view goes back to when the user leaves the preparation; `null` for nowhere special. */
  readonly returnTo: AppPath | null;
}

/**
 * The entries a run works on and the corpus version that holds them, kept together: the Thread
 * binds exactly that version, whatever corpus another view chooses later (BA16-07). The action
 * that brings entries names their corpus; with none, the preparation binds the corpus worked in.
 */
export type RunEntries =
  | { readonly entries: readonly []; readonly corpusVersion: null }
  | {
      /** The subject first; more entries for a document set (F31). */
      readonly entries: readonly [ThreadSubject, ...ThreadSubject[]];
      /** The `CollectionVersionRef` of the corpus version that holds them. */
      readonly corpusVersion: string;
    };

/** Run a Workflow, or a free Thread, on documents or segments (SB-08, F27, F31). */
export type RunIntent = IntentBase &
  RunEntries & {
    readonly kind: "run";
    /** A Workflow `VersionRef` to preselect; `null` lets the view offer the ones that fit. */
    readonly workflow: string | null;
    /** A model version (`CollectionVersionRef`) to preselect, such as the one a page shows; absent: the newest. */
    readonly contentVersion?: string;
    /** Text values a page offers for the inputs of these names, of whichever Workflow is picked; the person can change them. */
    readonly inputValues?: Readonly<Record<string, string>>;
    /** Start it as a batch, one Run per document or regest (SB-21), with this vetted Run's settings to begin from (UC-8). */
    readonly batchFrom?: VettedRun;
  };

/** The Run a batch was vetted in (UC-8): its settings are the batch's first values, shown and changeable. */
export interface VettedRun {
  readonly title: string;
  readonly settings: ThreadSettings;
  /** The corpus version it bound (`CollectionVersionRef`): the batch binds it too. */
  readonly corpusVersion: string;
}

/** Make a new item, by agent or by hand (F37, SB-11, SB-12). */
export interface AuthorIntent extends IntentBase {
  readonly kind: "author";
  readonly itemKind: ItemKind;
  /** A form's unsaved draft to carry over, as JSON; `null` to start empty. */
  readonly draft: unknown;
  readonly name: string;
  /** The person's own message, kept when the preparation moves to another project; the prepared one otherwise. */
  readonly message?: string;
}

/** Open, edit or ask about one item at its exact version: one surface (SB-10, SB-16, ADR-0031 D2). */
/** How an item is edited: by hand in its editor, or with the agent in a Thread (F116, ADR-0031 D2). */
export type EditWay = "by_hand" | "with_the_agent";

/** Where a form saves a stored item's draft, as Content decides it (E3). */
export type EditSaveTarget = "copy" | "change";

export interface EditIntent extends IntentBase {
  readonly kind: "edit";
  readonly itemKind: ItemKind;
  /** The item's exact `VersionRef`. */
  readonly item: string;
  readonly name: string;
  /** The way the caller asked for (F116); without one, the person chooses it. */
  readonly way?: EditWay;
  /** A step or sub-workflow `VersionRef` to add to the edited Workflow's draft ("Use in a Workflow"). */
  readonly carry?: string;
  /** The Workflow version the item is changed in, as a Run runs it: a version the project doesn't hold is derived within it (ADR-0037 D7). */
  readonly within?: string;
  /** The open change set the edit saves into unless the person chooses another: the one whose version it edits. */
  readonly into?: string;
  /** The form's content as the person left it, unsaved edits included, beside the pinned `item`. */
  readonly draft?: unknown;
  /** Where the form saves that draft, as it shows it (E3): a copy in this project, or the next version of the project's own item. */
  readonly saveAs?: EditSaveTarget;
}

/** Import into the project's documents (WA-12, SB-15). */
export interface ImportIntent extends IntentBase {
  readonly kind: "import";
  /** The corpus to import into, if the caller knows it. */
  readonly corpusId: string | null;
}

/** Fork a Thread at an entry (SB-22, T-10). */
export interface ForkIntent extends IntentBase {
  readonly kind: "fork";
  readonly threadId: string;
  readonly atEntry: number;
}

/** Keep passages of a Thread as a memory, through the memory Workflow (SB-18, F23). */
export interface MemoryIntent extends IntentBase {
  readonly kind: "memory";
  readonly threadId: string;
  readonly passages: readonly EntryPassageRef[];
  /** Selected parts that could not be quoted and are left out (MEM-2 says how many). */
  readonly skipped: number;
}

/** Release the project's accepted results, through the library Workflow that makes a release
 * (ADR-0026 slice 3b, Johannes 27 Oct): the view finds it by what it exports. */
export interface ReleaseIntent extends IntentBase {
  readonly kind: "release";
}

export type ThreadIntent =
  RunIntent | AuthorIntent | EditIntent | ImportIntent | ForkIntent | MemoryIntent | ReleaseIntent;

export type ThreadIntentKind = ThreadIntent["kind"];

/**
 * `threads.prepare(intent)`: opens the Thread view in preparation beside the context,
 * through the workspace (WA-10). It calls no model and creates nothing on the server; only
 * the view's Start does.
 */
export interface PrepareOptions {
  /** A command explicitly named Open beside, or New Run (a new tab, #237), keeps that placement instead of the content preference. */
  readonly placement?: "beside" | "newTab";
  /** Become the tab's current place instead of a step after it, as `/threads` does (F108). */
  readonly inPlace?: boolean;
  /** A tab already preparing the same work is focused instead of opening another: work a person prepares once (the import). */
  readonly focusSameWork?: boolean;
}

export interface ThreadPreparation {
  readonly prepare: (intent: ThreadIntent, options?: PrepareOptions) => void;
}
