import React, { useState } from "react";
import { XMarkIcon } from "@heroicons/react/24/outline";
import { useAuth } from "../auth/AuthContext";
import { parseRegestIdsInput } from "../utils/regestIdParser";
import { useTranslation } from "react-i18next";

const API_BASE = ["localhost", "127.0.0.1", "0.0.0.0"].includes(window.location.hostname) ? "http://localhost:8000" : "";

interface RegestExportDialogProps {
  isOpen: boolean;
  onClose: () => void;
}

interface RegestExportResponse {
  success: boolean;
  requested_count: number;
  found_count: number;
  missing_regest_ids: string[];
  items: Array<Record<string, unknown>>;
}

const RegestExportDialog: React.FC<RegestExportDialogProps> = ({ isOpen, onClose }) => {
  const { fetchJSON } = useAuth();
  const { t } = useTranslation();
  const [idsInput, setIdsInput] = useState("");
  const [isExporting, setIsExporting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [lastResult, setLastResult] = useState<RegestExportResponse | null>(null);

  if (!isOpen) {
    return null;
  }

  const handleExport = async () => {
    let regestIds: string[] = [];
    try {
      regestIds = parseRegestIdsInput(idsInput);
    } catch (parseError) {
      setError(parseError instanceof Error ? parseError.message : t("exportDialog.errors.idsInvalid"));
      return;
    }

    if (regestIds.length === 0) {
      setError(t("exportDialog.errors.idsRequired"));
      return;
    }

    setIsExporting(true);
    setError(null);
    setLastResult(null);

    try {
      const response = await fetchJSON<RegestExportResponse>(`${API_BASE}/api/regests/export`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ regest_ids: regestIds }),
      });

      const exportPayload = {
        exported_at: new Date().toISOString(),
        ...response,
      };

      const blob = new Blob([JSON.stringify(exportPayload, null, 2)], {
        type: "application/json",
      });
      const blobUrl = window.URL.createObjectURL(blob);
      const anchor = document.createElement("a");
      anchor.href = blobUrl;
      anchor.download = `regest_export_${new Date().toISOString().replace(/[:.]/g, "-")}.json`;
      document.body.appendChild(anchor);
      anchor.click();
      anchor.remove();
      window.URL.revokeObjectURL(blobUrl);

      setLastResult(response);
    } catch (requestError) {
      setError(
        requestError instanceof Error
          ? requestError.message
          : t("exportDialog.errors.startFailed")
      );
    } finally {
      setIsExporting(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 p-4">
      <div className="max-h-[90vh] w-full max-w-3xl overflow-hidden rounded-lg bg-white shadow-xl">
        <div className="flex items-start justify-between border-b border-gray-200 px-6 py-4">
          <div>
            <h2 className="text-xl font-semibold text-gray-900">{t("exportDialog.title")}</h2>
            <p className="mt-1 text-sm text-gray-600">
              {t("exportDialog.subtitle")}
            </p>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="rounded-md p-1 text-gray-500 hover:bg-gray-100 hover:text-gray-800"
            aria-label={t("common.close")}
          >
            <XMarkIcon className="h-6 w-6" />
          </button>
        </div>

        <div className="space-y-4 px-6 py-5">
          <label className="block text-sm font-semibold uppercase tracking-wide text-gray-600">
            {t("exportDialog.regestIds")}
            <textarea
              value={idsInput}
              onChange={(event) => setIdsInput(event.target.value)}
              placeholder={"10203640\n10300077-10300078\n10600088"}
              rows={10}
              className="mt-2 w-full rounded-md border border-gray-300 px-3 py-2 font-mono text-sm focus:border-indigo-500 focus:outline-none focus:ring-1 focus:ring-indigo-500"
              disabled={isExporting}
            />
          </label>
          <p className="text-xs text-gray-500">
            {t("exportDialog.hint")}
          </p>

          {error && (
            <div className="rounded-md border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700">
              {error}
            </div>
          )}

          {lastResult && (
            <div className="rounded-md border border-green-200 bg-green-50 px-3 py-2 text-sm text-green-800">
              {t("exportDialog.created", {
                found: lastResult.found_count,
                requested: lastResult.requested_count,
              })}
              {lastResult.missing_regest_ids.length > 0
                ? ` (${t("exportDialog.missing", {
                    ids: lastResult.missing_regest_ids.join(", "),
                  })})`
                : ""}
            </div>
          )}
        </div>

        <div className="flex justify-end gap-3 border-t border-gray-200 px-6 py-4">
          <button
            type="button"
            onClick={onClose}
            className="rounded-md border border-gray-300 px-4 py-2 text-sm font-medium text-gray-700 hover:bg-gray-50"
            disabled={isExporting}
          >
            {t("common.close")}
          </button>
          <button
            type="button"
            onClick={handleExport}
            className="rounded-md bg-blue-600 px-4 py-2 text-sm font-semibold text-white hover:bg-blue-700 disabled:cursor-not-allowed disabled:bg-blue-300"
            disabled={isExporting}
          >
            {isExporting ? t("exportDialog.running") : t("exportDialog.start")}
          </button>
        </div>
      </div>
    </div>
  );
};

export default RegestExportDialog;

