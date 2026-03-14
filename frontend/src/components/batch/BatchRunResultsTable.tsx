import React from "react";
import { RunResultItem } from "../../hooks/useBatchE2EState";
import AppButton from "../ui/AppButton";

interface BatchRunResultsTableProps {
  results: RunResultItem[];
  onExport: () => void;
  isExporting: boolean;
  summary: { success: number; skipped: number; error: number };
  t: (key: string, options?: Record<string, unknown>) => string;
}

const HEAD_CELL_CLASS = "app-table-head px-3 py-2 text-left font-medium";

export default function BatchRunResultsTable({
  results,
  onExport,
  isExporting,
  summary,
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
                        : item.status === "skipped"
                        ? "app-status-text-warning"
                        : "app-status-text-error"
                    }
                  >
                    {t(`batch.statusValue.${item.status}`)}
                  </span>
                </td>
                <td className="app-table-cell app-table-text-muted px-3 py-2">{item.durationSeconds}s</td>
                <td className="app-table-cell app-table-text-muted px-3 py-2">{item.message}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}
