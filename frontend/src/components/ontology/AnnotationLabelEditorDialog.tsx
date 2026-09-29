import React, { useEffect, useMemo, useState } from "react";
import { useTranslation } from "react-i18next";
import { createApiClient } from "../../api/client";
import { useAuth } from "../../auth/AuthContext";
import AppButton from "../ui/AppButton";
import LoadingIndicator from "../ui/LoadingIndicator";
import ModalShell from "../ui/ModalShell";
import StatusMessage from "../ui/StatusMessage";
import { FORM_CONTROL_CLASS } from "../ui/formStyles";

export interface AnnotationLabelOption {
  id: string;
  label: string;
  iri: string;
}

export interface OntologyLabelFileContent {
  id: string;
  ttl_content: string;
}

interface AnnotationLabelOptionsResponse {
  success?: boolean;
  options?: AnnotationLabelOption[];
  selected_labels?: string[];
  detail?: string;
  message?: string;
  error?: string;
}

interface AnnotationLabelEditorDialogProps {
  isOpen: boolean;
  branch: string;
  ontologyFiles: OntologyLabelFileContent[];
  initialSelection?: string[] | null;
  onClose: () => void;
  onSubmit: (labels: string[]) => void;
}

export default function AnnotationLabelEditorDialog({
  isOpen,
  branch,
  ontologyFiles,
  initialSelection = null,
  onClose,
  onSubmit,
}: AnnotationLabelEditorDialogProps) {
  const { t } = useTranslation();
  const { fetchJSON } = useAuth();
  const api = createApiClient(fetchJSON);
  const [options, setOptions] = useState<AnnotationLabelOption[]>([]);
  const [selectedLabels, setSelectedLabels] = useState<string[]>([]);
  const [search, setSearch] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const filesPayload = useMemo(
    () => ontologyFiles.map(({ id, ttl_content }) => ({ id, ttl_content })),
    [ontologyFiles]
  );

  useEffect(() => {
    if (!isOpen) {
      return;
    }
    let active = true;
    setLoading(true);
    setError(null);
    setOptions([]);
    setSelectedLabels([]);
    setSearch("");

    void api
      .post<AnnotationLabelOptionsResponse>(
        "/api/github_ontology/annotation-label-options",
        { branch, ontology_files: filesPayload }
      )
      .then((response) => {
        if (!response.success) {
          throw new Error(
            response.detail ||
              response.error ||
              response.message ||
              t("annotationLabelEditor.loadFailed")
          );
        }
        if (active) {
          const nextOptions = response.options || [];
          const availableIds = new Set(nextOptions.map((option) => option.id));
          setOptions(nextOptions);
          setSelectedLabels(
            initialSelection === null
              ? response.selected_labels || []
              : initialSelection.filter((label) => availableIds.has(label))
          );
        }
      })
      .catch((requestError) => {
        if (active) {
          setError(
            requestError instanceof Error
              ? requestError.message
              : t("annotationLabelEditor.loadFailed")
          );
        }
      })
      .finally(() => {
        if (active) {
          setLoading(false);
        }
      });

    return () => {
      active = false;
    };
  }, [api, branch, filesPayload, initialSelection, isOpen, t]);

  const filteredOptions = useMemo(() => {
    const normalizedSearch = search.trim().toLocaleLowerCase();
    if (!normalizedSearch) {
      return options;
    }
    return options.filter(
      (option) =>
        option.label.toLocaleLowerCase().includes(normalizedSearch) ||
        option.id.toLocaleLowerCase().includes(normalizedSearch) ||
        option.iri.toLocaleLowerCase().includes(normalizedSearch)
    );
  }, [options, search]);
  const selectedSet = useMemo(() => new Set(selectedLabels), [selectedLabels]);

  const toggleLabel = (id: string) => {
    setSelectedLabels((previous) =>
      previous.includes(id) ? previous.filter((label) => label !== id) : [...previous, id]
    );
  };

  const selectVisible = () => {
    setSelectedLabels((previous) => {
      const next = new Set(previous);
      filteredOptions.forEach((option) => next.add(option.id));
      return options.filter((option) => next.has(option.id)).map((option) => option.id);
    });
  };

  const clearSelection = () => setSelectedLabels([]);

  if (!isOpen) {
    return null;
  }

  return (
    <ModalShell
      title={t("annotationLabelEditor.title")}
      subtitle={t("annotationLabelEditor.subtitle")}
      onClose={onClose}
      closeDisabled={loading}
      size="2xl"
      bodyClassName="max-h-[calc(92vh-156px)] space-y-4 overflow-y-auto px-6 py-4"
      footer={
        <div className="flex items-center justify-between gap-3">
          <span className="app-text-muted text-sm">
            {t("annotationLabelEditor.selectedCount", { count: selectedLabels.length })}
          </span>
          <div className="flex gap-2">
            <AppButton type="button" variant="secondary" onClick={onClose} disabled={loading}>
              {t("common.cancel")}
            </AppButton>
            <AppButton
              type="button"
              variant="primary"
              onClick={() => onSubmit(selectedLabels)}
              disabled={loading || Boolean(error) || !options.length || !selectedLabels.length}
            >
              {t("annotationLabelEditor.continue")}
            </AppButton>
          </div>
        </div>
      }
    >
      {loading ? (
        <LoadingIndicator label={t("annotationLabelEditor.loading")} className="py-8" />
      ) : null}
      {error ? (
        <StatusMessage tone="error" title={t("annotationLabelEditor.loadError")}>
          {error}
        </StatusMessage>
      ) : null}
      {!loading && !error && !options.length ? (
        <StatusMessage tone="warning">{t("annotationLabelEditor.noOptions")}</StatusMessage>
      ) : null}
      {!loading && !error && options.length ? (
        <>
          <input
            type="search"
            value={search}
            onChange={(event) => setSearch(event.target.value)}
            placeholder={t("annotationLabelEditor.search")}
            aria-label={t("annotationLabelEditor.search")}
            className={FORM_CONTROL_CLASS}
          />
          <div className="flex flex-wrap gap-2">
            <AppButton type="button" size="sm" variant="secondary" onClick={selectVisible}>
              {t("annotationLabelEditor.selectVisible")}
            </AppButton>
            <AppButton type="button" size="sm" variant="secondary" onClick={clearSelection}>
              {t("annotationLabelEditor.clearSelection")}
            </AppButton>
          </div>
          <div className="max-h-[45vh] overflow-y-auto rounded border border-[var(--app-border)] divide-y divide-[var(--app-border)]">
            {filteredOptions.map((option) => (
              <label
                key={option.id}
                className="flex cursor-pointer items-start gap-3 px-3 py-2 hover:bg-black/5"
              >
                <input
                  type="checkbox"
                  checked={selectedSet.has(option.id)}
                  onChange={() => toggleLabel(option.id)}
                  className="mt-1"
                />
                <span className="min-w-0">
                  <span className="app-text block text-sm font-medium">{option.label}</span>
                  <span className="app-text-muted block break-all text-xs">
                    {option.id}
                  </span>
                </span>
              </label>
            ))}
            {!filteredOptions.length ? (
              <p className="app-text-muted px-3 py-5 text-sm">
                {t("annotationLabelEditor.noMatches")}
              </p>
            ) : null}
          </div>
        </>
      ) : null}
    </ModalShell>
  );
}
