import React from "react";
import { TrashIcon } from "@heroicons/react/24/outline";
import ModalShell from "../ui/ModalShell";
import AppButton from "../ui/AppButton";
import IconButton from "../ui/IconButton";
import TtlMonacoEditor from "./TtlMonacoEditor";
import { OntologyManifestFile } from "../../hooks/useOntologyFileManifest";
import { OntologyImportFileSelection } from "../../hooks/useOntologyImportFiles";

interface OntologyImportDialogProps {
  isOpen: boolean;
  title?: string;
  actionLabel?: string;
  manifestFiles: OntologyManifestFile[];
  selectedFiles: OntologyImportFileSelection[];
  manifestLoading?: boolean;
  manifestError?: string | null;
  fileReadError?: string | null;
  canPushToGithub: boolean;
  onClose: () => void;
  onFileInputChange: (event: React.ChangeEvent<HTMLInputElement>) => void;
  onDragOver: (event: React.DragEvent) => void;
  onDrop: (event: React.DragEvent) => void;
  onRemoveFile: (id: string) => void;
  onPushToGithub: () => void;
  t: (key: string, options?: Record<string, unknown>) => string;
}

export default function OntologyImportDialog({
  isOpen,
  title,
  actionLabel,
  manifestFiles,
  selectedFiles,
  manifestLoading = false,
  manifestError = null,
  fileReadError = null,
  canPushToGithub,
  onClose,
  onFileInputChange,
  onDragOver,
  onDrop,
  onRemoveFile,
  onPushToGithub,
  t,
}: OntologyImportDialogProps) {
  if (!isOpen) {
    return null;
  }

  const selectedById = new Map(selectedFiles.map((file) => [file.id, file]));
  const missingFiles = manifestFiles.filter((file) => !selectedById.has(file.id));
  const unknownFiles = selectedFiles.filter((file) => !file.known);
  const previewFile = selectedFiles.find((file) => file.known) || selectedFiles[0];

  return (
    <ModalShell
      title={title || t("ontologyViewer.importTitle")}
      onClose={onClose}
      size="2xl"
      bodyClassName="flex-1 space-y-6 overflow-y-auto px-6 py-4"
      footer={
        <div className="flex justify-end gap-2">
          <AppButton type="button" onClick={onClose} variant="secondary">
            {t("common.close")}
          </AppButton>
          {selectedFiles.length ? (
            <AppButton
              type="button"
              variant="primary"
              onClick={onPushToGithub}
              disabled={!canPushToGithub}
            >
              {actionLabel || t("ontologyViewer.pushGithub")}
            </AppButton>
          ) : null}
        </div>
      }
    >
      <div>
        <label className="app-label app-label-spaced">{t("ontologyViewer.ttlFiles")}</label>
        <div
          className="app-dropzone cursor-pointer p-8 text-center"
          onDragOver={onDragOver}
          onDrop={onDrop}
          onClick={() => document.getElementById("ttl-file-input")?.click()}
        >
          <input
            id="ttl-file-input"
            type="file"
            accept=".ttl"
            multiple
            aria-label={t("ontologyViewer.ttlFiles")}
            onChange={(event) => {
              onFileInputChange(event);
              event.target.value = "";
            }}
            className="hidden"
          />
          <p className="app-text-muted text-sm">{t("ontologyViewer.ttlFilesDropzone")}</p>
          <p className="app-help-text mt-1">{t("ontologyViewer.ttlFormat")}</p>
        </div>
        {selectedFiles.length ? (
          <div className="space-y-3">
            <div className="space-y-2">
              {selectedFiles.map((file) => (
                <div
                  key={file.id}
                  className={`app-status flex items-center justify-between p-3 ${
                    file.known ? "app-status-success" : "app-status-error"
                  }`}
                >
                  <div className="min-w-0">
                    <span className="app-status-title block truncate text-sm">
                      {file.label || file.filename}
                    </span>
                    <span className="app-text-muted block truncate text-xs">
                      {file.filename}
                    </span>
                  </div>
                  <IconButton
                    type="button"
                    onClick={() => onRemoveFile(file.id)}
                    title={t("ontologyViewer.removeFile")}
                    className="app-action-link-danger p-1 hover:bg-transparent"
                  >
                    <TrashIcon className="h-4 w-4" />
                  </IconButton>
                </div>
              ))}
            </div>
            {missingFiles.length ? (
              <p className="app-error-text text-sm">
                {t("ontologyViewer.errors.missingFiles", {
                  files: missingFiles.map((file) => file.filename).join(", "),
                })}
              </p>
            ) : null}
            {unknownFiles.length ? (
              <p className="app-error-text text-sm">
                {t("ontologyViewer.errors.unknownFiles", {
                  files: unknownFiles.map((file) => file.filename).join(", "),
                })}
              </p>
            ) : null}
            {previewFile ? (
              <div>
                <p className="app-text-muted mb-1 text-xs font-medium">
                  {t("ontologyViewer.preview")}:
                </p>
                <TtlMonacoEditor
                  rawTtl={previewFile.ttlContent}
                  rawEditable={false}
                  height={160}
                />
              </div>
            ) : null}
          </div>
        ) : null}
      </div>

      {manifestLoading ? (
        <p className="app-help-text mt-0">{t("ontologyViewer.loadingManifest")}</p>
      ) : null}
      {manifestError ? (
        <p className="app-error-text mt-0">{manifestError}</p>
      ) : null}
      {fileReadError ? (
        <p className="app-error-text mt-0" role="alert">{fileReadError}</p>
      ) : null}

      <div className="pt-2">
        <p className="app-help-text mt-0">{t("ontologyViewer.importHint")}</p>
      </div>
    </ModalShell>
  );
}
