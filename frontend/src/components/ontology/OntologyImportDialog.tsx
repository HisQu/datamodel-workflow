import React from "react";
import { TrashIcon } from "@heroicons/react/24/outline";
import ModalShell from "../ui/ModalShell";
import AppButton from "../ui/AppButton";
import IconButton from "../ui/IconButton";

interface OntologyImportDialogProps {
  isOpen: boolean;
  title?: string;
  actionLabel?: string;
  ttlFile: File | null;
  ttlContent: string;
  canPushToGithub: boolean;
  onClose: () => void;
  onFileInputChange: (event: React.ChangeEvent<HTMLInputElement>) => void;
  onDragOver: (event: React.DragEvent) => void;
  onDrop: (event: React.DragEvent) => void;
  onRemoveFile: () => void;
  onPushToGithub: () => void;
  t: (key: string, options?: Record<string, unknown>) => string;
}

export default function OntologyImportDialog({
  isOpen,
  title,
  actionLabel,
  ttlFile,
  ttlContent,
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
          {ttlFile ? (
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
        <label className="app-label app-label-spaced">{t("ontologyViewer.ttlFile")}</label>
        {!ttlFile ? (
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
              onChange={onFileInputChange}
              className="hidden"
            />
            <p className="app-text-muted text-sm">{t("ontologyViewer.ttlDropzone")}</p>
            <p className="app-help-text mt-1">{t("ontologyViewer.ttlFormat")}</p>
          </div>
        ) : (
          <div className="space-y-3">
            <div className="app-status app-status-success flex items-center justify-between p-3">
              <span className="app-status-title text-sm">{ttlFile.name}</span>
              <IconButton
                type="button"
                onClick={onRemoveFile}
                title={t("ontologyViewer.removeFile")}
                className="app-action-link-danger p-1 hover:bg-transparent"
              >
                <TrashIcon className="h-4 w-4" />
              </IconButton>
            </div>
            <div>
              <p className="app-text-muted mb-1 text-xs font-medium">{t("ontologyViewer.preview")}:</p>
              <div className="app-code-panel max-h-40 overflow-y-auto whitespace-pre-wrap p-3 font-mono text-xs">
                {ttlContent}
              </div>
            </div>
          </div>
        )}
      </div>

      <div className="pt-2">
        <p className="app-help-text mt-0">{t("ontologyViewer.importHint")}</p>
      </div>
    </ModalShell>
  );
}
