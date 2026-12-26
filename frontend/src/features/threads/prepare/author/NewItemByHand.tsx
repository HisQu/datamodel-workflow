import { useTranslation } from "react-i18next";
import type { ItemKind } from "../../../../api/content/reviewDecoders";
import { useProjectName } from "../../../../projects/projectContext";
import { EDIT_FORMS, hasNewForm, NewItemForm, WithAuthoringOptions } from "../../../processAuthoring";
import { NewWorkflowEditor } from "../../../workflows";

interface NewItemByHandProps {
  readonly itemKind: ItemKind;
  readonly projectId: string;
}

/**
 * A new item's form in the preparation (F37), as an edit by hand shows its editor: the form, title and introduction of
 * the item's `/workflows/new/…` page. It saves as that page does, into a change set whose review it then links.
 */
export default function NewItemByHand({ itemKind, projectId }: NewItemByHandProps) {
  const { t } = useTranslation();
  const project = useProjectName(projectId) ?? "";
  if (itemKind !== "workflow" && !hasNewForm(itemKind)) return null;
  const texts = itemKind === "workflow" ? null : EDIT_FORMS[itemKind].texts;
  return (
    <section className="space-y-3">
      <header className="space-y-1">
        <h3 className="app-title font-semibold">
          {texts === null ? t("workflows.edit.newTitle") : t(`${texts}.newTitle`)}
        </h3>
        <p className="app-text-muted text-sm">
          {texts === null ? t("workflows.edit.newIntro", { project }) : t(`${texts}.intro`, { project })}
        </p>
      </header>
      <WithAuthoringOptions projectId={projectId}>
        {(formProjectId, options) =>
          itemKind === "workflow" ? (
            <NewWorkflowEditor projectId={formProjectId} options={options} />
          ) : (
            <NewItemForm item={{ kind: itemKind }} projectId={formProjectId} options={options} />
          )
        }
      </WithAuthoringOptions>
    </section>
  );
}
