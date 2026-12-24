import { useTranslation } from "react-i18next";
import type { ItemKind } from "../../api/content/reviewDecoders";
import { appPaths } from "../../shared/routing/appPaths";
import AppButton from "../../ui/buttons/AppButton";
import BlockedState from "../../ui/feedback/BlockedState";
import { requirementOf } from "../../ui/feedback/requirement";
import NewThreadBlocked from "../threads/list/NewThreadBlocked";
import { editIntent, useNewThread, useThreadPreparation } from "../threads/prepare";

/**
 * The kinds whose page offers Edit (AU-7; a competency question's: PRV-187). Not the kinds with a form
 * (`itemEditForms.ts`): a prompt is changed with the agent alone.
 */
const OFFERS_EDIT: ReadonlySet<ItemKind> = new Set<ItemKind>([
  "competency_question",
  "prompt",
  "label_list",
  "step",
  "workflow",
  "tool",
  "skill",
  "artifact",
]);

/**
 * An item's action on its page (SB-16, F37): one Edit, which prepares work on this
 * exact version in the Thread view. There the user edits it by hand in its form, where it
 * has one, or with the agent. The edit starts a Thread, so it follows the tab's decision on one
 * (`useNewThread`): in DMW's own project it says it is read-only; a permission the person lacks
 * is said in words in its place, with who can give it (the image review of 25 Nov, E2-V1).
 * `label` names the target where the page shows more than one Edit, such as a board's cards.
 */
export default function ProcessItemActions({
  projectId,
  kind,
  name,
  reference,
  label,
}: {
  projectId: string;
  kind: ItemKind;
  name: string;
  reference: string;
  label?: string;
}) {
  const { t } = useTranslation();
  const preparation = useThreadPreparation();
  const newThread = useNewThread(projectId);
  if (!OFFERS_EDIT.has(kind)) {
    return null;
  }
  if (newThread.status === "coreReadOnly")
    return <NewThreadBlocked status="coreReadOnly" decision={newThread.decision} />;
  const editing = requirementOf(t, newThread.decision);
  if (editing.shown && editing.blocked !== null)
    return <BlockedState decision={editing.blocked} action={t("authoring.item.editing")} />;
  return (
    <div className="flex flex-wrap items-center gap-2">
      <AppButton
        variant="primary"
        size="sm"
        title={t("authoring.item.editHint")}
        requires={newThread.decision}
        onClick={() => {
          preparation.prepare(editIntent(projectId, { itemKind: kind, name, reference }, appPaths.item(reference)));
        }}
      >
        {label ?? t("authoring.item.edit")}
      </AppButton>
    </div>
  );
}
