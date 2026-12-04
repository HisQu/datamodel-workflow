/**
 * The one seam between the regest view and the app that shows it (M4 P7). The view owns how a regest reads: its
 * cards, marks, levels, clauses, conclusions and entity groups. The app owns its own parts (buttons, chips, the marked
 * text and its bars), its words for terms and segments, its reads from its server and its chat; it hands them over once,
 * with `provideRegestHost`, before the view first renders. DMW provides its own (`features/sources/document/regestHost`);
 * the package's demo and tests provide plain stand-ins (`demo/demoHost`). The view's files import these names from
 * here, never from the app, so a part keeps its one owner in the app.
 */
import type { ButtonHTMLAttributes, ComponentProps, ReactNode } from "react";
import type { AboxViewProfile } from "./statements/statementModel";

/** A term's label in one language (`null`: untagged). */
export interface TermLabel {
  readonly text: string;
  readonly language: string | null;
}

/** A label chosen for a reader's language. */
export interface LocalizedValue {
  value: string;
  language?: string;
}

/** What the view needs of a data-model term: its labels and parents. */
export interface TermCard {
  readonly iri: string;
  readonly labels: readonly TermLabel[];
  readonly parents: readonly string[];
}

/** A data-model version's terms, by IRI. */
export type TermCards = ReadonlyMap<string, TermCard>;

/** One span a statement rests on: document-wide code points in `segment` (`<document>@<version>`). */
export interface InstanceEvidence {
  readonly segment: string;
  readonly segmentIri: string;
  readonly start: number;
  readonly end: number;
  readonly quote: string;
}

/** One statement: its triples (N-Triples lines) and the spans that say it. */
export interface InstanceStatement {
  readonly number: number;
  readonly iri: string;
  readonly note: string;
  readonly triples: readonly string[];
  readonly evidence: readonly InstanceEvidence[];
}

/** One result's statements and the data-model version (`<collection>@<commit>`) they were written against. */
export interface AcceptedResult {
  readonly source: string;
  readonly model: string;
  readonly statements: readonly InstanceStatement[];
}

/** Where one of a statement's anchors landed in the text (`dmw-regest-view/2`). */
export interface RegestAnchor {
  readonly target?: string | null;
  readonly source?: string | null;
  readonly start?: number | null;
  readonly end?: number | null;
  readonly quote?: string | null;
  readonly status?: "placed" | "missing" | "invalid" | "ambiguous";
}

/** A part of a text, in code points of the whole text. */
export interface DocumentSegment {
  readonly segmentPath: string;
  readonly segmentType: string;
  readonly text: string;
  readonly start: number;
  readonly end: number;
  readonly displayKey?: string;
  readonly continuation?: true;
}

/** A source text of `dmw-regest-view/2`: the whole text has no parents. */
export interface RegestSource {
  readonly key: string;
  readonly text: string;
  readonly start: number | null;
  readonly end: number | null;
  readonly parents: readonly string[];
  readonly kind?: string | null;
  readonly ordinal?: number | null;
  readonly segment_path?: string | null;
}

export interface DocumentVersionRef {
  readonly documentId: string;
  readonly version: string;
}

/** The text the view draws on. */
export interface ViewDocument {
  readonly ref: DocumentVersionRef;
  readonly fullText: string;
  readonly segments: readonly DocumentSegment[];
  readonly metadata: Readonly<Record<string, string>>;
}

/** Words that support something said about the text, drawn as a labelled bar under them. */
export interface EvidenceMark {
  readonly key: string;
  readonly start: number;
  readonly end: number;
  readonly segmentPath?: string;
  readonly label?: string;
  readonly tone?: string;
  readonly colour?: string;
  /** How its bar is drawn: a line (the default), or a bracket for a passage read as a whole, such as a clause (A5). */
  readonly shape?: "bracket";
}

/** Which evidence shows highlighted, and how pointing at or choosing it is followed, on the words and the cards alike. */
export interface EvidenceFocus {
  readonly highlighted: ReadonlySet<string>;
  readonly selected: ReadonlySet<string>;
  readonly onPoint: (keys: readonly string[] | null) => void;
  readonly onSelect: (keys: readonly string[]) => void;
}

/** What a question to the app's agent points at. */
export interface ChatReference {
  readonly reference: string;
  readonly name: string;
  readonly quote: string | null;
}

/** The view bound to a release (`generic`: none; `unreadable`: one that could not be read). */
export type ViewRead =
  | { readonly kind: "generic" }
  | { readonly kind: "bound"; readonly reference: string; readonly profile: AboxViewProfile }
  | { readonly kind: "unreadable" };

/** The views of a page's releases, by data-model commit, and the project's current one (`undefined` while it loads). */
export interface AboxViews {
  readonly releases: ReadonlyMap<string, ViewRead>;
  readonly current: ViewRead | undefined;
}

/** What the view hands the app's marked text: the text, its parts' names, heads and asides, and the marks. */
export interface MarkedTextProps {
  readonly projected: boolean;
  readonly names: ReadonlyMap<string, string>;
  readonly paths: ReadonlyMap<string, string> | undefined;
  readonly heads: ReadonlyMap<string, ReactNode>;
  readonly document: ViewDocument;
  readonly showEntityAnnotations: boolean;
  readonly evidence: (EvidenceFocus & { readonly marks: readonly EvidenceMark[] }) | null;
  readonly asides: ReadonlyMap<string, ReactNode> | undefined;
  /** Whether each part's head and text stay at the top while its cards are read (#261); absent, they scroll. */
  readonly pinned?: boolean;
}

