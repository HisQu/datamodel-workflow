import { useCallback, useState } from "react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router";
import { getResearchSpaceProject, getResearchSpaceStatus, setResearchSpacePublishing } from "../../../api/knowledgeData/releasesApi";
import type { ResearchSpaceProject, ResearchSpaceStatus } from "../../../api/knowledgeData/releaseDecoders";
import ErrorNotice from "../../../errors/ErrorNotice";
import { chosenProjectPermits, useProjects } from "../../../projects/projectContext";
import { useLoad } from "../../../shared/loading/useLoad";
import { appPaths } from "../../../shared/routing/appPaths";
import { useSubmission } from "../../../shared/state/useSubmission";
import LoadStatus from "../../../ui/feedback/LoadStatus";
import OptionLabel from "../../../ui/forms/OptionLabel";
import { notifyReleasesChanged } from "./releaseChanges";

interface SettingData {
  readonly project: ResearchSpaceProject;
  readonly runtime: ResearchSpaceStatus;
}

/**
 * "Publish to ResearchSpace" in the project's settings (F5, K-13): one ResearchSpace per
 * installation; each project switches publishing on and gets its own graphs and pages there.
 * Project administrators change it (built provisionally, awaiting acceptance); everyone
 * else sees it. A module D project setting: the settings page mounts it from
 * `../projectSettings.ts`.
 */
export default function ResearchSpaceProjectSetting({ projectId }: { projectId: string }) {
  const { t } = useTranslation();
  const load = useCallback(
    async (signal: AbortSignal): Promise<SettingData> => {
      const [project, runtime] = await Promise.all([getResearchSpaceProject(projectId, signal), getResearchSpaceStatus(signal)]);
      return { project, runtime };
    },
    [projectId],
  );
  const setting = useLoad(load);
  const submission = useSubmission();
  const [answered, setAnswered] = useState<ResearchSpaceProject | null>(null);
  const mayChange = chosenProjectPermits(useProjects(), "manage_members");
  if (setting.state.status !== "loaded") return <LoadStatus state={setting.state} loadingLabel={t("common.loading")} onRetry={setting.reload} compact />;
  const { runtime } = setting.state.value;
  const project = answered ?? setting.state.value.project;
  if (!project.available) {
    return <p className="app-text-muted text-sm">{t("data.researchSpace.setting.notInstalled")}</p>;
  }
  return (
    <div className="space-y-2">
      <OptionLabel align="start">
        <input
          type="checkbox"
          checked={project.publishes}
          disabled={!mayChange || submission.state.status === "submitting"}
          onChange={(event) => {
            const publishes = event.target.checked;
            submission.submit(async () => {
              setAnswered(await setResearchSpacePublishing(projectId, publishes));
              notifyReleasesChanged();
            });
          }}
        />
        <span>
          <span className="block font-semibold">{t("data.researchSpace.setting.label")}</span>
          <span className="app-text-muted block text-xs">{t("data.researchSpace.setting.hint")}</span>
        </span>
      </OptionLabel>
      {!mayChange ? <p className="app-text-muted text-xs">{t("data.researchSpace.setting.administratorsOnly")}</p> : null}
      {submission.state.status === "submitting" ? <p className="app-text-muted text-xs" role="status">{t("data.researchSpace.setting.applying")}</p> : null}
      {submission.state.status === "failed" ? <ErrorNotice error={submission.state.error} compact={true} /> : null}
      <p className="app-text-muted text-xs">
        {project.live === null
          ? t("data.researchSpace.setting.nothingLive")
          : (
              <Link to={appPaths.release(project.live.datasetId, project.live.version)} className="app-link">
                {t("data.researchSpace.setting.live", { number: project.live.version })}
              </Link>
            )}
        {" · "}
        {t(`data.researchSpace.runtime.${runtime.status ?? "unreachable"}`)}
      </p>
    </div>
  );
}
