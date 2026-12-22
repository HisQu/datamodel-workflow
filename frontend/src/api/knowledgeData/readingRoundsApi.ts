import { enumMembers, type ApiSchema } from "../apiSchema";
import { browserApiUrl } from "../http/apiConfiguration";
import { jsonBody, requestJson, requestWithoutContent, withQuery } from "../http/httpClient";
import {
  readArray,
  readBoolean,
  readInteger,
  readNullableString,
  readObject,
  readOneOf,
  readString,
  type JsonObject,
} from "../http/jsonDecoding";

/**
 * Reading rounds (a validation study, module D): who holds the right to run them opens one over
 * exact results, changes who leads and who reads, and deletes it while nobody judged; each document's readers judge
 * its statements, blind to the others while a blind round is open; a lead closes and exports it. The server decides
 * whose verdicts a person reads (`sees`) and what of the round they are told.
 */

export type Verdict = ApiSchema<"Verdict">;
export const VERDICTS = enumMembers<Verdict>({ accept: true, refuse: true, cannot_judge: true });
/** What a reader judges a statement as, by the project's view: an entity, a mention or a claim. */
export type ReadingUnit = ApiSchema<"ReadingUnit">;
export const READING_UNITS = enumMembers<ReadingUnit>({ entity: true, mention: true, claim: true });
/** How many units of each kind; a kind with none is absent. */
export type UnitCounts = Readonly<Partial<Record<ReadingUnit, number>>>;
const readCounts = (value: unknown, field: string): UnitCounts => {
  const counts = readObject(value, field);
  return Object.fromEntries(
    READING_UNITS.filter((unit) => unit in counts).map((unit) => [unit, readInteger(counts, unit)]),
  );
};

/** How far the reading of a document is, for who opens it. */
export interface DocumentProgress {
  /** Whether a result it reads was erased; its verdicts stay in the export. */
  readonly erased: boolean;
  /** Its units of each kind now. */
  readonly units: UnitCounts;
  /** The units of each kind judged, by account ID: every reader's for a lead, else the caller's own alone. */
  readonly judged: ReadonlyMap<string, UnitCounts>;
}

export interface RoundDocument {
  /** Its place in the round, from 1, which links and the server name it by; it never moves. */
  readonly number: number;
  readonly document: string;
  readonly sources: readonly string[];
  readonly assembled: boolean;
  /** Who reads it, by account ID; a reader finds themselves alone. */
  readonly readers: readonly string[];
  /** What it reads: the segment a regest's Run was about (`<document>#<path>`), else the document. */
  readonly part: string;
  /** `null` for who manages the round and does not open this document. */
  readonly progress: DocumentProgress | null;
}

export interface ReadingRound {
  readonly roundId: string;
  readonly projectId: string;
  readonly title: string;
  /** Who leads it: each sees every verdict, closes and exports it. A reader is not told, so finds none. */
  readonly leads: readonly string[];
  /** Everyone who reads a document of it; a reader finds themselves alone. */
  readonly annotators: readonly string[];
  /** In the round's order: a reader's own; every one for a lead and who manages the round. */
  readonly documents: readonly RoundDocument[];
  /** Label list versions (`<item id>@<version>`). */
  readonly errorTypes: string;
  readonly commentRequiredFor: readonly string[];
  readonly slotTypes: string;
  readonly open: boolean;
  /** Whether each annotator sees only their own verdicts while it is open. */
  readonly blind: boolean;
  /**
   * Whose verdicts the caller reads: everyone's, only their own (a blind round, open), or none: they manage the round
   * by the project's right to run reading rounds, neither leading nor reading it.
   */
  readonly sees: "all" | "own" | "none";
  /** The person holds the project's right to run reading rounds and nobody judged or commented yet. */
  readonly mayDelete: boolean;
  /** The person holds the project's right to run reading rounds: they change who leads and reads. */
  readonly holdsRight: boolean;
}

