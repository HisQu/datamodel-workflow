import { useTranslation } from "react-i18next";
import type { ItemKind } from "../../api/content/reviewDecoders";
import { appPaths } from "../../shared/routing/appPaths";
import AppButton from "../../ui/buttons/AppButton";
import NewThreadBlocked from "../threads/list/NewThreadBlocked";
import { editIntent, useNewThread, useThreadPreparation } from "../threads/prepare";

/** Kinds the process library holds (AU-7). */
const PROCESS_KINDS: ReadonlySet<ItemKind> = new Set<ItemKind>(["prompt", "label_list", "step", "workflow", "tool", "skill", "artifact"]);

/**
 * A process item's action on its page (SB-16, F37): one Edit, which prepares work on this
 * exact version in the Thread view. There the user edits it by hand in its form, where it
 * has one, or with the agent. The edit starts a Thread, so it follows the tab's decision on one
 * (`useNewThread`): in DMW's own project it says it is read-only; a missing permission locks Edit
 * with what would open it.
 */
export default function ProcessItemActions({ projectId, kind, name, reference }: { projectId: string; kind: ItemKind; name: string; reference: string }) {
  const { t } = useTranslation();
  const preparation = useThreadPreparation();
  const newThread = useNewThread(projectId);
  if (!PROCESS_KINDS.has(kind)) {
    return null;
  }
  if (newThread.status === "coreReadOnly") return <NewThreadBlocked status="coreReadOnly" decision={newThread.decision} />;
  return (
    <div className="flex flex-wrap items-center gap-2">
      <AppButton variant="primary" size="sm" title={t("authoring.item.editHint")} requires={newThread.decision} onClick={() => { preparation.prepare(editIntent(projectId, { itemKind: kind, name, reference }, appPaths.item(reference))); }}>
        {t("authoring.item.edit")}
      </AppButton>
    </div>
  );
}
