import { useState } from "react";
import { Trans, useTranslation } from "react-i18next";
import type { Decision } from "../../../api/access/decisions";
import type { ProjectSummary } from "../../../api/projectsApi";
import NewProjectDialog from "../../../projects/create/NewProjectDialog";
import ProjectList from "../../../projects/list/ProjectList";
import { useSession } from "../../../session/sessionContext";
import { sessionDecision } from "../../../session/sessionMachine";
import AppButton from "../../../ui/buttons/AppButton";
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
  /** What choosing a project does there, such as making the item's copy in it; none: the work moves there. */
  readonly actionLabel?: ((project: ProjectSummary) => string) | undefined;
}

/**
 * Why no Thread can start here, where New Thread would be (P-B, F107): the read-only DMW core
 * says so and offers, by name, the person's other projects, to which the same work moves
 * (`onChoose`; IM-PROJECTS, Johannes 24 Nov: DMW items are taken as the start of new ones, not
 * changed); with none, New project where the installation lets the person make one, else who
 * can, as All projects does; a missing permission shows what is missing
 * and who can add it, with Ask (BlockedState, GS-8); a project that failed to load says so,
 * with a retry. The core's sentences are PRV-108.
 */
export default function NewThreadBlocked({ status, decision, onChoose, actionLabel }: NewThreadBlockedProps) {
  const { t } = useTranslation();
  const projects = useProjects();
  if (status === "failed") {
    const chosen = projects.selectedProject;
    return chosen === null ? null : (
      <LoadStatus state={chosen} loadingLabel={t("common.loading")} onRetry={projects.refreshSelectedProject} compact />
    );
  }
  if (status === "notPermitted") return <BlockedState decision={decision} />;
  const toProjects = (
    <p className="app-text-muted text-xs">
      <Trans
        i18nKey="threads.start.coreReadOnly"
        components={{ projects: <Link to={appPaths.projects()} className="app-link underline" /> }}
      />
    </p>
  );
  const others =
    projects.projects.status === "loaded"
      ? projects.projects.value.filter((project) => !project.installationOwned && projects.mayChoose(project))
      : null;
  if (others?.length === 0) return <NoProjectYet />;
  if (onChoose === undefined || others === null) return toProjects;
  return (
    <RefusalWords need={t("refusals.dmw_core")} who={t("threads.start.chooseProject")}>
      <ProjectList projects={others} onChoose={onChoose} {...(actionLabel === undefined ? {} : { actionLabel })} />
    </RefusalWords>
  );
}

/** DMW's own project is the only one the person can open: New project, or who can make one (the installation's decision, GS-8). */
function NoProjectYet() {
  const { t } = useTranslation();
  const { session } = useSession();
  const [creating, setCreating] = useState(false);
  return (
    <RefusalWords need={t("refusals.dmw_core")} who={t("threads.start.noProject")}>
      <BlockedState decision={sessionDecision(session, "create_project")}>
        <AppButton
          variant="primary"
          size="sm"
          onClick={() => {
            setCreating(true);
          }}
        >
          {t("projects.menu.newProject")}
        </AppButton>
      </BlockedState>
      {creating ? (
        <NewProjectDialog
          onClose={() => {
            setCreating(false);
          }}
        />
      ) : null}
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
