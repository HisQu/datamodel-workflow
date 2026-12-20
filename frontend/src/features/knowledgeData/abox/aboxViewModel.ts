import type { Extraction } from "../../../api/knowledgeData/knowledgeDataDecoders";

/** Statements the instance-data view shows, by what D serves them as (`dmw-regest-view/2`). */
export interface ABoxSubject {
  /** The project they belong to, whose route serves them and whose view lays them out (AB-5). */
  readonly project: string;
  /** The document version they are drawn on (`<document>@<version>`). */
  readonly document: string;
  /** A result key or `<thread>#<entry>` of a Run's draft output; with `assembled`, a vita's parts in plan order. */
  readonly sources: readonly string[];
  /** Whether `sources` are a vita's parts, served as the one result their assembly makes (W-14). */
  readonly assembled?: boolean;
  readonly accepted: boolean;
  /** Where selecting their words asks the agent about them (F96); `undefined`: not asked about here. */
  readonly askInProject: string | undefined;
  /** D's key where D recorded these very statements as one result: what a data model issue cites (J-XD1). */
  readonly recordedAs?: string | null;
}

/** A recorded result as the view shows it. */
export function recordedSubject(extraction: Extraction): ABoxSubject {
  return {
    project: extraction.projectId,
    document: extraction.document,
    sources: [extraction.source],
    accepted: extraction.state === "accepted",
    askInProject: extraction.projectId,
    recordedAs: extraction.source,
  };
}

/** Statements as one graph, for the Technical view's Turtle: their triples as D served them, each once. */
export function wholeGraph(statements: readonly { readonly triples: readonly string[] }[]): string {
  return [...new Set(statements.flatMap((statement) => statement.triples))].join("\n");
}
