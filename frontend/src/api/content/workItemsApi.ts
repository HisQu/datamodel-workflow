/**
 * A project's work items and boards (J-XD1 A, J-XD4 A). The server owns both schemas and the
 * status of each card: the board read says which column a card is in; nothing here derives it.
 */
import { requestJson } from "../http/httpClient";
import {
  isJsonObject,
  readArray,
  readNullableString,
  readObject,
  readOptionalString,
  readString,
} from "../http/jsonDecoding";
import { readStringList } from "./contentDecoders";

export const MODELLING_ISSUE_SCHEMA = "dmw-modelling-issue/1";
export const WORK_BOARD_SCHEMA = "dmw-work-board/1";

/** Whether an item's definition is a work board or a work item on one. */
export function isBoardOrIssue(definition: Readonly<Record<string, unknown>> | null): boolean {
  return definition?.["schema"] === WORK_BOARD_SCHEMA || definition?.["schema"] === MODELLING_ISSUE_SCHEMA;
}

/** One sighting: the statement, `<result key>/statements/<number>`, with the words it rests on. */
export interface IssueOccurrence {
  readonly statement: string;
  readonly quote?: string;
}

export interface ModellingIssue {
  readonly problem: string;
  readonly occurrences: readonly IssueOccurrence[];
  readonly cqs: readonly string[];
  readonly resolution?: { readonly reason: string; readonly evidence: readonly string[] };
}

const STATEMENTS = "/statements/";
/** The server's bound on an occurrence's quote, in code points (`modelling_issues.py`). */
const MAXIMUM_QUOTE_LENGTH = 2000;

/** An occurrence of a statement of a result (`<result key>/statements/<n>`, the server's StatementRef), its words cut to the bound by whole characters. */
export function statementOccurrence(resultKey: string, number: number, words: readonly string[]): IssueOccurrence {
  const characters = Array.from(words.join(" … "));
  const bounded =
    characters.length > MAXIMUM_QUOTE_LENGTH
      ? `${characters.slice(0, MAXIMUM_QUOTE_LENGTH - 1).join("")}…`
      : characters.join("");
  return { statement: `${resultKey}${STATEMENTS}${String(number)}`, ...(bounded === "" ? {} : { quote: bounded }) };
}

/** The result key of a statement reference: what its result page opens. */
export function resultOfStatement(statement: string): string {
  const end = statement.lastIndexOf(STATEMENTS);
  return end < 0 ? statement : statement.slice(0, end);
}

/** What a started resolution still lacks before the server accepts it: a reason that is not blank, and evidence. */
export function missingForResolution(issue: ModellingIssue): { readonly reason: boolean; readonly evidence: boolean } {
  return {
    reason: issue.resolution !== undefined && issue.resolution.reason.trim() === "",
    evidence: issue.resolution !== undefined && issue.resolution.evidence.length === 0,
  };
}

/** A `dmw-modelling-issue/1` content; `null` if it is not one, so the form falls back to JSON. */
export function modellingIssueOf(content: unknown): ModellingIssue | null {
  if (!isJsonObject(content) || typeof content["problem"] !== "string") return null;
  try {
    const resolution =
      content["resolution"] === undefined || content["resolution"] === null
        ? undefined
        : readObject(content["resolution"], "resolution");
    return {
      problem: content["problem"],
      occurrences: readArray(content["occurrences"] ?? [], "occurrences", (item) => {
        const occurrence = readObject(item, "occurrence");
        const quote = readOptionalString(occurrence, "quote");
        return { statement: readString(occurrence, "statement"), ...(quote === undefined ? {} : { quote }) };
      }),
      cqs: content["cqs"] === undefined ? [] : readStringList(content, "cqs"),
      ...(resolution === undefined
        ? {}
        : {
            resolution: { reason: readString(resolution, "reason"), evidence: readStringList(resolution, "evidence") },
          }),
    };
  } catch {
    return null;
  }
}

export interface BoardCard {
  readonly reference: string;
  readonly name: string;
  readonly description: string | null;
}

export interface WorkBoardRead {
  /** The board version the columns were read with, on the project's latest content. */
  readonly board: string;
  readonly columns: readonly { readonly status: string; readonly name: string; readonly cards: readonly BoardCard[] }[];
}

export function readWorkBoard(projectId: string, itemId: string, signal?: AbortSignal): Promise<WorkBoardRead> {
  return requestJson({
    method: "GET",
    path: `/projects/${encodeURIComponent(projectId)}/content/work-boards/${encodeURIComponent(itemId)}`,
    signal,
    decodeResponse: (body) => ({
      board: readString(readObject(body, "work board"), "board"),
      columns: readArray(readObject(body, "work board")["columns"], "columns", (value) => {
        const column = readObject(value, "column");
        return {
          status: readString(column, "status"),
          name: readString(column, "name"),
          cards: readArray(column["cards"], "cards", (card) => {
            const object = readObject(card, "card");
            return {
              reference: readString(object, "reference"),
              name: readString(object, "name"),
              description: readNullableString(object, "description"),
            };
          }),
        };
      }),
    }),
  });
}
