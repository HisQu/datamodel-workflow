import { useCallback } from "react";
import { itemLifecycle } from "../../api/content/itemLifecycle";
import { itemIdOf } from "../../api/content/processDefinitions";
import { useLoad } from "../../shared/loading/useLoad";
import { readCurrentItem } from "./currentItem";
import ItemLifecycleBadge from "./ItemLifecycleBadge";

/**
 * The lifecycle an item has now in the project, whichever of its versions a page shows: a
 * retired one's old address still says so and links what replaces it (#251, PG-6), as the
 * start check reads the current word. Nothing while it is read, or where it is active.
 */
export default function CurrentItemLifecycle({ projectId, reference }: { projectId: string; reference: string }) {
  const load = useCallback(
    (signal: AbortSignal) => readCurrentItem(projectId, itemIdOf(reference), signal),
    [projectId, reference],
  );
  const { state } = useLoad(load);
  const current = state.status === "loaded" ? state.value : null;
  return current === null ? null : (
    <ItemLifecycleBadge projectId={projectId} lifecycle={itemLifecycle(current.definition)} />
  );
}
