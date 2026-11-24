import { Trans, useTranslation } from "react-i18next";
import type { Decision } from "../../../api/access/decisions";
import ProjectList from "../../../projects/list/ProjectList";
import { useProjects } from "../../../projects/projectContext";
import BlockedState, { RefusalWords } from "../../../ui/feedback/BlockedState";
import LoadStatus from "../../../ui/feedback/LoadStatus";
import { Link } from "react-router";
import { appPaths } from "../../../shared/routing/appPaths";
import type { NewThreadStatus } from "../prepare";

interface NewThreadBlockedProps {
  readonly status: Extract<NewThreadStatus, "failed" | "coreReadOnly" | "notPermitted">;
  readonly decision: Decision;
  /** Moves the same work to the project the person chooses, whose own decision then shows Start or what is missing (GS-8);
   * without it, the core points to the projects list. */
  readonly onChoose?: ((projectId: string) => void) | undefined;
}

/**
 * Why no Thread can start here, where New Thread would be (P-B, F107): the read-only DMW core
 * says so and offers, by name, the person's other projects, to which the same work moves
 * (`onChoose`; IM-PROJECTS, Johannes 24 Nov: DMW items are taken as the start of new ones, not
 * changed), else the projects list; a missing permission shows what is missing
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
  if (onChoose === undefined || projects.projects.status !== "loaded") return toProjects;
  const others = projects.projects.value.filter((project) => !project.installationOwned && projects.mayChoose(project));
  if (others.length === 0) return toProjects;
  return (
    <RefusalWords need={t("refusals.dmw_core")} who={t("threads.start.chooseProject")}>
      <ProjectList projects={others} onChoose={onChoose} />
    </RefusalWords>
  );
}

/**
 * The core's reason as plain words, for New Thread's `unavailable` (F107): one key, the projects
 * named without a link, since a tooltip can't hold one; the projects menu is the way there.
 */
export function CoreReadOnlyReason() {
  return <Trans i18nKey="threads.start.coreReadOnly" components={{ projects: <span /> }} />;
}
