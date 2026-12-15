import { enumMembers, type ApiSchema } from "../apiSchema";
import { browserApiUrl } from "../http/apiConfiguration";
import { jsonBody, requestJson, withQuery } from "../http/httpClient";
import { readArray, readBoolean, readInteger, readNullableString, readObject, readOneOf, readString, type JsonObject } from "../http/jsonDecoding";

/**
 * Reading rounds (a validation study, module D): a lead opens one over exact results; its
 * annotators judge each statement, blind to the others while it is open; the lead closes and
 * exports it. The server decides whose verdicts a person reads (`sees`).
 */

export type Verdict = ApiSchema<"Verdict">;
export const VERDICTS = enumMembers<Verdict>({ accept: true, refuse: true, cannot_judge: true });

export interface RoundDocument {
  readonly document: string;
  readonly sources: readonly string[];
  readonly assembled: boolean;
}

export interface ReadingRound {
  readonly roundId: string;
  readonly projectId: string;
  readonly title: string;
  readonly lead: string;
  readonly annotators: readonly string[];
  readonly documents: readonly RoundDocument[];
  /** Label list versions (`<item id>@<version>`). */
  readonly errorTypes: string;
  readonly commentRequiredFor: readonly string[];
  readonly slotTypes: string;
  readonly open: boolean;
  /** Whether each annotator sees only their own verdicts while it is open. */
  readonly blind: boolean;
  /** Whether the caller reads everyone's verdicts, or only their own (a blind round, open). */
  readonly seesAll: boolean;
  /** By document: the statements each annotator judged, by account ID; while a blind round is open, the caller's own alone. */
  readonly judged: readonly ReadonlyMap<string, number>[];
  /** By document: its statements now. */
  readonly statements: readonly number[];
  /** By document: what it reads, the segment a regest's Run was about (`<document>#<path>`), else the document. */
  readonly parts: readonly string[];
  /** By document: whether a result it reads was erased; its verdicts stay in the export. */
  readonly erased: readonly boolean[];
}

export interface StatementVerdict {
  readonly annotator: string;
  readonly number: number;
  readonly verdict: Verdict;
  readonly errorType: string | null;
  readonly comment: string;
}

/** Where marked words lie in the round item's document: code points of its whole text, as annotations are anchored. */
export interface TextPlace {
  readonly start: number;
  readonly end: number;
}

/**
 * Something wrong or missing in a result, as one reader found it: a comment on the text, what they say of it, the
 * words it is about and where they lie, or both; a general comment marks no words.
 */
export interface MissingItem {
  readonly description: string;
  readonly quote: string;
  readonly place: TextPlace | null;
  readonly slotType: string;
}

/** A reader's missing items sent to the lead, waiting for a rerun that takes them. */
export interface SentItems {
  readonly annotator: string;
  readonly stagedAt: string;
}

/** The lead's rerun of a reader's sent items, and the result DMW recorded there once it has. */
export interface RoundRerun {
  readonly reader: string;
  readonly stagedAt: string;
  /** The lead's Run; a reader reads its result through the round, not the Run. */
  readonly run: string;
  readonly result: string | null;
  /** No result yet, and the agent is at work. */
  readonly working: boolean;
}

export interface RoundDocumentReading {
  readonly verdicts: readonly StatementVerdict[];
  readonly readings: readonly { readonly annotator: string; readonly missing: readonly MissingItem[] }[];
  /** By statement number: the error types that apply to it, the only ones a refusal of it may name. */
  readonly applying: ReadonlyMap<number, readonly string[]>;
  /** Sent items: a reader's own, the lead every reader's. */
  readonly sent: readonly SentItems[];
  /** The lead's reruns of them, in order: a reader's own, the lead every reader's. */
  readonly reruns: readonly RoundRerun[];
}

const strings = (value: unknown, context: string) => readArray(value, context, (item) => readString({ item }, "item"));
const rounds = "/knowledge-data/reading-rounds";

function readRoundBody(value: unknown): ReadingRound {
  const body = readObject(value, "reading round");
  const list = (member: string) => readString(readObject(body[member], member), "label_list");
  return {
    roundId: readString(body, "round_id"),
    projectId: readString(body, "project_id"),
    title: readString(body, "title"),
    lead: readString(body, "lead"),
    annotators: strings(body["annotators"], "annotators"),
    documents: readArray(body["documents"], "documents", (item) => {
      const document = readObject(item, "document");
      return { document: readNullableString(document, "document") ?? "", sources: strings(document["sources"], "sources"), assembled: readBoolean(document, "assembled") };
    }),
    errorTypes: list("error_types"),
    commentRequiredFor: strings(body["comment_required_for"], "comment_required_for"),
    slotTypes: list("slot_types"),
    open: readOneOf(body, "state", ["open", "closed"]) === "open",
    blind: readBoolean(body, "blind"),
    seesAll: readOneOf(body, "sees", ["all", "own"]) === "all",
    judged: readArray(body["judged"], "judged", (item) => {
      const counts = readObject(item, "judged");
      return new Map(Object.keys(counts).map((annotator) => [annotator, readInteger(counts, annotator)]));
    }),
    statements: readArray(body["statements"], "statements", (item) => readInteger({ item }, "item")),
    parts: strings(body["parts"], "parts"),
    erased: readArray(body["erased"], "erased", (item) => readBoolean({ item }, "item")),
  };
}

const readMissing = (item: unknown): MissingItem => {
  const missing = readObject(item, "missing item");
  const place = missing["place"] == null ? null : readObject(missing["place"], "place");
  return {
    description: readString(missing, "description"),
    quote: readString(missing, "quote"),
    place: place === null ? null : { start: readInteger(place, "start"), end: readInteger(place, "end") },
    slotType: readString(missing, "slot_type"),
  };
};

