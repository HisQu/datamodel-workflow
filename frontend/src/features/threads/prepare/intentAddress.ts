import { ITEM_KINDS } from "../../../api/content/reviewDecoders";
import {
  readArray,
  readInteger,
  readNullableString,
  readObject,
  readOneOf,
  readOptionalString,
  readString,
  type JsonObject,
} from "../../../api/http/jsonDecoding";
import { appPaths, PREPARATION_INTENT_PARAMETER, PREPARATION_REQUEST_PARAMETER } from "../../../shared/routing/appPaths";
import type { AppPath } from "../../../shell/workspace";
import type { EntryPassageRef, ThreadIntent, ThreadIntentKind, ThreadSubject } from "./threadIntent";

/**
 * The preparation view's address (WA-11): `/threads/new?intent=<JSON>&request=<key>`. The
 * intent travels in the address because the view may open in the other pane, another window
 * (WA-10's frame), and so that Back and reload show the same preparation. `request` is the
 * idempotency key of its Start: made once when `prepare` is called, so a second Start after
 * Back or reload returns the Thread the first one made, never a second one.
 */
export interface PreparationAddress {
  readonly intent: ThreadIntent;
  readonly requestKey: string;
}

const INTENT_KINDS = ["run", "author", "edit", "import", "batch", "fork", "memory", "release"] as const satisfies readonly ThreadIntentKind[];

export function preparationPath(address: PreparationAddress): AppPath {
  return appPaths.threadPreparation(JSON.stringify(address.intent), address.requestKey);
}

/** The preparation an address names, or `null` when the address holds no valid intent. */
export function readPreparationAddress(search: URLSearchParams): PreparationAddress | null {
  const intentText = search.get(PREPARATION_INTENT_PARAMETER);
  const requestKey = search.get(PREPARATION_REQUEST_PARAMETER);
  if (intentText === null || requestKey === null || requestKey === "") {
    return null;
  }
  try {
    return { intent: readIntent(JSON.parse(intentText) as unknown), requestKey };
  } catch {
    return null;
  }
}

function readIntent(value: unknown): ThreadIntent {
  const intent = readObject(value, "Thread intent");
  const base = { projectId: readString(intent, "projectId"), returnTo: readReturnTo(intent) };
  const kind = readOneOf(intent, "kind", INTENT_KINDS);
  switch (kind) {
    case "run": {
      const contentVersion = readOptionalString(intent, "contentVersion");
      return {
        ...base,
        kind,
        workflow: readNullableString(intent, "workflow"),
        entries: readArray(intent["entries"], "entries", readSubject),
        ...(contentVersion === undefined ? {} : { contentVersion }),
      };
    }
    case "author":
      return { ...base, kind, itemKind: readOneOf(intent, "itemKind", ITEM_KINDS), draft: intent["draft"] ?? null, name: readString(intent, "name") };
    case "edit":
      return { ...base, kind, itemKind: readOneOf(intent, "itemKind", ITEM_KINDS), item: readString(intent, "item"), name: readString(intent, "name") };
    case "import":
      return { ...base, kind, corpusId: readNullableString(intent, "corpusId") };
    case "batch":
      return { ...base, kind, fromThreadId: readString(intent, "fromThreadId") };
    case "fork":
      return { ...base, kind, threadId: readString(intent, "threadId"), atEntry: readInteger(intent, "atEntry") };
    case "memory":
      return { ...base, kind, threadId: readString(intent, "threadId"), passages: readArray(intent["passages"], "passages", readPassage), skipped: readInteger(intent, "skipped") };
    case "release":
      return { ...base, kind };
  }
}

/** Only a path of this app: never another host or a scheme (WA-10). */
function readReturnTo(intent: JsonObject): AppPath | null {
  const returnTo = readNullableString(intent, "returnTo");
  return returnTo !== null && returnTo.startsWith("/") && !returnTo.startsWith("//") ? returnTo : null;
}

function readSubject(value: unknown): ThreadSubject {
  const subject = readObject(value, "subject");
  const document = readObject(subject["document"], "subject document");
  const segmentPath = readOptionalString(subject, "segmentPath");
  const passage = readOptionalString(subject, "passage");
  return {
    document: { documentId: readString(document, "documentId"), version: readString(document, "version") },
    label: readString(subject, "label"),
    ...(segmentPath === undefined ? {} : { segmentPath }),
    ...(passage === undefined ? {} : { passage }),
  };
}

function readPassage(value: unknown): EntryPassageRef {
  const passage = readObject(value, "passage");
  return { entryNumber: readInteger(passage, "entryNumber"), quote: readString(passage, "quote"), occurrence: readInteger(passage, "occurrence") };
}
