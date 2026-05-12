import React from "react";
import { RunResultItem } from "../../hooks/useBatchE2EState";
import AppButton from "../ui/AppButton";
import ProgressBar from "../ui/ProgressBar";

interface BatchRunResultsTableProps {
  results: RunResultItem[];
  onExport: () => void;
  isExporting: boolean;
  summary: { success: number; skipped: number; error: number };
  onDelete: (regestId: string, version: string) => void;
  t: (key: string, options?: Record<string, unknown>) => string;
}

const HEAD_CELL_CLASS = "app-table-head px-3 py-2 text-left font-medium";

export default function BatchRunResultsTable({
  results,
  onExport,
  isExporting,
  summary,
  onDelete,
  t,
}: BatchRunResultsTableProps) {
  if (results.length === 0) {
    return null;
  }

  return (
    <section className="app-card mt-6 p-4">
      <div className="mb-3 flex items-center justify-between gap-2">
        <h3 className="app-section-title">
          {t("batch.results")}
        </h3>
        <AppButton type="button" onClick={onExport} variant="secondary" size="xs" disabled={isExporting}>
          {isExporting ? t("exportDialog.running") : t("batch.exportJson")}
        </AppButton>
      </div>
      <p className="app-text-muted mb-2 text-sm">
        {t("batch.summary", {
          success: summary.success,
          skipped: summary.skipped,
          error: summary.error,
        })}
      </p>
      <div className="app-table-frame max-h-64">
        <table className="app-table min-w-full text-sm">
          <thead>
            <tr className="app-table-head-row">
              <th className={HEAD_CELL_CLASS}>{t("batch.statusRegest")}</th>
              <th className={HEAD_CELL_CLASS}>{t("batch.status")}</th>
              <th className={HEAD_CELL_CLASS}>{t("batch.duration")}</th>
              <th className={HEAD_CELL_CLASS}>{t("batch.message")}</th>
              <th className={HEAD_CELL_CLASS}></th>
            </tr>
          </thead>
          <tbody>
            {results.map((item) => (
              <tr key={`${item.regestId}-${item.startedAt}`} className="app-table-row">
                <td className="app-table-cell app-table-text-mono px-3 py-2 text-xs">{item.regestId}</td>
                <td className="app-table-cell px-3 py-2">
                  <span
                    className={
                      item.status === "success"
                        ? "app-status-text-success"
                        : item.status === "running"
                        ? "app-text-muted"
                        : item.status === "skipped"
                        ? "app-status-text-warning"
                        : "app-status-text-error"
                    }
                  >
                    {t(`batch.statusValue.${item.status}`)}
                  </span>
                </td>
                <td className="app-table-cell app-table-text-muted px-3 py-2">{item.durationSeconds}s</td>
                <td className="app-table-cell app-table-text-muted px-3 py-2">
                  {item.status === "running" ? (
                    <div className="min-w-[220px] space-y-1">
                      <div className="flex items-center justify-between gap-2 text-xs">
                        <span className="font-medium">
                          {item.activePhase === "ontology"
                            ? t("batch.phase.ontology")
                            : t("batch.phase.annotation")}
                        </span>
                        <span>{Math.round(item.activePhasePercent || 0)}%</span>
                      </div>
                      <ProgressBar value={item.activePhasePercent || 0} />
                      <div className="text-xs">{item.activePhaseStep || t("batch.running")}</div>
                    </div>
                  ) : (
                    item.message
                  )}
                </td>
                <td className="app-table-cell px-3 py-2">
                  {item.status !== "running" && (
                    <AppButton
                      variant="ghost"
                      size="sm"
                      onClick={() => onDelete(item.regestId, item.version)}
                      aria-label={t("common.delete")}
                    >
                      <svg xmlns="http://www.w3.org/2000/svg" className="h-4 w-4" viewBox="0 0 20 20" fill="currentColor">
                        <path
                          fillRule="evenodd"
                          d="M9 2a1 1 0 00-.894.553L7.382 4H4a1 1 0 000 2v10a2 2 0 002 2h8a2 2 0 002-2V6a1 1 0 100-2h-3.382l-.724-1.447A1 1 0 0011 2H9zM7 8a1 1 0 012 0v6a1 1 0 11-2 0V8zm4 0a1 1 0 012 0v6a1 1 0 11-2 0V8z"
                          clipRule="evenodd"
                        />
                      </svg>
                    </AppButton>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}
