import { useCallback, useState } from "react";
import { useTranslation } from "react-i18next";
import { AddToChangeSet } from "../../../processAuthoring";
import { useLoad } from "../../../../shared/loading/useLoad";
import { newItemId } from "../../../../shared/references/itemIds";
import type { Decision } from "../../../../api/access/decisions";
import LoadStatus from "../../../../ui/feedback/LoadStatus";
import { requirementOf } from "../../../../ui/feedback/requirement";
import Field from "../../../../ui/forms/Field";
import { FORM_SELECT_CLASS } from "../../../../ui/styles/formStyles";
import { documentViewCommit, readDocumentViewChoice, type DocumentViewChoice } from "./documentViewChoice";

/**
 * Project › General › Document view (document-view.md DV-2): the generic view or one of the
 * project's view artifacts, shown automatically on its documents once merged (IM-DOCUMENTS, "The
 * view is the project's plug-in"). The choice goes through the ordinary change set; the save
 * appears only once the choice differs from what is bound. Who may not propose changes reads the
 * current choice in the disabled control, with the shared requirement's reason under it, not a
 * form to ask for the right: reading the settings needs nothing more.
 */
export default function DocumentViewField({ projectId, decision }: { projectId: string; decision: Decision }) {
  const { t } = useTranslation();
  const load = useCallback((signal: AbortSignal) => readDocumentViewChoice(projectId, signal), [projectId]);
  const { state, reload } = useLoad(load);
  if (state.status !== "loaded")
    return <LoadStatus state={state} loadingLabel={t("common.loading")} onRetry={reload} />;
  // A project with no view to choose and none bound has nothing to set here.
  if (state.value.views.length === 0 && state.value.bound === null) return null;
  const requirement = requirementOf(t, decision);
  if (!requirement.shown) return null;
  return <DocumentViewChooser projectId={projectId} choice={state.value} refused={requirement.reason} />;
}

/** `refused`: why the person may not change the view, `null` where they may. */
function DocumentViewChooser({
  projectId,
  choice,
  refused,
}: {
  projectId: string;
  choice: DocumentViewChoice;
  refused: string | null;
}) {
  const { t } = useTranslation();
  const [chosen, setChosen] = useState<string | null>(choice.bound);
  // Bindings made for a project without any get their ID once, so a save tried again commits the same item.
  const [newBindingsId] = useState(() => newItemId());
  // A binding whose view is gone, or no view, is named as such and can be cleared to Generic.
  const unavailable = choice.bound !== null && !choice.views.some((view) => view.itemId === choice.bound);
  const name =
    chosen === null
      ? t("projects.settings.documentView.generic")
      : (choice.views.find((view) => view.itemId === chosen)?.name ?? t("projects.settings.documentView.unavailable"));
  const commits = useCallback(
    () => [documentViewCommit(projectId, newBindingsId, chosen, t("projects.settings.documentView.bindingsName"))],
    [projectId, newBindingsId, chosen, t],
  );
  return (
    <section className="space-y-3">
      <Field label={t("projects.settings.documentView.label")} {...(refused === null ? {} : { hint: refused })}>
        {(control) => (
          <select
            {...control}
            className={FORM_SELECT_CLASS}
            value={chosen ?? ""}
            disabled={refused !== null}
            onChange={(event) => {
              setChosen(event.target.value === "" ? null : event.target.value);
            }}
          >
            <option value="">{t("projects.settings.documentView.generic")}</option>
            {unavailable ? (
              <option value={choice.bound}>{t("projects.settings.documentView.unavailable")}</option>
            ) : null}
            {choice.views.map((view) => (
              <option key={view.itemId} value={view.itemId}>
                {view.name}
              </option>
            ))}
          </select>
        )}
      </Field>
      {chosen === choice.bound ? null : (
        <AddToChangeSet
          projectId={projectId}
          defaultTitle={t("projects.settings.documentView.changeTitle", { view: name })}
          commits={commits}
          blockedBy={null}
        />
      )}
    </section>
  );
}
