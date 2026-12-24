import { ITEM_KINDS } from "../../../api/content/reviewDecoders";
import { readSearchSnippet, type SearchSnippet } from "../../../api/content/searchApi";
import {
  JsonContractError,
  readArray,
  readInteger,
  readNullableString,
  readObject,
  readOneOf,
  readOptionalString,
  readString,
  type JsonObject,
} from "../../../api/http/jsonDecoding";
import { readThreadSettings } from "../../../api/threads/liveMessages";
import { formatDocumentVersionRef, parseCollectionVersionRef } from "../../../shared/references/contentReferences";
import { formatThreadEntryRef } from "../../../shared/references/threadReferences";
import {
  appPaths,
  PREPARATION_INTENT_PARAMETER,
  PREPARATION_REQUEST_PARAMETER,
} from "../../../shared/routing/appPaths";
import type { AppPath } from "../../../shell/workspace";
import { keepPreparedDraft, readPreparedDraft } from "./preparedAnswer";
import { withContext } from "./run/entrySelection";
import type {
  EditWay,
  EntryPassageRef,
  RunEntries,
  ThreadIntent,
  ThreadIntentKind,
  ThreadSubject,
} from "./threadIntent";

/**
 * The preparation view's address (WA-11): `/threads/new?intent=<JSON>&request=<key>`. The
 * intent travels in the address because the view may open in the other pane, another window
 * (WA-10's frame), and so that Back and reload show the same preparation. `request` is the
 * idempotency key of its Start: made once when `prepare` is called, so a second Start after
 * Back or reload returns the Thread the first one made, never a second one. A form's unsaved
 * draft stays out of the address: this tab keeps it under the request key (`preparedAnswer`),
 * so a long draft loads and a copied address carries none.
 */
export interface PreparationAddress {
  readonly intent: ThreadIntent;
  readonly requestKey: string;
}

const INTENT_KINDS = [
  "run",
  "author",
  "edit",
  "import",
  "fork",
  "memory",
  "release",
] as const satisfies readonly ThreadIntentKind[];

export function preparationPath({ intent, requestKey }: PreparationAddress): AppPath {
  if (intent.kind !== "author" && intent.kind !== "edit")
    return appPaths.threadPreparation(JSON.stringify(intent), requestKey);
  const { draft, ...addressed } = intent;
  if (draft !== null && draft !== undefined) keepPreparedDraft(requestKey, draft);
  return appPaths.threadPreparation(JSON.stringify(addressed), requestKey);
}

/** The preparation an address names, or `null` when the address holds no valid intent. */
export function readPreparationAddress(search: URLSearchParams): PreparationAddress | null {
  const intentText = search.get(PREPARATION_INTENT_PARAMETER);
  const requestKey = search.get(PREPARATION_REQUEST_PARAMETER);
  if (intentText === null || requestKey === null || requestKey === "") {
    return null;
  }
  try {
    return { intent: readIntent(JSON.parse(intentText) as unknown, requestKey), requestKey };
  } catch {
    return null;
  }
}

function readIntent(value: unknown, requestKey: string): ThreadIntent {
  const intent = readObject(value, "Thread intent");
  // An address written before drafts stayed in the tab still carries its draft.
  const draft = intent["draft"] ?? readPreparedDraft(requestKey);
  const base = { projectId: readString(intent, "projectId"), returnTo: readReturnTo(intent) };
  const kind = readOneOf(intent, "kind", INTENT_KINDS);
  switch (kind) {
    case "run": {
      const contentVersion = readOptionalString(intent, "contentVersion");
      const inputValues =
        intent["inputValues"] === undefined
          ? undefined
          : readTextValues(readObject(intent["inputValues"], "input values"));
      const vetted = intent["batchFrom"] === undefined ? undefined : readObject(intent["batchFrom"], "vetted Run");
      return {
        ...base,
        kind,
        workflow: readNullableString(intent, "workflow"),
        ...readRunEntries(intent),
        ...(contentVersion === undefined ? {} : { contentVersion }),
        ...(inputValues === undefined ? {} : { inputValues }),
        ...(vetted === undefined
          ? {}
          : {
              batchFrom: {
                title: readString(vetted, "title"),
                settings: readThreadSettings(vetted["settings"]),
                corpusVersion: readString(vetted, "corpusVersion"),
              },
            }),
      };
    }
    case "author": {
      const message = readOptionalString(intent, "message");
      return {
        ...base,
        kind,
        itemKind: readOneOf(intent, "itemKind", ITEM_KINDS),
        draft: draft ?? null,
        name: readString(intent, "name"),
        ...(message === undefined ? {} : { message }),
      };
    }
    case "edit": {
      const carry = readOptionalString(intent, "carry");
      const within = readOptionalString(intent, "within");
      const into = readOptionalString(intent, "into");
      return {
        ...base,
        kind,
        itemKind: readOneOf(intent, "itemKind", ITEM_KINDS),
        item: readString(intent, "item"),
        name: readString(intent, "name"),
        ...editWayOf(intent),
        ...(carry === undefined ? {} : { carry }),
        ...(within === undefined ? {} : { within }),
        ...(into === undefined ? {} : { into }),
        ...(draft === undefined ? {} : { draft }),
        ...(intent["saveAs"] === "copy" || intent["saveAs"] === "change" ? { saveAs: intent["saveAs"] } : {}),
      };
    }
    case "import":
      return { ...base, kind, corpusId: readNullableString(intent, "corpusId") };
    case "fork":
      return { ...base, kind, threadId: readString(intent, "threadId"), atEntry: readInteger(intent, "atEntry") };
    case "memory": {
      const threadId = readString(intent, "threadId");
      return {
        ...base,
        kind,
        threadId,
        passages: readArray(intent["passages"], "passages", (passage) => readPassage(passage, threadId)),
        skipped: readInteger(intent, "skipped"),
      };
    }
    case "release":
      return { ...base, kind };
  }
}

