import { useCallback } from "react";
import { readAuthoredItem } from "../../../api/content/authoring/processAuthoringApi";
import { readAttachedChoices } from "../../../api/content/searchApi";
import { useLoad, type LoadState } from "../../../shared/loading/useLoad";
import { facetsOf, type AttachedFacet } from "./attachedFilter";

export interface AttachedFilterChoices {
  /** The data classes attached to the project's documents, the most developed first. */
  readonly kinds: readonly string[];
  readonly facets: readonly AttachedFacet[];
}

/**
 * What the project's filters can name (F88), with each label by its name in its label list.
 * A list that can't be read leaves its labels named by their keys.
 */
export function useAttachedChoices(projectId: string): { readonly state: LoadState<AttachedFilterChoices>; readonly reload: () => void } {
  const load = useCallback(async (signal: AbortSignal): Promise<AttachedFilterChoices> => {
    const choices = await readAttachedChoices(projectId, signal);
    const lists = [...new Set(choices.labels.map((label) => label.labelList))];
    const read = await Promise.all(lists.map((list) => readAuthoredItem(list, signal).catch(() => null)));
    const names = new Map<string, string>();
    for (const item of read) {
      if (item?.content?.kind !== "label_list") continue;
      for (const label of item.content.definition.labels) names.set(`${item.itemId}#${label.key}`, label.name);
    }
    return { kinds: choices.kinds.map((kind) => kind.kind), facets: facetsOf(choices, names) };
  }, [projectId]);
  return useLoad(load);
}