export type ButtonVariant = "primary" | "secondary" | "danger" | "dangerSolid" | "ghost";
export type ButtonSize = "xs" | "sm" | "md";
export type ChipTone = "neutral" | "info" | "success" | "warning" | "danger";
export type ChipSize = "compact" | "small" | "regular";

export interface SegmentOption<K extends string> {
  readonly key: K;
  readonly label: ReactNode;
  readonly title?: string;
  readonly disabled?: boolean;
}

export interface SegmentedControlProps<K extends string> {
  label: string;
  options: readonly SegmentOption<K>[];
  selected: K | null;
  onSelect: (key: K) => void;
  size?: "small" | "regular";
  fill?: boolean;
  className?: string;
}

export interface AppButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: ButtonVariant;
  size?: ButtonSize;
}

export interface IconButtonProps extends ComponentProps<"button"> {
  label: string;
}

export interface ChipProps {
  tone?: ChipTone;
  size?: ChipSize;
  title?: string;
  icon?: ReactNode;
  className?: string;
  children: ReactNode;
}

export interface OptionLabelProps {
  align?: "center" | "start";
  size?: "regular" | "small";
  className?: string;
  children: ReactNode;
}

/** What the app gives the view. */
export interface RegestHost {
  readonly AppButton: (props: AppButtonProps) => ReactNode;
  readonly IconButton: (props: IconButtonProps) => ReactNode;
  readonly Chip: (props: ChipProps) => ReactNode;
  readonly OptionLabel: (props: OptionLabelProps) => ReactNode;
  readonly SegmentedControl: <K extends string>(props: SegmentedControlProps<K>) => ReactNode;

  readonly classNames: (...classes: Array<string | false | null | undefined>) => string;
  readonly chipClassName: (tone?: ChipTone, size?: ChipSize) => string;
  readonly sentenceCase: (words: string) => string;
  readonly orderedLabels: (labels: readonly TermLabel[], preferredLanguage: string) => LocalizedValue[];
  readonly termName: (iri: string, cards: TermCards | null, language: string) => string;
  readonly segmentDisplayName: (segmentPath: string) => string;
  readonly formatCalendarDate: (year: number, month: number | null, day: number | null, language: string | undefined) => string;
  readonly readableTriple: (line: string) => string;
  readonly displayKeyOf: (part: Pick<DocumentSegment, "segmentPath" | "displayKey">) => string;
  readonly partitionDisplaySources: (sources: readonly (DocumentSegment & { readonly parents: readonly string[] })[]) => DocumentSegment[];
  readonly documentOfSegmentRef: (text: string) => string | null;
  readonly formatDocumentVersionRef: (reference: DocumentVersionRef) => string;
  readonly parseNTriple: (line: string) => RdfTriple | null;
  readonly useStoredString: (storageKey: string) => string | null;
  readonly setStoredString: (storageKey: string, value: string | null) => void;
}

export type RdfTerm =
  | { readonly kind: "iri"; readonly iri: string }
  | { readonly kind: "blank"; readonly label: string }
  | { readonly kind: "literal"; readonly text: string; readonly language: string | null };

export interface RdfTriple {
  readonly subject: RdfTerm;
  readonly predicate: string;
  readonly object: RdfTerm;
}

/** A JSON object, as a profile's fields are read. */
export type JsonObject = Readonly<Record<string, unknown>>;

export const RDF_TYPE = "http://www.w3.org/1999/02/22-rdf-syntax-ns#type";

let provided: RegestHost | null = null;

/** Hands the app's parts to the view, once, before it first renders. */
export function provideRegestHost(host: RegestHost): void {
  provided = host;
}

/** The app's host, as the view's parts (`parts.tsx`) and helpers read it. */
export function host(): RegestHost {
  if (provided === null) throw new Error("The regest view's host is not provided (provideRegestHost).");
  return provided;
}

// The app's helpers, as the view's files use them; its parts are in parts.tsx.
export const classNames = (...classes: Array<string | false | null | undefined>) => host().classNames(...classes);
export const chipClassName = (tone?: ChipTone, size?: ChipSize) => host().chipClassName(tone, size);
export const sentenceCase = (words: string) => host().sentenceCase(words);
export const orderedLabels = (labels: readonly TermLabel[], language: string) => host().orderedLabels(labels, language);
export const termName = (iri: string, cards: TermCards | null, language: string) => host().termName(iri, cards, language);
export const segmentDisplayName = (segmentPath: string) => host().segmentDisplayName(segmentPath);
export const formatCalendarDate = (year: number, month: number | null, day: number | null, language: string | undefined) => host().formatCalendarDate(year, month, day, language);
export const readableTriple = (line: string) => host().readableTriple(line);
export const displayKeyOf = (part: Pick<DocumentSegment, "segmentPath" | "displayKey">) => host().displayKeyOf(part);
export const partitionDisplaySources = (sources: readonly (DocumentSegment & { readonly parents: readonly string[] })[]) => host().partitionDisplaySources(sources);
export const documentOfSegmentRef = (text: string) => host().documentOfSegmentRef(text);
export const formatDocumentVersionRef = (reference: DocumentVersionRef) => host().formatDocumentVersionRef(reference);
export const parseNTriple = (line: string) => host().parseNTriple(line);
export const useStoredString = (storageKey: string) => host().useStoredString(storageKey);
export const setStoredString = (storageKey: string, value: string | null) => { host().setStoredString(storageKey, value); };

/** Whether a value is a JSON object: a profile's fields are read with it before any app hosts the view, so it needs none. */
export const isJsonObject = (value: unknown): value is JsonObject => typeof value === "object" && value !== null && !Array.isArray(value);
