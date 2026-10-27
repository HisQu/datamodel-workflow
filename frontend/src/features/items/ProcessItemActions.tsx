import { useTranslation } from "react-i18next";
import { Link } from "react-router";
import type { ItemKind } from "../../api/content/reviewDecoders";
import { appPaths } from "../../shared/routing/appPaths";
import { editIntent, useThreadPreparation } from "../threads/prepare";
import AppButton from "../../ui/buttons/AppButton";
import { buttonClassName } from "../../ui/styles/buttonStyles";

/** Kinds with a form for their next version (AU-4, AU-5). */
const FORM_KINDS: ReadonlySet<ItemKind> = new Set<ItemKind>(["step", "artifact", "label_list"]);
/** Kinds the process library holds (AU-7): each has "Ask the agent". */
const PROCESS_KINDS: ReadonlySet<ItemKind> = new Set<ItemKind>(["prompt", "label_list", "step", "workflow", "tool", "skill", "artifact"]);

/**
 * A process item's actions on its page (AU-5, AU-7): Edit, a draft of the next version in
 * the step or artifact form, or a Workflow's graph in edit mode; and Ask the agent.
 */
export default function ProcessItemActions({ projectId, kind, name, reference }: { projectId: string; kind: ItemKind; name: string; reference: string }) {
  const { t } = useTranslation();
  const preparation = useThreadPreparation();
  if (!PROCESS_KINDS.has(kind)) {
    return null;
  }
  const editPath = FORM_KINDS.has(kind) ? appPaths.itemEdit(reference) : kind === "workflow" ? appPaths.workflowEdit(reference) : null;
  return (
    <div className="flex flex-wrap items-center gap-2">
      {editPath === null ? null : (
        <Link to={editPath} className={buttonClassName("primary", "sm")} title={t("authoring.item.editHint")}>
          {t("authoring.item.edit")}
        </Link>
      )}
      <AppButton variant="secondary" size="sm" onClick={() => { preparation.prepare(editIntent(projectId, { itemKind: kind, name, reference }, appPaths.item(reference))); }}>{t("authoring.ask.button")}</AppButton>
      {editPath === null ? <span className="app-help-text text-xs">{t("authoring.item.agentOnly")}</span> : null}
    </div>
  );
}
