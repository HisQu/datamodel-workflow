import { useCallback } from "react";
import { labelAsRead } from "../../api/content/authoring/labelTexts";
import { readAuthoredItem } from "../../api/content/authoring/processAuthoringApi";
import { useLoad } from "../../shared/loading/useLoad";
import { createAnnotationLabelOptions, type AnnotationLabelOption } from "./annotationLabels";

export interface LabelListNames {
  readonly listName: string;
  /** The readable name of each label key. */
  readonly labels: ReadonlyMap<string, string>;
  /** What each label key means, as the list describes it. */
  readonly descriptions: ReadonlyMap<string, string>;
  /** How to use each label key, a worked case included, for the labels that give any. */
  readonly guidelines: ReadonlyMap<string, string>;
  /** The data model's terms each label key attaches to; none for a label that applies to anything. */
  readonly terms: ReadonlyMap<string, readonly string[]>;
  /** The labels a span may take, in the list's order. */
  readonly options: AnnotationLabelOption[];
}

/**
 * The names of an annotation set's label list (`<item id>@<version>`; `null` for no set), in the person's language
 * where the list has one. `null`
 * while they load, and when the list can't be read (no access, or gone): labels then show by
 * their keys.
 */
export function useLabelListNames(labelList: string | null): LabelListNames | null {
  const load = useCallback(
    async (signal: AbortSignal): Promise<LabelListNames | null> => {
      if (labelList === null) {
        return null;
      }
      const item = await readAuthoredItem(labelList, signal).catch(() => null);
      if (item === null) {
        return null;
      }
      const labels = item.content?.kind === "label_list" ? item.content.definition.labels : [];
      const shown = (label: (typeof labels)[number]) => labelAsRead(label, item.labelTexts);
      return {
        listName: item.name,
        labels: new Map(labels.map((label) => [label.key, shown(label).name])),
        descriptions: new Map(labels.map((label) => [label.key, shown(label).description])),
        guidelines: new Map(
          labels.flatMap((label) =>
            shown(label).guidelines === "" ? [] : [[label.key, shown(label).guidelines] as const],
          ),
        ),
        terms: new Map(labels.map((label) => [label.key, label.ontology_terms])),
        options: createAnnotationLabelOptions(labels.map((label) => label.key)),
      };
    },
    [labelList],
  );
  const { state } = useLoad(load);
  return state.status === "loaded" ? state.value : null;
}

/** What a label means, for a reader: its description, else its name, else its key. */
export function labelMeaning(labels: LabelListNames | null, key: string): string {
  return labels?.descriptions.get(key) || labels?.labels.get(key) || key;
}
