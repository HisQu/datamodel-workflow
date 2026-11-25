import { useId } from "react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router";
import { NEW_ITEMS } from "./newItems";
import { useProjects } from "../../../projects/projectContext";
import { appPaths } from "../../../shared/routing/appPaths";
import AppButton from "../../../ui/buttons/AppButton";
import BlockedState from "../../../ui/feedback/BlockedState";
import { requirementOf } from "../../../ui/feedback/requirement";
import { useHerePath, useNewThread, useThreadPreparation } from "../../threads/prepare";

/**
 * `/workflows` (F36, SB-19): no library page. The sidebar lists the Workflows, the one
 * place to browse them; a Workflow's view shows its steps and, under Resources and
 * context, the items they read. This page says so and offers what can be made new: "New …"
 * prepares it in the Thread view, by hand in its form where it has one or with the agent (F37).
 * A permission the person lacks is said once for all of them, in words, with who can give it
 * (GS-8; the image review of 25 Nov, E2-V1); in DMW's own project the preparation asks where to make it.
 */
export default function WorkflowsIndexPage() {
  const { t } = useTranslation();
  const headingId = useId();
  const projectId = useProjects().selectedProjectId;
  const preparation = useThreadPreparation();
  const here = useHerePath();
  const newThread = useNewThread(projectId);
  const making = newThread.status === "notPermitted" ? requirementOf(t, newThread.decision) : null;
  const locked = making?.shown === true ? making.blocked : null;
  return (
    <div className="mx-auto max-w-3xl space-y-4 py-4">
      <h2 className="app-title text-xl font-bold">{t("sections.workflows")}</h2>
      {projectId === null ? (
        <Link to={appPaths.projects()} className="app-link text-sm underline">{t("projects.needed.title")}</Link>
      ) : (
        <>
          <p className="app-text-muted text-sm">{t("workflows.index.intro")}</p>
          <section className="app-card space-y-2 p-4" aria-labelledby={headingId}>
            <h3 id={headingId} className="app-title text-sm font-semibold">{t("workflows.index.new")}</h3>
            {locked !== null ? <BlockedState decision={locked} action={t("workflows.index.making")} /> : (
              <div className="flex flex-wrap gap-2">
                {NEW_ITEMS.map((item) => (
                  <AppButton key={item.key} variant="secondary" size="sm" requires={newThread.status === "notPermitted" ? newThread.decision : undefined} onClick={() => { preparation.prepare({ kind: "author", projectId, returnTo: here, itemKind: item.kind, draft: null, name: "" }); }}>
                    {t(`authoring.library.new.${item.key}`)}
                  </AppButton>
                ))}
              </div>
            )}
          </section>
        </>
      )}
    </div>
  );
}
