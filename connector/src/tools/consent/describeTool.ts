import type { ToolConsentRequest } from "./consentStore.js";
import type { ConnectorLanguage } from "../../locales/language.js";
import type { ToolDetails } from "./toolDetails.js";

/** One labelled line of what the owner sees, the same in the terminal and on the page. */
export type DetailRow = readonly [label: string, value: string];

/**
 * The words of a tool's description, in English (the terminal and English pages) and German
 * (German pages). The one place both are kept; each language has the same phrases.
 */
const phrases = {
  en: {
    noProvenance: "The server did not say who wrote or reviewed it.",
    unknownAuthor: "an author not recorded in this project",
    noReview: (author: string) => `Written by ${author}. This project records no review for this version (it may have been imported with a seed).`,
    onlyAuthor: "reviewed only by its author",
    reviewedBy: (reviewers: string) => `reviewed by ${reviewers}`,
    written: (author: string, reviewed: string) => `Written by ${author}, ${reviewed}.`,
    nodeOnly: "none (Node's built-in modules only)",
    none: "none",
    noModel: "none",
    localEmbedding: "a local embedding model",
    apiEmbedding: "an embedding model over an API",
    serverDefaults: "the server's defaults",
    limits: (seconds: string, memory: string, output: string) => `${seconds} s, ${memory} MB memory, ${output} MB output`,
    inputs: (kinds: string) => `its inputs (${kinds})`,
    workspaceFile: (file: string) => `the workspace file ${file}`,
    sources: "the project's source documents, through the DMW server",
    onlyParameters: "nothing but its parameters",
    projectOwn: "none (the project's own tool)",
    libraryVersion: (name: string, version: string) => `${name}, version ${version}`,
    asked: (at: string, thread: string) => `${at}, for Thread ${thread}`,
    and: "and",
    sdk: (version: string, digest: string) => `${version}, from the DMW server, new on this PC (${digest})`,
    labels: { version: "Version", runtime: "Runtime", dependencies: "Dependencies", embedding: "Embedding model", reads: "Reads", limits: "Limits", sdk: "Tool helpers", library: "Library", project: "Project", asked: "Asked" },
  },
  de: {
    noProvenance: "Der Server hat nicht gesagt, wer es geschrieben oder geprüft hat.",
    unknownAuthor: "einer Person, die in diesem Projekt nicht verzeichnet ist",
    noReview: (author: string) => `Geschrieben von ${author}. Dieses Projekt verzeichnet keine Prüfung dieser Version (sie wurde vielleicht mit einem Seed importiert).`,
    onlyAuthor: "nur von der Autorin oder dem Autor geprüft",
    reviewedBy: (reviewers: string) => `geprüft von ${reviewers}`,
    written: (author: string, reviewed: string) => `Geschrieben von ${author}, ${reviewed}.`,
    nodeOnly: "keine (nur die eingebauten Module von Node)",
    none: "keine",
    noModel: "keins",
    localEmbedding: "ein lokales Embedding-Modell",
    apiEmbedding: "ein Embedding-Modell über eine API",
    serverDefaults: "die Vorgaben des Servers",
    limits: (seconds: string, memory: string, output: string) => `${seconds} s, ${memory} MB Speicher, ${output} MB Ausgabe`,
    inputs: (kinds: string) => `seine Eingaben (${kinds})`,
    workspaceFile: (file: string) => `die Arbeitsbereichsdatei ${file}`,
    sources: "die Quelldokumente des Projekts, über den DMW-Server",
    onlyParameters: "nur seine Parameter",
    projectOwn: "keine (ein eigenes Werkzeug des Projekts)",
    libraryVersion: (name: string, version: string) => `${name}, Version ${version}`,
    asked: (at: string, thread: string) => `${at}, für Thread ${thread}`,
    and: "und",
    sdk: (version: string, digest: string) => `${version}, vom DMW-Server, neu auf diesem PC (${digest})`,
    labels: { version: "Version", runtime: "Laufzeit", dependencies: "Abhängigkeiten", embedding: "Embedding-Modell", reads: "Liest", limits: "Grenzen", sdk: "Werkzeughilfen", library: "Bibliothek", project: "Projekt", asked: "Angefragt" },
  },
} as const;

/** The languages a tool can be described in. */
export type DescriptionLanguage = ConnectorLanguage;

/** How many people other than the author approved the version's review. */
export function independentReviewerCount(tool: ToolDetails): number {
  return new Set(tool.reviewers.filter((reviewer) => reviewer !== tool.author)).size;
}

/**
 * Who vouches for the version, in one sentence; `thin` when nobody besides its author
 * reviewed it, or the server did not say.
 */
export function vouchOf(tool: ToolDetails, language: DescriptionLanguage = "en"): { readonly text: string; readonly thin: boolean } {
  const words = phrases[language];
  if (!tool.provenance_known) return { text: words.noProvenance, thin: true };
  const author = tool.author ?? words.unknownAuthor;
  if (tool.reviewers.length === 0) return { text: words.noReview(author), thin: true };
  const reviewed = independentReviewerCount(tool) === 0 ? words.onlyAuthor : words.reviewedBy(listed(tool.reviewers, words.and));
  return { text: words.written(author, reviewed), thin: independentReviewerCount(tool) === 0 };
}

/** What the version is, installs, uses and reads. The first row is its version. */
export function toolRows(tool: ToolDetails, language: DescriptionLanguage = "en"): DetailRow[] {
  const words = phrases[language];
  const runtime = tool.runtime === "python" ? `Python ${tool.requires_python ?? ""}`.trim() : "Node";
  const dependencies = tool.dependencies.length > 0 ? tool.dependencies.join(", ") : tool.runtime === "node" ? words.nodeOnly : words.none;
  const modelUse = tool.model_use === "none"
    ? words.noModel
    : `${tool.model_use === "local_embedding" ? words.localEmbedding : words.apiEmbedding}${tool.model === null ? "" : `, ${tool.model}`}`;
  const limits = tool.limits === null
    ? words.serverDefaults
    : words.limits(String(tool.limits.timeout_seconds), String(tool.limits.memory_megabytes), String(tool.limits.output_megabytes));
  const reads = [
    ...(tool.input_kinds.length > 0 ? [words.inputs(tool.input_kinds.join(", "))] : []),
    ...tool.workspace_files.map((file) => words.workspaceFile(file)),
    ...(tool.reads_sources ? [words.sources] : []),
  ];
  return [
    [words.labels.version, tool.tool_ref],
    [words.labels.runtime, runtime],
    [words.labels.dependencies, dependencies],
    [words.labels.embedding, modelUse],
    [words.labels.reads, reads.length === 0 ? words.onlyParameters : listed(reads, words.and)],
    [words.labels.limits, limits],
    // The SDK the server sends, when this request also asks about it (design T-1 (a)).
    ...(tool.sdk === undefined || tool.sdk === null ? [] : [[words.labels.sdk, words.sdk(tool.sdk.version, tool.sdk.digest)] as DetailRow]),
  ];
}

/** Where a waiting version was asked for. */
export function requestRows(request: ToolConsentRequest, language: DescriptionLanguage = "en"): DetailRow[] {
  const words = phrases[language];
  return [
    [words.labels.library, request.library === null ? words.projectOwn : words.libraryVersion(request.library.name, request.library.version)],
    [words.labels.project, request.project_id],
    [words.labels.asked, words.asked(request.requested_at, request.thread_id)],
  ];
}

function listed(items: readonly string[], and: string): string {
  return items.length <= 1 ? items.join("") : `${items.slice(0, -1).join(", ")} ${and} ${items[items.length - 1] ?? ""}`;
}
