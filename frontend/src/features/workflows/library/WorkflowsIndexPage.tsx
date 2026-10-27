import { useState } from "react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router";
import type { ItemKind } from "../../../api/content/reviewDecoders";
import { NEW_ITEMS } from "./newItems";
import { useProjects } from "../../../projects/projectContext";
import { appPaths } from "../../../shared/routing/appPaths";
import AppButton from "../../../ui/buttons/AppButton";
import { buttonClassName } from "../../../ui/styles/buttonStyles";
import AskTheAgentDialog from "../../processAuthoring/agent/AskTheAgentDialog";

/**
 * `/workflows` (F36, SB-19): no library page. The sidebar lists the Workflows, the one
 * place to browse them; a Workflow's view shows its steps and, under Resources and
 * context, the items they read. This page says so and offers what can be made new.
 */
export default function WorkflowsIndexPage() {
  const { t } = useTranslation();
  const projectId = useProjects().selectedProjectId;
  const [askingNew, setAskingNew] = useState<ItemKind | null>(null);
  return (
    <div className="mx-auto max-w-3xl space-y-4 py-4">
      <h2 className="app-title text-xl font-bold">{t("sections.workflows")}</h2>
      {projectId === null ? (
        <Link to={appPaths.projects()} className="app-link text-sm underline">{t("threads.list.chooseProject")}</Link>
      ) : (
        <>
          <p className="app-text-muted text-sm">{t("workflows.index.intro")}</p>
          <section className="app-card space-y-2 p-4" aria-labelledby="workflows-new">
            <h3 id="workflows-new" className="app-title text-sm font-semibold">{t("workflows.index.new")}</h3>
            <div className="flex flex-wrap gap-2">
              {NEW_ITEMS.map((item) =>
                item.form === null ? (
                  <AppButton key={item.key} variant="secondary" size="sm" onClick={() => { setAskingNew(item.kind); }}>
                    {t(`authoring.library.new.${item.key}`)}
                  </AppButton>
                ) : (
                  <Link key={item.key} to={item.form()} className={buttonClassName("secondary", "sm")}>
                    {t(`authoring.library.new.${item.key}`)}
                  </Link>
                ),
              )}
            </div>
            <p className="app-help-text text-xs">{t("workflows.index.newHint")}</p>
          </section>
          {askingNew === null ? null : <AskTheAgentDialog projectId={projectId} subject={{ kind: "new", itemKind: askingNew, name: "" }} onClose={() => { setAskingNew(null); }} />}
        </>
      )}
    </div>
  );
}
