import { LABEL_TEXT_FIELDS, translatedLabelText } from "../../../api/content/authoring/labelTexts";
import type { LabelListContent } from "../../../api/content/authoring/processContentDecoders";
import type { ConflictFinding } from "../../../api/content/reviewDecoders";

/**
 * A label list in review (curation-ui.md CU-4), pure. Labels are compared by key, so a
 * renamed display name is a change, not a removal; so is a text its readers in another
 * language get. A label that links a term the change set removes or renames needs a decision:
 * point it at the renamed term, or drop the link.
 */

type Label = LabelListContent["labels"][number];
const LABEL_FIELDS = ["key", "name", "description", "guidelines", "examples", "ontology_terms"] as const;

/** One thing the list or a label says: in its own words (`language` is `null`) or in one more language. */
interface Said {
  readonly field: (typeof LABEL_FIELDS)[number] | "order";
  readonly language: string | null;
  /** `null` where it says nothing; a translation that says nothing leaves its readers the own words. */
  readonly value: string | readonly string[] | null;
}

export interface FieldChange extends Omit<Said, "value"> {
  readonly before: Said["value"];
  readonly after: Said["value"];
}

/** The list itself (`key` is `null`) or one of its labels: new, gone or changed, with all that says so. */
export interface PartChange {
  readonly key: string | null;
  readonly kind: "added" | "removed" | "changed";
  readonly name: string;
  readonly fields: readonly FieldChange[];
}

export interface LabelListDiff {
  /** The list's own texts and its labels' order, then each label added, removed or changed. */
  readonly parts: readonly PartChange[];
  readonly unchangedCount: number;
}

/** What `list` says of itself. */
function listSays(list: LabelListContent): Said[] {
  const own = (["name", "description"] as const).map((field) => ({
    field,
    language: null,
    value: list[field] || null,
  }));
  const translated = Object.entries(list.translations ?? {}).flatMap(([language, { name, description }]) => [
    { field: "name" as const, language, value: name },
    { field: "description" as const, language, value: description },
  ]);
  return [...own, ...translated];
}

/** What `list` says of `label`. */
function labelSays(list: LabelListContent, label: Label): Said[] {
  const own = LABEL_FIELDS.map((field) => ({
    field,
    language: null,
    value: label[field].length === 0 ? null : label[field],
  }));
  const translated = Object.keys(list.translations ?? {}).flatMap((language) =>
    LABEL_TEXT_FIELDS.map((field) => ({
      field,
      language,
      value: translatedLabelText(list, language, label.key, field) ?? null,
    })),
  );
  return [...own, ...translated];
}

function changesOf(before: readonly Said[], after: readonly Said[]): FieldChange[] {
  const at = (said: readonly Said[], { field, language }: Said) =>
    said.find((entry) => entry.field === field && entry.language === language);
  return [...after, ...before.filter((entry) => at(after, entry) === undefined)]
    .map((entry) => ({
      field: entry.field,
      language: entry.language,
      before: at(before, entry)?.value ?? null,
      after: at(after, entry)?.value ?? null,
    }))
    .filter((change) => JSON.stringify(change.before) !== JSON.stringify(change.after));
}

/** What differs between two versions; `null` for a side that does not exist. */
export function labelListDiff(before: LabelListContent | null, after: LabelListContent | null): LabelListDiff {
  const labelIn = (list: LabelListContent | null, key: string) =>
    list?.labels.find((label) => label.key === key) ?? null;
  const part = <T extends { readonly name: string }>(
    key: string | null,
    old: T | null,
    now: T | null,
    changes: readonly FieldChange[],
  ): PartChange[] => {
    const kind = old === null ? "added" : now === null ? "removed" : "changed";
    // The row of a new or a gone part is titled with its name.
    const fields =
      kind === "changed" ? changes : changes.filter((change) => change.field !== "name" || change.language !== null);
    const name = (now ?? old)?.name ?? "";
    return kind === "changed" && fields.length === 0 ? [] : [{ key, kind, name, fields }];
  };
  const labels = [
    ...(after?.labels ?? []),
    ...(before?.labels ?? []).filter(({ key }) => labelIn(after, key) === null),
  ];
  const labelParts = labels.flatMap(({ key }) => {
    const [old, now] = [labelIn(before, key), labelIn(after, key)];
    const said = (list: LabelListContent | null, label: Label | null) =>
      list === null || label === null ? [] : labelSays(list, label);
    return part(key, old, now, changesOf(said(before, old), said(after, now)));
  });
  const shared = (list: LabelListContent | null, other: LabelListContent | null) =>
    (list?.labels ?? []).filter(({ key }) => labelIn(other, key) !== null);
  const [was, is] = [shared(before, after), shared(after, before)];
  const names = (kept: readonly Label[]) => kept.map((label) => label.name);
  // Names that repeat, or that changed so that both orders read alike, are told apart by their keys.
  const namesTell =
    [was, is].every((kept) => new Set(names(kept)).size === kept.length) &&
    names(was).join("\n") !== names(is).join("\n");
  const inOrder = (kept: readonly Label[]) =>
    namesTell ? names(kept) : kept.map((label) => `${label.name} (${label.key})`);
  const reordered: FieldChange[] = is.some((label, index) => label.key !== was[index]?.key)
    ? [{ field: "order", language: null, before: inOrder(was), after: inOrder(is) }]
    : [];
  const listChanges = changesOf(before === null ? [] : listSays(before), after === null ? [] : listSays(after));
  const of = (kind: PartChange["kind"]) => labelParts.filter((change) => change.kind === kind);
  return {
    parts: [
      ...part(null, before, after, [...listChanges, ...reordered]).filter((change) => change.fields.length > 0),
      ...of("added"),
      ...of("removed"),
      ...of("changed"),
    ],
    unchangedCount: is.length - of("changed").length,
  };
}

export interface BrokenLink {
  readonly labelKey: string;
  readonly labelName: string;
  /** The linked term the change set removes or renames. */
  readonly term: string;
  /** Where the conflict check says it went, if it was renamed. */
  readonly renamedTo: string | null;
}

/** Links of the head's labels to terms the change set removes or renames, from the conflict check. */
export function brokenLinks(
  after: LabelListContent | null,
  itemId: string,
  findings: readonly ConflictFinding[],
): readonly BrokenLink[] {
  const gone = new Map<string, string | null>();
  for (const finding of findings) {
    if (
      finding.item?.itemId === itemId &&
      finding.term !== null &&
      (finding.termChangeKinds.includes("removed") || finding.termChangeKinds.includes("renamed"))
    ) {
      gone.set(finding.term, finding.renamedTo);
    }
  }
  return (after?.labels ?? []).flatMap((label) =>
    label.ontology_terms
      .filter((term) => gone.has(term))
      .map((term) => ({ labelKey: label.key, labelName: label.name, term, renamedTo: gone.get(term) ?? null })),
  );
}

/**
 * The label list's stored definition with one link re-targeted (`replacement` an IRI) or
 * dropped (`null`). Works on the definition as stored, so fields the web app does not
 * know (its lifecycle) stay.
 */
export function relinkedDefinition<T extends { readonly labels: readonly Label[] }>(
  definition: T,
  link: BrokenLink,
  replacement: string | null,
): T {
  return {
    ...definition,
    labels: definition.labels.map((label) => {
      if (label.key !== link.labelKey) {
        return label;
      }
      const terms = label.ontology_terms.flatMap((term) =>
        term !== link.term ? [term] : replacement === null ? [] : [replacement],
      );
      return { ...label, ontology_terms: [...new Set(terms)] };
    }),
  };
}
