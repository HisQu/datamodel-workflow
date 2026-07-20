import React, { useMemo, useState } from "react";
import { useTranslation } from "react-i18next";
import { createApiClient } from "../api/client";
import { useAuth } from "../auth/AuthContext";
import AppButton from "../components/ui/AppButton";
import ModalShell from "../components/ui/ModalShell";
import StatusMessage from "../components/ui/StatusMessage";
import {
  FORM_CONTROL_CLASS,
  FORM_LABEL_CLASS,
  FORM_SELECT_CLASS,
} from "../components/ui/formStyles";
import { parseRegestIdsInput } from "../utils/regestIdParser";
import { useOntologyBranch } from "./OntologyBranchContext";

interface ImportOntologyBranchDialogProps {
  isOpen: boolean;
  onClose: () => void;
}

interface BranchImportResponse {
  success?: boolean;
  detail?: string;
  message?: string;
  source_branch: string;
  target_branch: string;
  target_version: string;
  requested_count: number;
  imported_count: number;
  skipped_existing_count: number;
  missing_count: number;
  failed_count: number;
  imported_regest_ids: string[];
  skipped_existing_regest_ids: string[];
  missing_regest_ids: string[];
  failed_regest_ids: string[];
  errors: string[];
}

type ImportMode = "all" | "subset";

function joinPreview(ids: string[]): string {
  if (ids.length <= 12) {
    return ids.join(", ");
  }
  return `${ids.slice(0, 12).join(", ")} ...`;
}

