import { useCallback } from "react";
import { useTranslation } from "react-i18next";
import { getItemVersionById } from "../../../api/content/itemsApi";
import { useLoad } from "../../../shared/loading/useLoad";
import ItemReferenceName from "../ItemReferenceName";

/** The test example a question is asked over, by its name and as a link; "a test example" while it is read, and where
 * no project says which version or the version holds it no longer. */
export default function TestExampleName({
  projectId,
  itemId,
  commit,
}: {
  readonly projectId: string | null;
  readonly itemId: string;
  readonly commit: string | null;
}) {
  const { t } = useTranslation();
  const load = useCallback(
    (signal: AbortSignal) =>
      projectId === null ? Promise.resolve(null) : getItemVersionById(projectId, itemId, commit, signal),
    [projectId, itemId, commit],
  );
  const { state } = useLoad(load);
  const example = state.status === "loaded" ? state.value : null;
  return example === null ? (
    t("authoring.question.someTestExample")
  ) : (
    <ItemReferenceName reference={example.reference} knownName={example.name} showVersion={false} />
  );
}