function readSent(item: unknown): SentItems {
  const sent = readObject(item, "sent items");
  return { annotator: readString(sent, "annotator"), stagedAt: readString(sent, "staged_at") };
}

function readVerdict(item: unknown): StatementVerdict {
  const verdict = readObject(item, "verdict");
  return { annotator: readString(verdict, "annotator"), number: readInteger(verdict, "number"), verdict: readOneOf(verdict, "verdict", VERDICTS), errorType: readNullableString(verdict, "error_type"), comment: readString(verdict, "comment") };
}

function readDocumentReading(value: unknown): RoundDocumentReading {
  const body: JsonObject = readObject(value, "round document");
  return {
    verdicts: readArray(body["verdicts"], "verdicts", readVerdict),
    readings: readArray(body["readings"], "readings", (item) => {
      const reading = readObject(item, "reading");
      return { annotator: readString(reading, "annotator"), missing: readArray(reading["missing"], "missing", readMissing) };
    }),
    applying: new Map(Object.entries(readObject(body["applying"], "applying")).map(([number, keys]) => [Number(number), strings(keys, "applying")])),
    sent: readArray(body["sent"], "sent", readSent),
    reruns: readArray(body["reruns"], "reruns", (item) => {
      const rerun = readObject(item, "rerun");
      return { reader: readString(rerun, "reader"), stagedAt: readString(rerun, "staged_at"), run: readString(rerun, "run"), result: readNullableString(rerun, "result"), working: readBoolean(rerun, "working") };
    }),
  };
}

/** The project's rounds the person leads or reads in, newest first. */
export function listReadingRounds(projectId: string, signal?: AbortSignal): Promise<readonly ReadingRound[]> {
  return requestJson({ method: "GET", path: `/projects/${encodeURIComponent(projectId)}${rounds}`, signal, decodeResponse: (body) => readArray(readObject(body, "rounds")["items"], "items", readRoundBody) });
}

export function readReadingRound(roundId: string, signal?: AbortSignal): Promise<ReadingRound> {
  return requestJson({ method: "GET", path: `${rounds}/${encodeURIComponent(roundId)}`, signal, decodeResponse: readRoundBody });
}

const documentPath = (roundId: string, item: number) => `${rounds}/${encodeURIComponent(roundId)}/documents/${String(item)}` as const;

export function readRoundDocument(roundId: string, item: number, signal?: AbortSignal): Promise<RoundDocumentReading> {
  return requestJson({ method: "GET", path: documentPath(roundId, item), signal, decodeResponse: readDocumentReading });
}

export function putVerdict(roundId: string, item: number, verdict: Omit<StatementVerdict, "annotator">): Promise<StatementVerdict> {
  const body = { number: verdict.number, verdict: verdict.verdict, error_type: verdict.errorType, comment: verdict.comment };
  return requestJson({ method: "PUT", path: `${documentPath(roundId, item)}/verdicts`, body: jsonBody(body), decodeResponse: readVerdict });
}

/**
 * The person's missing items as they are now, and the seconds the document was shown since the last save. Time is
 * saved as the page is left, by reload or closing it too, so that save outlives the page.
 */
export function putReading(roundId: string, item: number, missing: readonly MissingItem[], secondsAdded: number): Promise<void> {
  const body = { missing: missing.map(({ description, quote, place, slotType }) => ({ description, quote, place, slot_type: slotType })), seconds_added: secondsAdded };
  return requestJson({ method: "PUT", path: `${documentPath(roundId, item)}/reading`, body: jsonBody(body), keepalive: secondsAdded > 0, decodeResponse: () => undefined });
}

export function closeReadingRound(roundId: string): Promise<ReadingRound> {
  return requestJson({ method: "POST", path: `${rounds}/${encodeURIComponent(roundId)}/close`, decodeResponse: readRoundBody });
}

/** The CSV download of one table (a row per statement and annotator, or per missing item), with the tab's session. */
export function readingRoundExportUrl(roundId: string, table: "statements" | "missing_items"): string {
  return browserApiUrl(withQuery(`${rounds}/${encodeURIComponent(roundId)}/export`, { table }));
}

/** Send the person's missing items in one document to the round's lead, to rerun with; sent again, they wait anew. */
export function sendMissingItems(roundId: string, item: number): Promise<SentItems> {
  return requestJson({ method: "PUT", path: `${documentPath(roundId, item)}/sent`, decodeResponse: readSent });
}

/** Take sent items back while the lead has not rerun them. */
export function withdrawMissingItems(roundId: string, item: number): Promise<void> {
  return requestJson({ method: "DELETE", path: `${documentPath(roundId, item)}/sent`, decodeResponse: () => undefined });
}

export interface StartedRerun {
  /** The fork the lead hosts, where the agent annotates again. */
  readonly run: string;
  readonly talkSent: boolean;
  /** Why the fork started but the reader's items did not reach the agent. */
  readonly why: string | null;
}

/** The lead reruns a reader's sent items: a fork of the Run that made the result, on the lead's connector, its agent sent `message`. */
export function rerunMissingItems(roundId: string, item: number, reader: string, message: string, clientRequestId: string): Promise<StartedRerun> {
  const body = { reader, message, client_request_id: clientRequestId };
  return requestJson({
    method: "POST",
    path: `${documentPath(roundId, item)}/reruns`,
    body: jsonBody(body),
    decodeResponse: (value) => {
      const started = readObject(value, "rerun");
      return { run: readString(started, "run"), talkSent: readBoolean(started, "talk_sent"), why: readNullableString(started, "why") };
    },
  });
}