export interface StatementVerdict {
  readonly annotator: string;
  readonly number: number;
  readonly verdict: Verdict;
  readonly errorType: string | null;
  readonly comment: string;
  /** The part of the statement an error is reported on (a mention, an attestation), by IRI; `null`: the statement. */
  readonly part: string | null;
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
  /** By account ID, the place among the round's readers of who is named here and still reads in it. */
  readonly readerNumbers: ReadonlyMap<string, number>;
  /** By statement number: the error types that apply to it, the only ones a refusal of it may name. */
  readonly applying: ReadonlyMap<number, readonly string[]>;
  /** Sent items: a reader's own, the lead every reader's. */
  readonly sent: readonly SentItems[];
  /** The lead's reruns of them, in order: a reader's own, the lead every reader's. */
  readonly reruns: readonly RoundRerun[];
  /** By statement number: the mentions an entity's own statement holds, by IRI, each with the error types that apply to it. */
  readonly parts: ReadonlyMap<number, ReadonlyMap<string, readonly string[]>>;
  /** By statement number: what a reader judges it as; a statement without one is not judged on its own. */
  readonly units: ReadonlyMap<number, ReadingUnit>;
  /** The exact version of each instruction file its extraction was given and the person may read (PRV-183). */
  readonly instructions: readonly string[];
}

const strings = (value: unknown, context: string) => readArray(value, context, (item) => readString({ item }, "item"));
const rounds = "/knowledge-data/reading-rounds";

function readProgress(value: unknown): DocumentProgress {
  const progress = readObject(value, "progress");
  const judged = readObject(progress["judged"], "judged");
  return {
    erased: readBoolean(progress, "erased"),
    units: readCounts(progress["units"], "units"),
    judged: new Map(Object.keys(judged).map((annotator) => [annotator, readCounts(judged[annotator], annotator)])),
  };
}

