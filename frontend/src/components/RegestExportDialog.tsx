import React, { useState } from "react";
import { useAuth } from "../auth/AuthContext";
import { parseRegestIdsInput } from "../utils/regestIdParser";
import { useTranslation } from "react-i18next";
import { apiUrl } from "../config/api";
import { useOntologyBranch } from "../ontologyBranch/OntologyBranchContext";
import ModalShell from "./ui/ModalShell";
import AppButton from "./ui/AppButton";
import StatusMessage from "./ui/StatusMessage";
import { FORM_CONTROL_CLASS } from "./ui/formStyles";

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
  const { activeBranch } = useOntologyBranch();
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
      const response = await fetchJSON<RegestExportResponse>(apiUrl("/api/regests/export"), {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ regest_ids: regestIds, branch: activeBranch }),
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
    <ModalShell
      title={t("exportDialog.title")}
      subtitle={t("exportDialog.subtitle")}
      onClose={onClose}
      size="2xl"
      footer={
        <div className="app-modal-actions-row mt-0 border-0 pt-0">
          <AppButton type="button" onClick={onClose} variant="secondary" disabled={isExporting}>
            {t("common.close")}
          </AppButton>
          <AppButton type="button" onClick={handleExport} variant="primary" disabled={isExporting}>
            {isExporting ? t("exportDialog.running") : t("exportDialog.start")}
          </AppButton>
        </div>
      }
    >
      <div className="space-y-4">
        <label className="app-field-meta-label">
          {t("exportDialog.regestIds")}
          <textarea
            value={idsInput}
            onChange={(event) => setIdsInput(event.target.value)}
            placeholder={"10203640\n10300077-10300078\n10600088"}
            rows={10}
            className={`mt-2 ${FORM_CONTROL_CLASS} font-mono`}
            disabled={isExporting}
          />
        </label>
        <p className="app-help-text">{t("exportDialog.hint")}</p>

        {error ? <StatusMessage tone="error">{error}</StatusMessage> : null}

        {lastResult ? (
          <StatusMessage tone="success">
            {t("exportDialog.created", {
              found: lastResult.found_count,
              requested: lastResult.requested_count,
            })}
            {lastResult.missing_regest_ids.length > 0
              ? ` (${t("exportDialog.missing", {
                  ids: lastResult.missing_regest_ids.join(", "),
                })})`
              : ""}
          </StatusMessage>
        ) : null}
      </div>
    </ModalShell>
  );
};

export default RegestExportDialog;
