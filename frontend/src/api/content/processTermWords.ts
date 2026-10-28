import i18n, { type TFunction } from "i18next";
import { requestJson } from "../http/httpClient";
import { readArray, readNullableString, readObject, readString, readStringRecord } from "../http/jsonDecoding";

/**
 * The words of the DMW process ontology's terms, as the server serves them from
 * `dmw-process.ttl` (V23, AR-07): each term's labels and definitions, and the class of each
 * item kind and step kind. The web app keeps no copy. It reads them once and holds them in
 * i18next as two namespaces keyed by IRI, so a view names a term in the user's language with
 * English as the fallback, and re-renders when they arrive (`bindI18nStore: "added"`).
 * `RequireSession` reads them once signed in; before they arrive, a caller shows its own fallback.
 */

export interface TaggedText {
  readonly text: string;
  readonly language: string | null;
}

export interface ProcessTermWords {
  readonly iri: string;
  readonly labels: readonly TaggedText[];
  readonly definitions: readonly TaggedText[];
}

export interface ProcessTerms {
  readonly core: string;
  readonly terms: readonly ProcessTermWords[];
  readonly itemKinds: Readonly<Record<string, string>>;
  readonly stepKinds: Readonly<Record<string, string>>;
}

const LABELS = "processTermLabels";
const DEFINITIONS = "processTermDefinitions";
const BY_IRI = { keySeparator: false, nsSeparator: false } as const;

let kindClasses: Pick<ProcessTerms, "itemKinds" | "stepKinds"> = { itemKinds: {}, stepKinds: {} };
let loading: Promise<void> | null = null;

export function readProcessTerms(value: unknown): ProcessTerms {
  const body = readObject(value, "process terms");
  const readTexts = (item: unknown) => {
    const text = readObject(item, "tagged text");
    return { text: readString(text, "text"), language: readNullableString(text, "language") };
  };
  return {
    core: readString(body, "core"),
    terms: readArray(body["terms"], "process terms", (item) => {
      const term = readObject(item, "process term");
      return {
        iri: readString(term, "iri"),
        labels: readArray(term["labels"], "labels", readTexts),
        definitions: readArray(term["definitions"], "definitions", readTexts),
      };
    }),
    itemKinds: readStringRecord(body, "item_kinds"),
    stepKinds: readStringRecord(body, "step_kinds"),
  };
}

/** Holds the served words; a language-less text counts as English. */
export function holdProcessTerms(terms: ProcessTerms): void {
  kindClasses = { itemKinds: terms.itemKinds, stepKinds: terms.stepKinds };
  for (const [namespace, texts] of [
    [LABELS, (term: ProcessTermWords) => term.labels],
    [DEFINITIONS, (term: ProcessTermWords) => term.definitions],
  ] as const) {
    const byLanguage = new Map<string, Record<string, string>>();
    for (const term of terms.terms) {
      for (const { text, language } of texts(term)) {
        const bundle = byLanguage.get(language ?? "en") ?? {};
        bundle[term.iri] = text;
        byLanguage.set(language ?? "en", bundle);
      }
    }
    for (const [language, bundle] of byLanguage) i18n.addResourceBundle(language, namespace, bundle, true, true);
  }
}

/** Reads the words once; after a failed read, the next call tries again. */
export function loadProcessTerms(): Promise<void> {
  loading ??= requestJson({ method: "GET", path: "/content/process-terms", decodeResponse: readProcessTerms })
    .then(holdProcessTerms)
    .catch(() => {
      loading = null;
    });
  return loading;
}

/** A term's label in `t`'s language, such as "document" for `dmwp:Document`; `null` until the words arrive or for a term the ontology doesn't name. */
export function termLabel(iri: string, t: TFunction): string | null {
  return lookup(iri, LABELS, t);
}

/** A term's definition in `t`'s language; `null` as for `termLabel`. */
export function termDefinition(iri: string, t: TFunction): string | null {
  return lookup(iri, DEFINITIONS, t);
}

/** The class of an item kind (`workflow` → `dmwp:Workflow`); `null` for a kind the ontology has no class for, or before the words arrive. */
export function itemKindClass(kind: string): string | null {
  return kindClasses.itemKinds[kind] ?? null;
}

/** The class of a step definition kind (`human` → `dmwp:HumanStepDefinition`); `null` as for `itemKindClass`. */
export function stepKindClass(kind: string): string | null {
  return kindClasses.stepKinds[kind] ?? null;
}

function lookup(iri: string, namespace: string, t: TFunction): string | null {
  const text = t(iri, { ...BY_IRI, ns: namespace, defaultValue: "" });
  return text === "" ? null : text;
}