function readRoundBody(value: unknown): ReadingRound {
  const body = readObject(value, "reading round");
  const list = (member: string) => readString(readObject(body[member], member), "label_list");
  return {
    roundId: readString(body, "round_id"),
    projectId: readString(body, "project_id"),
    title: readString(body, "title"),
    leads: strings(body["leads"], "leads"),
    annotators: strings(body["annotators"], "annotators"),
    documents: readArray(body["documents"], "documents", (item) => {
      const document = readObject(item, "document");
      return {
        number: readInteger(document, "number"),
        document: readString(document, "document"),
        sources: strings(document["sources"], "sources"),
        assembled: readBoolean(document, "assembled"),
        readers: strings(document["readers"], "readers"),
        part: readString(document, "part"),
        progress: document["progress"] === null ? null : readProgress(document["progress"]),
      };
    }),
    errorTypes: list("error_types"),
    commentRequiredFor: strings(body["comment_required_for"], "comment_required_for"),
    slotTypes: list("slot_types"),
    open: readOneOf(body, "state", ["open", "closed"]) === "open",
    blind: readBoolean(body, "blind"),
    sees: readOneOf(body, "sees", ["all", "own", "none"]),
    mayDelete: readBoolean(body, "may_delete"),
    holdsRight: readBoolean(body, "holds_right"),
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
  return {
    annotator: readString(verdict, "annotator"),
    number: readInteger(verdict, "number"),
    verdict: readOneOf(verdict, "verdict", VERDICTS),
    errorType: readNullableString(verdict, "error_type"),
    comment: readString(verdict, "comment"),
    part: readNullableString(verdict, "part"),
  };
}

function readDocumentReading(value: unknown): RoundDocumentReading {
  const body: JsonObject = readObject(value, "round document");
  const numbers = readObject(body["reader_numbers"], "reader_numbers");
  return {
    verdicts: readArray(body["verdicts"], "verdicts", readVerdict),
    readings: readArray(body["readings"], "readings", (item) => {
      const reading = readObject(item, "reading");
      return {
        annotator: readString(reading, "annotator"),
        missing: readArray(reading["missing"], "missing", readMissing),
      };
    }),
    readerNumbers: new Map(Object.keys(numbers).map((annotator) => [annotator, readInteger(numbers, annotator)])),
    applying: new Map(
      Object.entries(readObject(body["applying"], "applying")).map(([number, keys]) => [
        Number(number),
        strings(keys, "applying"),
      ]),
    ),
    sent: readArray(body["sent"], "sent", readSent),
    reruns: readArray(body["reruns"], "reruns", (item) => {
      const rerun = readObject(item, "rerun");
      return {
        reader: readString(rerun, "reader"),
        stagedAt: readString(rerun, "staged_at"),
        run: readString(rerun, "run"),
        result: readNullableString(rerun, "result"),
        working: readBoolean(rerun, "working"),
      };
    }),
    parts: new Map(
      Object.entries(readObject(body["parts"], "parts")).map(([number, offered]) => [
        Number(number),
        new Map(Object.entries(readObject(offered, "part")).map(([part, keys]) => [part, strings(keys, "part")])),
      ]),
    ),
    units: new Map(
      Object.entries(readObject(body["units"], "units")).map(([number]) => [
        Number(number),
        readOneOf(readObject(body["units"], "units"), number, READING_UNITS),
      ]),
    ),
    instructions: strings(body["instructions"], "instructions"),
  };
}

export interface RoundListing {
  /** The project's rounds the person leads or reads in, every one for who runs reading rounds; newest first. */
  readonly rounds: readonly ReadingRound[];
  /** Whether the person may open a round here, as opening one asks (curating the knowledge data). */
  readonly mayOpen: boolean;
  /** The project's statement class: an error type attached to it applies to every statement's marked words. */
  readonly statementClass: string;
}

export function listReadingRounds(projectId: string, signal?: AbortSignal): Promise<RoundListing> {
  return requestJson({
    method: "GET",
    path: `/projects/${encodeURIComponent(projectId)}${rounds}`,
    signal,
    decodeResponse: (body) => {
      const listing = readObject(body, "rounds");
      return {
        rounds: readArray(listing["items"], "items", readRoundBody),
        mayOpen: readBoolean(listing, "may_open"),
        statementClass: readString(listing, "statement_class"),
      };
    },
  });
}

/** A document to read in a round: its exact results (a vita: its parts' results, read as one). */
export interface DocumentToRead {
  readonly sources: readonly string[];
  readonly document?: string;
  readonly assembled?: true;
}

export interface RoundOpening {
  readonly title: string;
  readonly annotators: readonly string[];
  readonly documents: readonly DocumentToRead[];
  /** Label list versions (`<item id>@<version>`). */
  readonly errorTypes: string;
  readonly commentRequiredFor: readonly string[];
  readonly slotTypes: string;
  readonly blind: boolean;
}

export function openReadingRound(projectId: string, opening: RoundOpening): Promise<ReadingRound> {
  const { errorTypes, commentRequiredFor, slotTypes, ...rest } = opening;
  return requestJson({
    method: "POST",
    path: `/projects/${encodeURIComponent(projectId)}${rounds}`,
    body: jsonBody({
      ...rest,
      error_types: errorTypes,
      comment_required_for: commentRequiredFor,
      slot_types: slotTypes,
    }),
    decodeResponse: readRoundBody,
  });
}

export function readReadingRound(roundId: string, signal?: AbortSignal): Promise<ReadingRound> {
  return requestJson({
    method: "GET",
    path: `${rounds}/${encodeURIComponent(roundId)}`,
    signal,
    decodeResponse: readRoundBody,
  });
}

const documentPath = (roundId: string, item: number) =>
  `${rounds}/${encodeURIComponent(roundId)}/documents/${String(item)}` as const;

export function readRoundDocument(roundId: string, item: number, signal?: AbortSignal): Promise<RoundDocumentReading> {
  return requestJson({ method: "GET", path: documentPath(roundId, item), signal, decodeResponse: readDocumentReading });
}

export function putVerdict(
  roundId: string,
  item: number,
  verdict: Omit<StatementVerdict, "annotator">,
): Promise<StatementVerdict> {
  const body = {
    number: verdict.number,
    verdict: verdict.verdict,
    error_type: verdict.errorType,
    comment: verdict.comment,
    part: verdict.part,
  };
  return requestJson({
    method: "PUT",
    path: `${documentPath(roundId, item)}/verdicts`,
    body: jsonBody(body),
    decodeResponse: readVerdict,
  });
}

/**
 * The person's missing items as they are now, and the seconds the document was shown since the last save. Time is
 * saved as the page is left, by reload or closing it too, so that save outlives the page.
 */
export function putReading(
  roundId: string,
  item: number,
  missing: readonly MissingItem[],
  secondsAdded: number,
): Promise<void> {
  const body = {
    missing: missing.map(({ description, quote, place, slotType }) => ({
      description,
      quote,
      place,
      slot_type: slotType,
    })),
    seconds_added: secondsAdded,
  };
  return requestJson({
    method: "PUT",
    path: `${documentPath(roundId, item)}/reading`,
    body: jsonBody(body),
    keepalive: secondsAdded > 0,
    decodeResponse: () => undefined,
  });
}

export function closeReadingRound(roundId: string): Promise<ReadingRound> {
  return requestJson({
    method: "POST",
    path: `${rounds}/${encodeURIComponent(roundId)}/close`,
    decodeResponse: readRoundBody,
  });
}

/** Who holds the right to run reading rounds sets who leads and, by document in order, who reads; a reader taken off keeps their verdicts in the round's record. */
export function changeRoundPeople(
  roundId: string,
  leads: readonly string[],
  readers: readonly (readonly string[])[],
): Promise<void> {
  return requestWithoutContent({
    method: "PUT",
    path: `${rounds}/${encodeURIComponent(roundId)}/people`,
    body: jsonBody({ leads, readers }),
  });
}

/** Adds documents to an open round, after those it has; everyone who reads in it reads them too. */
export function addRoundDocuments(roundId: string, documents: readonly DocumentToRead[]): Promise<void> {
  return requestWithoutContent({
    method: "POST",
    path: `${rounds}/${encodeURIComponent(roundId)}/documents`,
    body: jsonBody({ documents }),
  });
}

/** Who holds the right to run reading rounds deletes a round nobody judged or commented in yet. */
export function deleteReadingRound(roundId: string): Promise<void> {
  return requestWithoutContent({ method: "DELETE", path: `${rounds}/${encodeURIComponent(roundId)}` });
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
  return requestJson({
    method: "DELETE",
    path: `${documentPath(roundId, item)}/sent`,
    decodeResponse: () => undefined,
  });
}

export interface StartedRerun {
  /** The fork the lead hosts, where the agent annotates again. */
  readonly run: string;
  readonly talkSent: boolean;
  /** Why the fork started but the reader's items did not reach the agent. */
  readonly why: string | null;
}

/** The lead reruns a reader's sent items: a fork of the Run that made the result, on the lead's connector, its agent sent `message`. */
export function rerunMissingItems(
  roundId: string,
  item: number,
  reader: string,
  message: string,
  clientRequestId: string,
): Promise<StartedRerun> {
  const body = { reader, message, client_request_id: clientRequestId };
  return requestJson({
    method: "POST",
    path: `${documentPath(roundId, item)}/reruns`,
    body: jsonBody(body),
    decodeResponse: (value) => {
      const started = readObject(value, "rerun");
      return {
        run: readString(started, "run"),
        talkSent: readBoolean(started, "talk_sent"),
        why: readNullableString(started, "why"),
      };
    },
  });
}