export default function ImportOntologyBranchDialog({
  isOpen,
  onClose,
}: ImportOntologyBranchDialogProps) {
  const { t } = useTranslation();
  const { fetchJSON } = useAuth();
  const api = createApiClient(fetchJSON);
  const { activeBranch, branches } = useOntologyBranch();
  const [sourceBranch, setSourceBranch] = useState("");
  const [mode, setMode] = useState<ImportMode>("subset");
  const [idsInput, setIdsInput] = useState("");
  const [isImporting, setIsImporting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<BranchImportResponse | null>(null);

  const sourceOptions = useMemo(
    () => branches.filter((branch) => branch.branch_slug !== activeBranch),
    [activeBranch, branches]
  );

  const selectedSource = sourceBranch || sourceOptions[0]?.branch_slug || "";
  const canImport = Boolean(selectedSource) && !isImporting;

  if (!isOpen) {
    return null;
  }

  const resetAndClose = () => {
    setSourceBranch("");
    setMode("subset");
    setIdsInput("");
    setError(null);
    setResult(null);
    onClose();
  };

  const handleImport = async () => {
    let regestIds: string[] | undefined;
    if (mode === "subset") {
      try {
        regestIds = parseRegestIdsInput(idsInput);
      } catch (parseError) {
        setError(
          parseError instanceof Error
            ? parseError.message
            : t("ontologyBranch.importErrors.idsInvalid")
        );
        return;
      }

      if (regestIds.length === 0) {
        setError(t("ontologyBranch.importErrors.idsRequired"));
        return;
      }
    }

    setIsImporting(true);
    setError(null);
    setResult(null);

    try {
      const response = await api.post<BranchImportResponse>(
        "/api/github_ontology/branches/import",
        {
          source_branch: selectedSource,
          target_branch: activeBranch,
          import_all: mode === "all",
          regest_ids: regestIds,
        }
      );
      if (!response?.success) {
        throw new Error(
          response?.detail ||
            response?.message ||
            t("ontologyBranch.importErrors.failed")
        );
      }
      setResult(response);
    } catch (requestError) {
      setError(
        requestError instanceof Error
          ? requestError.message
          : t("ontologyBranch.importErrors.failed")
      );
    } finally {
      setIsImporting(false);
    }
  };

  return (
    <ModalShell
      title={t("ontologyBranch.importExamplesTitle")}
      subtitle={t("ontologyBranch.importExamplesSubtitle", {
        branch: activeBranch,
      })}
      onClose={resetAndClose}
      closeDisabled={isImporting}
      size="2xl"
      footer={
        <div className="app-modal-actions-row mt-0 border-0 pt-0">
          <AppButton
            type="button"
            onClick={resetAndClose}
            variant="secondary"
            disabled={isImporting}
          >
            {t("common.close")}
          </AppButton>
          <AppButton
            type="button"
            onClick={handleImport}
            variant="primary"
            disabled={!canImport}
          >
            {isImporting
              ? t("ontologyBranch.importing")
              : t("ontologyBranch.importAction")}
          </AppButton>
        </div>
      }
    >
      <div className="space-y-4">
        <div>
          <label htmlFor="branch-import-source" className={FORM_LABEL_CLASS}>
            {t("ontologyBranch.importSource")}
          </label>
          <select
            id="branch-import-source"
            className={FORM_SELECT_CLASS}
            value={selectedSource}
            onChange={(event) => setSourceBranch(event.target.value)}
            disabled={isImporting || sourceOptions.length === 0}
          >
            {sourceOptions.map((branch) => (
              <option key={branch.branch_slug} value={branch.branch_slug}>
                {branch.branch_slug}
              </option>
            ))}
          </select>
          {sourceOptions.length === 0 ? (
            <p className="app-error-text mt-1">
              {t("ontologyBranch.importErrors.noSource")}
            </p>
          ) : null}
        </div>

        <div className="grid gap-2 sm:grid-cols-2">
          <button
            type="button"
            className={`app-button app-button-md ${
              mode === "all" ? "app-button-primary" : "app-button-secondary"
            }`}
            onClick={() => setMode("all")}
            disabled={isImporting}
          >
            {t("ontologyBranch.importAll")}
          </button>
          <button
            type="button"
            className={`app-button app-button-md ${
              mode === "subset" ? "app-button-primary" : "app-button-secondary"
            }`}
            onClick={() => setMode("subset")}
            disabled={isImporting}
          >
            {t("ontologyBranch.importSubset")}
          </button>
        </div>

        {mode === "subset" ? (
          <label className="block">
            <span className={FORM_LABEL_CLASS}>
              {t("ontologyBranch.importRegestIds")}
            </span>
            <textarea
              value={idsInput}
              onChange={(event) => setIdsInput(event.target.value)}
              placeholder={"10203640\n10300077-10300078\n3/57"}
              rows={8}
              className={`mt-2 ${FORM_CONTROL_CLASS} font-mono`}
              disabled={isImporting}
            />
            <span className="app-help-text mt-2 block">
              {t("ontologyBranch.importRegestIdsHint")}
            </span>
          </label>
        ) : null}

        {error ? <StatusMessage tone="error">{error}</StatusMessage> : null}

        {result ? (
          <StatusMessage
            tone={result.failed_count > 0 ? "warning" : "success"}
            title={t("ontologyBranch.importResultTitle")}
          >
            <div className="space-y-2">
              <p>
                {t("ontologyBranch.importResultSummary", {
                  imported: result.imported_count,
                  requested: result.requested_count,
                  version: result.target_version,
                })}
              </p>
              {result.skipped_existing_count > 0 ? (
                <p>
                  {t("ontologyBranch.importSkipped", {
                    count: result.skipped_existing_count,
                    ids: joinPreview(result.skipped_existing_regest_ids),
                  })}
                </p>
              ) : null}
              {result.missing_count > 0 ? (
                <p>
                  {t("ontologyBranch.importMissing", {
                    count: result.missing_count,
                    ids: joinPreview(result.missing_regest_ids),
                  })}
                </p>
              ) : null}
              {result.failed_count > 0 ? (
                <p>
                  {t("ontologyBranch.importFailed", {
                    count: result.failed_count,
                    ids: joinPreview(result.failed_regest_ids),
                  })}
                </p>
              ) : null}
              {result.errors.length > 0 ? (
                <ul className="list-disc pl-5">
                  {result.errors.slice(0, 5).map((item) => (
                    <li key={item}>{item}</li>
                  ))}
                </ul>
              ) : null}
            </div>
          </StatusMessage>
        ) : null}
      </div>
    </ModalShell>
  );
}
