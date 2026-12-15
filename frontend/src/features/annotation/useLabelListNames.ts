import { useCallback } from "react";
import { readAuthoredItem } from "../../api/content/authoring/processAuthoringApi";
import { useLoad } from "../../shared/loading/useLoad";
import { createAnnotationLabelOptions, type AnnotationLabelOption } from "./annotationLabels";

export interface LabelListNames {
  readonly listName: string;
  /** The readable name of each label key. */
  readonly labels: ReadonlyMap<string, string>;
  /** What each label key means, as the list describes it. */
  readonly descriptions: ReadonlyMap<string, string>;
  /** The list's first example of each label key, for the labels that have one. */
  readonly examples: ReadonlyMap<string, string>;
  /** The data model's terms each label key attaches to; none for a label that applies to anything. */
  readonly terms: ReadonlyMap<string, readonly string[]>;
  /** The labels a span may take, in the list's order. */
  readonly options: AnnotationLabelOption[];
}

/**
 * The names of an annotation set's label list (`<item id>@<version>`; `null` for no set). `null`
 * while they load, and when the list can't be read (no access, or gone): labels then show by
 * their keys.
 */
export function useLabelListNames(labelList: string | null): LabelListNames | null {
  const load = useCallback(async (signal: AbortSignal): Promise<LabelListNames | null> => {
    if (labelList === null) {
      return null;
    }
    const item = await readAuthoredItem(labelList, signal).catch(() => null);
    if (item === null) {
      return null;
    }
    const labels = item.content?.kind === "label_list" ? item.content.definition.labels : [];
    return {
      listName: item.name,
      labels: new Map(labels.map((label) => [label.key, label.name])),
      descriptions: new Map(labels.map((label) => [label.key, label.description])),
      examples: new Map(labels.flatMap((label) => label.examples.slice(0, 1).map((example) => [label.key, example] as const))),
      terms: new Map(labels.map((label) => [label.key, label.ontology_terms])),
      options: createAnnotationLabelOptions(labels.map((label) => label.key)),
    };
  }, [labelList]);
  const { state } = useLoad(load);
  return state.status === "loaded" ? state.value : null;
}

/** What a label means, for a reader: its description, else its name, else its key. */
export function labelMeaning(labels: LabelListNames | null, key: string): string {
  return labels?.descriptions.get(key) || labels?.labels.get(key) || key;
}