/** Only a path of this app: never another host or a scheme (WA-10). */
function readTextValues(values: JsonObject): Readonly<Record<string, string>> {
  return Object.fromEntries(Object.keys(values).map((name) => [name, readString(values, name)]));
}

function readReturnTo(intent: JsonObject): AppPath | null {
  const returnTo = readNullableString(intent, "returnTo");
  return returnTo !== null && returnTo.startsWith("/") && !returnTo.startsWith("//") ? returnTo : null;
}

/**
 * An address a start from Documents wrote before an entry held its context: a regest, then its head as an entry of its
 * own (#104). It was the only writer of two entries, so these two are that pair, read as a start from Documents is now.
 */
function legacyPair(entries: readonly ThreadSubject[]): [ThreadSubject] | null {
  const [unit, head, ...more] = entries;
  if (
    unit === undefined ||
    head?.segmentPath === undefined ||
    more.length > 0 ||
    unit.segmentPath === undefined ||
    unit.context !== undefined
  )
    return null;
  return formatDocumentVersionRef(unit.document) === formatDocumentVersionRef(head.document)
    ? [withContext(unit, head.segmentPath)]
    : null;
}

/** Entries come with the corpus version that holds them, or there are none (BA16-07). */
function readRunEntries(intent: JsonObject): RunEntries {
  const read = readArray(intent["entries"], "entries", readSubject);
  const [first, ...rest] = legacyPair(read) ?? read;
  if (first === undefined) return { entries: [], corpusVersion: null };
  const corpusVersion = readString(intent, "corpusVersion");
  if (parseCollectionVersionRef(corpusVersion) === null)
    throw new JsonContractError("Expected the entries' corpus version as `<collection id>@<commit>`.");
  return { entries: [first, ...rest], corpusVersion };
}

function readSubject(value: unknown): ThreadSubject {
  const subject = readObject(value, "subject");
  const document = readObject(subject["document"], "subject document");
  const segmentPath = readOptionalString(subject, "segmentPath");
  const passage = readSubjectPassage(subject["passage"]);
  const context = readOptionalString(subject, "context");
  return {
    document: { documentId: readString(document, "documentId"), version: readString(document, "version") },
    label: readString(subject, "label"),
    ...(segmentPath === undefined ? {} : { segmentPath }),
    ...(passage === undefined ? {} : { passage }),
    ...(context === undefined ? {} : { context }),
  };
}

/** The passage a search found a subject by; one an address kept before spans (#218) shows as plain text. */
function readSubjectPassage(value: unknown): SearchSnippet | undefined {
  if (value === undefined) return undefined;
  return typeof value === "string" ? { text: value, matches: [] } : readSearchSnippet(value);
}

/**
 * One passage of a memory intent. An address saved before passages carried their exact entry
 * (an open work tab, BA16-01) names only the number: its entry is read in `threadId`, the
 * Thread the passages were kept from, as that version cited it.
 */
function readPassage(value: unknown, threadId: string): EntryPassageRef {
  const passage = readObject(value, "passage");
  const entry =
    passage["entry"] === undefined
      ? formatThreadEntryRef({ threadId, number: readInteger(passage, "entryNumber") })
      : readString(passage, "entry");
  return { entry, quote: readString(passage, "quote"), occurrence: readInteger(passage, "occurrence") };
}

/** The edit's way; an address written before ways had names said `byHand: true`. */
function editWayOf(intent: Readonly<Record<string, unknown>>): { readonly way?: EditWay } {
  const way = intent["way"];
  if (way === "by_hand" || way === "with_the_agent") return { way };
  return intent["byHand"] === true ? { way: "by_hand" } : {};
}
