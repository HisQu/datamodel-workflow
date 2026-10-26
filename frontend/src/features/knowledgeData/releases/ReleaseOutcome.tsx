import { useTranslation } from "react-i18next";
import { Link } from "react-router";
import ErrorNotice from "../../../errors/ErrorNotice";
import { appPaths } from "../../../shared/routing/appPaths";
import LoadingIndicator from "../../../ui/feedback/LoadingIndicator";
import ReleaseDownloads from "./ReleaseDownloads";
import ResearchSpaceState from "./ResearchSpaceState";
import type { ReleaseDialogState } from "./releaseDialogMachine";

type OutcomeState = Exclude<ReleaseDialogState, { status: "editing" }>;

/** What happens after "Release": checks and freezing, then ResearchSpace, then the result. */
export default function ReleaseOutcome({ state }: { state: OutcomeState }) {
  const { t } = useTranslation();
  if (state.status === "releasing") {
    return <LoadingIndicator label={t("data.release.releasing")} />;
  }
  const { release } = state;
  return (
    <div className="space-y-4">
      <p className="app-status-text-success text-sm" role="status">
        {t("data.release.made", { number: release.version.number, title: release.title })}
      </p>
      <section className="space-y-1" aria-labelledby="release-outcome-researchspace">
        <h4 id="release-outcome-researchspace" className="app-subsection-title text-sm">{t("data.researchSpace.label")}</h4>
        {state.status === "publishing" ? <LoadingIndicator label={t("data.release.publishing")} /> : null}
        {state.status === "done" && state.publication !== null ? <ResearchSpaceState publication={state.publication} live={state.publication.state === "published"} detailed /> : null}
        {state.status === "done" && state.publishError !== null ? <ErrorNotice error={state.publishError} compact={true} /> : null}
        {state.status === "done" && state.publication === null && state.publishError === null ? (
          <p className="app-text-muted text-sm">{t("data.release.notToResearchSpace")}</p>
        ) : null}
      </section>
      <section className="space-y-1" aria-labelledby="release-outcome-download">
        <h4 id="release-outcome-download" className="app-subsection-title text-sm">{t("data.release.download")}</h4>
        <ReleaseDownloads datasetId={release.datasetId} version={release.version} />
      </section>
      <Link to={appPaths.release(release.datasetId, release.version.number)} className="app-link text-sm">
        {t("data.release.open")}
      </Link>
    </div>
  );
}
