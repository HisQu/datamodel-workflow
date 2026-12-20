import { useCallback, type ReactNode } from "react";
import { useTranslation } from "react-i18next";
import { readWorkBoard } from "../../../api/content/workItemsApi";
import { itemIdOf } from "../../../api/content/processDefinitions";
import { useProjects } from "../../../projects/projectContext";
import { useLoad } from "../../../shared/loading/useLoad";
import { appPaths } from "../../../shared/routing/appPaths";
import { WorkspaceLink } from "../../../shell/workspace";
import EmptyState from "../../../ui/feedback/EmptyState";
import LoadStatus from "../../../ui/feedback/LoadStatus";
import ListCard from "../../../ui/layout/ListCard";
import ProcessItemActions from "../ProcessItemActions";

/**
 * A work board (J-XD4 A): its columns side by side, one under the other on a narrow screen, each
 * with the project's items whose status the server derived. A card opens its item; its Edit is
 * the item page's, where an issue is resolved with its evidence. No card is moved by dragging.
 * The cards are the latest content's, so they show only under the board version they were read with;
 * if main moved on meanwhile, the page shows this version's `stored` declaration and opens the current one.
 */
export default function WorkBoardView({ reference, stored }: { reference: string; stored: ReactNode }) {
  const { t } = useTranslation();
  const projectId = useProjects().selectedProjectId;
  const load = useCallback(
    (signal: AbortSignal) =>
      projectId === null ? Promise.resolve(null) : readWorkBoard(projectId, itemIdOf(reference), signal),
    [projectId, reference],
  );
  const { state, reload } = useLoad(load);
  if (state.status !== "loaded")
    return <LoadStatus state={state} loadingLabel={t("authoring.artifactPage.loading")} onRetry={reload} />;
  if (state.value === null || projectId === null) return null;
  if (state.value.board !== reference) {
    return (
      <div className="space-y-2">
        {stored}
        <WorkspaceLink route={appPaths.item(state.value.board)} className="app-link text-sm underline">
          {t("authoring.artifactPage.openCurrent")}
        </WorkspaceLink>
      </div>
    );
  }
  return (
    <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
      {state.value.columns.map((column) => (
        <ListCard
          key={column.status}
          title={t("authoring.artifact.board.column", { name: column.name, count: column.cards.length })}
        >
          {column.cards.length === 0 ? (
            <EmptyState size="small" className="app-divider-top px-4 py-2">
              {t("authoring.artifact.board.empty")}
            </EmptyState>
          ) : (
            <ul className="app-divider-top">
              {column.cards.map((card) => (
                <li key={card.reference} className="flex flex-wrap items-start justify-between gap-2 px-4 py-2 text-sm">
                  <div className="min-w-0">
                    <WorkspaceLink route={appPaths.item(card.reference)} className="app-link">
                      {card.name}
                    </WorkspaceLink>
                    {card.description === null ? null : <p className="app-text-muted text-xs">{card.description}</p>}
                  </div>
                  <ProcessItemActions
                    projectId={projectId}
                    kind="artifact"
                    name={card.name}
                    reference={card.reference}
                    label={t("authoring.artifact.board.editCard")}
                  />
                </li>
              ))}
            </ul>
          )}
        </ListCard>
      ))}
    </div>
  );
}
