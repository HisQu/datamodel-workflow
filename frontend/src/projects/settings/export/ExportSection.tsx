import { useCallback, useEffect } from "react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router";
import { isAllowed, type Decision } from "../../../api/access/decisions";
import { listReleases } from "../../../api/knowledgeData/releasesApi";
import type { ReleaseSummary } from "../../../api/knowledgeData/releaseDecoders";
import ReleaseButton from "../../../features/knowledgeData/releases/ReleaseButton";
import ReleaseDownloads from "../../../features/knowledgeData/releases/ReleaseDownloads";
import { onReleasesChanged } from "../../../features/knowledgeData/releases/releaseChanges";
import { formatTimeAgo } from "../../../shared/formatting/relativeTimes";
import { useLoad, type LoadHandle } from "../../../shared/loading/useLoad";
import { appPaths } from "../../../shared/routing/appPaths";
import Chip from "../../../ui/feedback/Chip";
import EmptyState from "../../../ui/feedback/EmptyState";
import LoadStatus from "../../../ui/feedback/LoadStatus";
import Section from "../../../ui/forms/Section";

/**
 * Export in the project's settings (F11): the latest release with its download, and
 * "Release…" as on the Data model page. The whole project downloads as its save checkpoint
 * (F6) once savepoints are built (ADR-0027, accepted, not built); until then it is listed,
 * greyed out, and the release is the download. Hidden from someone who can't release while
 * there is none (P-B, W-09c); loading and errors still show.
 */
export default function ExportSection({ projectId, releasing }: { projectId: string; releasing: Decision }) {
  const { t } = useTranslation();
  const load = useCallback((signal: AbortSignal) => listReleases(projectId, signal), [projectId]);
  const releases = useLoad(load);
  const { refresh } = releases;
  useEffect(() => onReleasesChanged(refresh), [refresh]);
  if (!isAllowed(releasing) && releases.state.status === "loaded" && releases.state.value.length === 0) return null;
  return (
    <Section title={t("projects.settings.export.title")} hint={t("projects.settings.export.hint")}>
      <div className="flex flex-wrap items-center gap-2">
        <h4 className="app-title flex-1 text-sm font-semibold">{t("projects.settings.export.latestRelease")}</h4>
        <ReleaseButton projectId={projectId} decision={releasing} />
      </div>
      <LatestRelease releases={releases} />
      <div className="py-3 opacity-60" aria-disabled="true">
        <div className="flex flex-wrap items-center gap-2">
          <p className="font-semibold">{t("projects.settings.planned.wholeProject.title")}</p>
          <Chip>{t("projects.settings.planned.notYet")}</Chip>
        </div>
        <p className="app-text-muted text-sm">{t("projects.settings.planned.wholeProject.reason")}</p>
      </div>
    </Section>
  );
}

function LatestRelease({ releases }: { releases: LoadHandle<ReleaseSummary[]> }) {
  const { t, i18n } = useTranslation();
  if (releases.state.status !== "loaded") {
    return <LoadStatus state={releases.state} loadingLabel={t("common.loading")} onRetry={releases.reload} compact />;
  }
  // Newest first.
  const latest = releases.state.value[0];
  if (latest === undefined) return <EmptyState size="small">{t("data.release.none")}</EmptyState>;
  return (
    <div className="space-y-1 text-sm">
      <p className="flex flex-wrap items-baseline gap-2">
        <Link to={appPaths.release(latest.datasetId, latest.version.number)} className="app-link font-semibold">
          {t("data.release.numberWithTitle", { number: latest.version.number, title: latest.title })}
        </Link>
        <span className="app-text-muted text-xs">{formatTimeAgo(latest.version.createdAt, i18n.resolvedLanguage)}</span>
      </p>
      <ReleaseDownloads datasetId={latest.datasetId} version={latest.version} />
    </div>
  );
}
