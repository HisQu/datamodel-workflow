import { useCallback, useState } from "react";
import { useTranslation } from "react-i18next";
import { exportDatasetVersion, listExports, listExportTargets, packageUrl } from "../../../api/knowledgeData/knowledgeDataApi";
import { PACKAGE_FORMATS, type DatasetVersionSummary, type ExportRecord } from "../../../api/knowledgeData/knowledgeDataDecoders";
import ErrorNotice from "../../../errors/ErrorNotice";
import { formatTimeAgo } from "../../../shared/formatting/relativeTimes";
import { useLoad } from "../../../shared/loading/useLoad";
import { useSubmission } from "../../../shared/state/useSubmission";
import AppButton from "../../../ui/buttons/AppButton";
import CopyReference from "../../../ui/content/CopyReference";
import LoadingIndicator from "../../../ui/feedback/LoadingIndicator";
import ModalShell from "../../../ui/overlays/ModalShell";
import { buttonClassName } from "../../../ui/styles/buttonStyles";
import { FORM_SELECT_CLASS } from "../../../ui/styles/formStyles";

/**
 * Export one dataset version (K-7): download its package as N-Quads or TriG (the same
 * bytes every time), or push it to a configured target such as NRESE or QLever. Each push
 * is recorded with whether every graph arrived. Only a version that passed its release
 * checks is pushed (D4); the server refuses the others.
 */
export default function ExportDialog({
  datasetId,
  version,
  canExport,
  onClose,
}: {
  datasetId: string;
  version: DatasetVersionSummary;
  canExport: boolean;
  onClose: () => void;
}) {
  const { t } = useTranslation();
  const loadTargets = useCallback((signal: AbortSignal) => listExportTargets(signal), []);
  const loadExports = useCallback((signal: AbortSignal) => listExports(datasetId, version.number, signal), [datasetId, version.number]);
  const targets = useLoad(loadTargets);
  const exports = useLoad(loadExports);
  const [targetId, setTargetId] = useState<string | null>(null);
  const [latest, setLatest] = useState<ExportRecord | null>(null);
  const submission = useSubmission();
  const checked = version.checksStatus === "pass";

  return (
    <ModalShell title={t("data.export.title", { number: version.number })} subtitle={t("data.export.subtitle")} onClose={onClose} size="xl">
      <div className="space-y-4">
        <section className="space-y-2">
          <h4 className="app-subsection-title text-sm">{t("data.export.download")}</h4>
          {!checked ? <p className="app-status-text-error text-sm">{t("data.releaseChecks.downloadUnchecked")}</p> : null}
          <div className="flex gap-2">
            {PACKAGE_FORMATS.map((format) => (
              <a key={format} className={buttonClassName("secondary", "sm")} href={packageUrl(datasetId, version.number, format)} download>
                {checked ? t(`data.export.formats.${format}`) : t("data.releaseChecks.uncheckedFormat", { format: t(`data.export.formats.${format}`) })}
              </a>
            ))}
          </div>
          <p className="app-text-muted flex items-center gap-1 text-xs">
            {t("data.export.quads", { count: version.packageQuads })}
            <CopyReference value={version.packageDigest} label={t("data.dataset.copyDigest")} />
          </p>
        </section>
        <section className="space-y-2">
          <h4 className="app-subsection-title text-sm">{t("data.export.push")}</h4>
          {!checked ? <p className="app-status-text-error text-sm">{t("data.releaseChecks.exportRefused")}</p> : null}
          {targets.state.status === "loading" ? <LoadingIndicator label={t("common.loading")} /> : null}
          {targets.state.status === "failed" ? <ErrorNotice error={targets.state.error} onRetry={targets.reload} compact={true} /> : null}
          {targets.state.status === "loaded" && targets.state.value.length === 0 ? (
            <p className="app-text-muted text-sm">{t("data.export.noTargets")}</p>
          ) : null}
          {targets.state.status === "loaded" && targets.state.value.length > 0 ? (
            <div className="flex gap-2">
              <select
                className={FORM_SELECT_CLASS}
                aria-label={t("data.export.target")}
                value={targetId ?? targets.state.value[0]?.targetId ?? ""}
                onChange={(event) => { setTargetId(event.target.value); }}
              >
                {targets.state.value.map((target) => (
                  <option key={target.targetId} value={target.targetId}>
                    {target.title} ({t(`data.export.kinds.${target.kind}`)})
                  </option>
                ))}
              </select>
              <AppButton
                variant="primary"
                size="sm"
                disabled={!canExport || !checked || submission.state.status === "submitting"}
                onClick={() => {
                  const chosen = targetId ?? (targets.state.status === "loaded" ? targets.state.value[0]?.targetId : undefined);
                  if (chosen !== undefined) {
                    submission.submit(async () => {
                      setLatest(await exportDatasetVersion(datasetId, version.number, chosen));
                      exports.refresh();
                    });
                  }
                }}
              >
                {t("data.export.pushAction")}
              </AppButton>
            </div>
          ) : null}
          {submission.state.status === "failed" ? <ErrorNotice error={submission.state.error} compact={true} /> : null}
          {latest !== null ? <ExportResult record={latest} /> : null}
        </section>
        <section className="space-y-1">
          <h4 className="app-subsection-title text-sm">{t("data.export.history")}</h4>
          {exports.state.status === "loaded" ? <ExportHistory records={exports.state.value} /> : null}
        </section>
      </div>
    </ModalShell>
  );
}

function ExportResult({ record }: { record: ExportRecord }) {
  const { t } = useTranslation();
  return (
    <div className={record.state === "succeeded" ? "app-status-text-success text-sm" : "app-status-text-error text-sm"} role="status">
      {t("data.export.stateWithGraphs", { state: t(`data.export.states.${record.state}`), count: record.graphs.length })}
      {record.problem !== null ? <span className="block">{record.problem.detail}</span> : null}
    </div>
  );
}

function ExportHistory({ records }: { records: readonly ExportRecord[] }) {
  const { t, i18n } = useTranslation();
  if (records.length === 0) {
    return <p className="app-text-muted text-sm">{t("data.export.none")}</p>;
  }
  return (
    <ul className="space-y-1 text-sm">
      {records.map((record) => (
        <li key={record.exportId}>
          {t("data.export.historyRow", {
            target: record.targetId,
            state: t(`data.export.states.${record.state}`),
            time: formatTimeAgo(record.requestedAt, i18n.resolvedLanguage),
          })}
        </li>
      ))}
    </ul>
  );
}
