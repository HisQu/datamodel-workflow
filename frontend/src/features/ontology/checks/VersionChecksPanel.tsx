import { XMarkIcon } from "@heroicons/react/24/outline";
import { useTranslation } from "react-i18next";
import type { ModelVersionChecks } from "../../../api/content/modelVersionChecksApi";
import type { LoadState } from "../../../shared/loading/useLoad";
import IconButton from "../../../ui/buttons/IconButton";
import Chip from "../../../ui/feedback/Chip";
import LoadStatus from "../../../ui/feedback/LoadStatus";
import CheckAgainButton from "../../reviews/checks/CheckAgainButton";
import CheckResultList from "../../reviews/checks/CheckResultList";
import { CHECK_STATUS_TONE } from "../../reviews/checks/checkStatusTone";
import { readinessVerdict, type ReadinessVerdict } from "./versionCheckSummary";

/**
 * The results behind the version's check chip, in a panel beside the terms: the model's
 * reasoning, shapes and competency questions, then its readiness for its examples (ADR-0045),
 * then the process graph's, each in the one shared rendering of a check run (`CheckResultList`). Where the server says
 * running them again may get further (`mayRunAgain`: the engine stopped a check), "Check this version" runs them again:
 * the server keeps such a report for looks only (checks.md, reuse of a report).
 */
export default function VersionChecksPanel({
  state,
  onRetry,
  onCheckAgain,
  onClose,
}: {
  state: LoadState<ModelVersionChecks>;
  onRetry: () => void;
  onCheckAgain: () => void;
  onClose: () => void;
}) {
  const { t } = useTranslation();
  const verdictText = ({ key, count, total }: ReadinessVerdict) =>
    t(`ontologyViewer.checks.readinessVerdict.${key}`, { count, total });
  return (
    <aside
      className="app-card flex max-h-[70vh] w-full flex-col gap-3 overflow-auto p-3 lg:max-h-none lg:w-[28rem] lg:shrink-0"
      aria-label={t("ontologyViewer.checks.title")}
    >
      <div className="flex items-center justify-between gap-2">
        <h3 className="app-title text-sm font-semibold">{t("ontologyViewer.checks.title")}</h3>
        <IconButton label={t("ontologyViewer.checks.close")} onClick={onClose}>
          <XMarkIcon className="h-4 w-4" aria-hidden="true" />
        </IconButton>
      </div>
      {state.status !== "loaded" ? (
        <LoadStatus state={state} loadingLabel={t("ontologyViewer.checks.running")} onRetry={onRetry} compact />
      ) : (
        <>
          {state.value.mayRunAgain ? <CheckAgainButton quiet className="self-start" onClick={onCheckAgain} /> : null}
          <section className="space-y-2" aria-label={t("ontologyViewer.checks.dataModel")}>
            <h4 className="app-label text-xs">{t("ontologyViewer.checks.dataModel")}</h4>
            <CheckResultList results={state.value.results} />
          </section>
          <section className="space-y-2" aria-label={t("ontologyViewer.checks.readiness")}>
            <h4 className="app-label text-xs">{t("ontologyViewer.checks.readiness")}</h4>
            <p className="flex flex-wrap items-start gap-2 text-sm">
              <Chip tone={CHECK_STATUS_TONE[state.value.readiness.status]}>
                {t(`reviews.checks.status.${state.value.readiness.status}`)}
              </Chip>
              <span className="min-w-0 flex-1" title={state.value.readiness.summary}>
                {verdictText(readinessVerdict(state.value.readiness))}
              </span>
            </p>
            <CheckResultList results={state.value.readiness.cases} />
          </section>
          <section className="space-y-2" aria-label={t("ontologyViewer.checks.process")}>
            <h4 className="app-label text-xs">{t("ontologyViewer.checks.process")}</h4>
            <CheckResultList results={state.value.processResults} />
          </section>
        </>
      )}
    </aside>
  );
}
