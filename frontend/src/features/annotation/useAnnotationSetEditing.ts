import { useMemo, useState } from "react";
import type { AnnotationSet } from "../../api/threads/liveMessages";
import { useUnsavedDraft } from "../processAuthoring/draft/useUnsavedDraft";
import { sameAnnotations, withAnnotation, withLabel, withoutAnnotation, type NewAnnotation } from "./annotationEditing";

/**
 * What the span view needs to edit a set: the selected span, and each edit. A span is
 * named by the span view's `id`, its index in the set.
 */
export interface AnnotationSetEditor {
  readonly selectedId: string | null;
  readonly select: (id: string | null) => void;
  readonly add: (annotation: NewAnnotation) => void;
  readonly relabel: (id: string, label: string) => void;
  readonly remove: (id: string) => void;
}

export interface AnnotationSetEditing {
  readonly edited: AnnotationSet;
  /** Whether the edited set differs from the reviewed one. */
  readonly changed: boolean;
  readonly editor: AnnotationSetEditor;
  /** Back to the reviewed set: every edit dropped (F96, one Discard). */
  readonly discard: () => void;
  /** The edits went to the server, with the step's answer or to the agent: leaving no longer asks. */
  readonly markSent: () => void;
}

/**
 * A reviewed annotation set and the person's edits of it, as v1's review dialog held them;
 * `null` when nothing is reviewed. The reviewed set is frozen in the step's request, so
 * it is read once. `onEdit` runs on each change of the set. While the set differs from the
 * reviewed one, leaving asks first (`UnsavedDraftGuard`), as for every edit made in place (F96).
 */
export function useAnnotationSetEditing(reviewed: AnnotationSet | null, onEdit: () => void): AnnotationSetEditing | null {
  const [edited, setEdited] = useState(reviewed);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  // Memoised, so the span view can skip renders while the person types a comment.
  const editor = useMemo<AnnotationSetEditor | null>(() => {
    if (edited === null) {
      return null;
    }
    const change = (next: AnnotationSet) => {
      setEdited(next);
      onEdit();
    };
    return {
      selectedId,
      select: setSelectedId,
      add: (annotation) => {
        // As in v1, the new span is selected, so its label can be changed at once.
        setSelectedId(String(edited.annotations.length));
        change(withAnnotation(edited, annotation));
      },
      relabel: (id, label) => { change(withLabel(edited, Number(id), label)); },
      remove: (id) => {
        setSelectedId(null);
        change(withoutAnnotation(edited, Number(id)));
      },
    };
  }, [edited, selectedId, onEdit]);
  const changed = useMemo(() => reviewed !== null && edited !== null && !sameAnnotations(reviewed, edited), [reviewed, edited]);
  const { markSaved } = useUnsavedDraft(changed ? edited : reviewed);
  if (edited === null || editor === null) return null;
  return {
    edited,
    changed,
    editor,
    discard: () => {
      setSelectedId(null);
      setEdited(reviewed);
      onEdit();
    },
    markSent: markSaved,
  };
}
