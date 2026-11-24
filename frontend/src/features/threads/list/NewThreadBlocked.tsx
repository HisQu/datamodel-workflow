import type { ReactNode } from "react";
import { Trans, useTranslation } from "react-i18next";
import type { Decision } from "../../../api/access/decisions";
import ProjectList from "../../../projects/list/ProjectList";
import { useProjects } from "../../../projects/projectContext";
import { useWritableProjects } from "../../../projects/writableProjects";
import BlockedState from "../../../ui/feedback/BlockedState";
import LoadStatus from "../../../ui/feedback/LoadStatus";
import { Link } from "react-router";
import { appPaths } from "../../../shared/routing/appPaths";
import type { NewThreadStatus } from "../prepare";

interface NewThreadBlockedProps {
  readonly status: Extract<NewThreadStatus, "failed" | "coreReadOnly" | "notPermitted">;
  readonly decision: Decision;
  /** Starts the same work in the project the person chooses; without it, the core points to the projects list. */
  readonly onChoose?: ((projectId: string) => void) | undefined;
}

/**
 * Why no Thread can start here, where New Thread would be (P-B, F107): the read-only DMW core
 * says so and offers, by name, the projects where the person may start, where the same work
 * then starts (`onChoose`; IM-PROJECTS, Johannes 24 Nov: DMW items are taken as the start of
 * new ones, not changed), else the projects list; a missing permission shows what is missing
 * and who can add it, with Ask (BlockedState, GS-8); a project that failed to load says so,
 * with a retry. The core's sentences are provisional until Johannes answers IM-THREADS' open point.
 */
export default function NewThreadBlocked({ status, decision, onChoose }: NewThreadBlockedProps) {
  const { t } = useTranslation();
  const projects = useProjects();
  if (status === "failed") {
    const chosen = projects.selectedProject;
    return chosen === null ? null : <LoadStatus state={chosen} loadingLabel={t("common.loading")} onRetry={projects.refreshSelectedProject} compact />;
  }
  if (status === "notPermitted") return <BlockedState decision={decision} />;
  const toProjects = (
    <p className="app-text-muted text-xs">
      <Trans i18nKey="threads.start.coreReadOnly" components={{ projects: <Link to={appPaths.projects()} className="app-link underline" /> }} />
    </p>
  );
  return onChoose === undefined ? toProjects : <WritableChoice onChoose={onChoose} fallback={toProjects} />;
}

/** The projects where the work can start, chosen by name; none: the way to the projects list (`fallback`). */
function WritableChoice({ onChoose, fallback }: { onChoose: (projectId: string) => void; fallback: ReactNode }) {
  const { t } = useTranslation();
  const { state, reload } = useWritableProjects();
  if (state.status !== "loaded") return <LoadStatus state={state} loadingLabel={t("common.loading")} onRetry={reload} compact />;
  if (state.value.length === 0) return fallback;
  return (
    <div className="space-y-2 text-sm">
      <p className="font-semibold">{t("refusals.dmw_core")}</p>
      <p className="app-text-muted">{t("threads.start.chooseProject")}</p>
      <ProjectList projects={state.value} onChoose={onChoose} />
    </div>
  );
}

/**
 * The core's reason as plain words, for New Thread's `unavailable` (F107): one key, the projects
 * named without a link, since a tooltip can't hold one; the projects menu is the way there.
 */
export function CoreReadOnlyReason() {
  return <Trans i18nKey="threads.start.coreReadOnly" components={{ projects: <span /> }} />;
}
