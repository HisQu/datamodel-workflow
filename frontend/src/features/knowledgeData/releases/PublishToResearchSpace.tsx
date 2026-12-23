import { useTranslation } from "react-i18next";
import type { Decision } from "../../../api/access/decisions";
import type { DatasetVersionSummary } from "../../../api/knowledgeData/knowledgeDataDecoders";
import { publishToResearchSpace } from "../../../api/knowledgeData/releasesApi";
import type { ReleaseSummary, ResearchSpaceProject } from "../../../api/knowledgeData/releaseDecoders";
import ErrorNotice from "../../../errors/ErrorNotice";
import { appPaths } from "../../../shared/routing/appPaths";
import { useSubmission } from "../../../shared/state/useSubmission";
import { WorkspaceLink } from "../../../shell/workspace";
import AppButton from "../../../ui/buttons/AppButton";
import { publishRefusal, REFUSAL_TEXT } from "./publishRefusal";
import ResearchSpaceState from "./ResearchSpaceState";

/**
 * A version's state in ResearchSpace (K-13), and "Publish to ResearchSpace" for a checked version that is not live
 * there. It takes the decision on releasing, which publishing needs too (`releaseDecision`, GS-8). Where the server
 * would refuse, one line says why and where it can change (IM-RULES P-B), so nobody finds it out from a refusal.
 */
export default function PublishToResearchSpace({
  datasetId,
  version,
  researchSpace,
  release,
  publishing,
  onPublished,
}: {
  datasetId: string;
  version: DatasetVersionSummary;
  researchSpace: ResearchSpaceProject;
  release: ReleaseSummary | null;
  publishing: Decision;
  onPublished: () => void;
}) {
  const { t } = useTranslation();
  const submission = useSubmission();
  const refusal = publishRefusal(researchSpace, version);
  if (refusal === "researchspace_not_configured") {
    return <p className="app-text-muted text-xs">{t(REFUSAL_TEXT[refusal])}</p>;
  }
  const live = release?.liveInResearchSpace ?? false;
  const publication = release?.researchSpace ?? null;
  return (
    <div className="flex flex-wrap items-center gap-2">
      <span className="app-text-muted text-xs">{t("data.researchSpace.label")}</span>
      <ResearchSpaceState publication={publication} live={live} detailed />
      {publication === null ? (
        <span className="app-text-muted text-xs">{t("data.researchSpace.notPublished")}</span>
      ) : null}
      {live ? null : refusal === null ? (
        <AppButton
          size="sm"
          requires={publishing}
          disabled={submission.state.status === "submitting"}
          onClick={() => {
            submission.submit(async () => {
              await publishToResearchSpace(datasetId, version.number);
              onPublished();
            });
          }}
        >
          {submission.state.status === "submitting"
            ? t("data.researchSpace.publishing")
            : t("data.researchSpace.publish")}
        </AppButton>
      ) : (
        <span className="app-text-muted text-xs">
          {t(REFUSAL_TEXT[refusal])}
          {refusal === "researchspace_not_enabled" ? (
            <>
              {" "}
              <WorkspaceLink route={appPaths.projectSettingsRules()} className="app-link underline">
                {t("data.researchSpace.openRules")}
              </WorkspaceLink>
            </>
          ) : null}
        </span>
      )}
      {submission.state.status === "failed" ? <ErrorNotice error={submission.state.error} compact={true} /> : null}
    </div>
  );
}
