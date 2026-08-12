import React, { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { IOntology } from "../../types/regestTypes";
import { WorkflowDialogState } from "../../types/workflowTypes";
import { calculateNextVersion, formatVersionWithoutPrefix } from "../../utils/versionUtils";
import VersionBumpDialog from "../VersionBump";
import { useAuth } from "../../auth/AuthContext";
import OntologyGenerationDialog from "./OntologyGenerationDialog";
import OntologyReviewDialog from "./OntologyReviewDialog";
import {
  OntologyGeneratedData,
  ontologyVersionIdentity,
} from "../../types/ontologyContracts";
import { useTranslation } from "react-i18next";
import { apiUrl } from "../../config/api";
import { createApiClient } from "../../api/client";
import { normalizeTagVersion, useGithubTags } from "../../hooks/useGithubTags";
import { useOntologyBranch } from "../../ontologyBranch/OntologyBranchContext";
import { withBranchQuery } from "../../ontologyBranch/branchUrls";
import ActionBar from "../ui/ActionBar";
import AppButton from "../ui/AppButton";
import DropdownChevron from "../ui/DropdownChevron";
import DropdownPopover from "../ui/DropdownPopover";
import OntologyContentView from "./OntologyContentView";
import OntologyImportDialog from "./OntologyImportDialog";
import OntologyVersionsDialog from "./OntologyVersionsDialog";
import StatusMessage from "../ui/StatusMessage";

interface OntologyFieldProps {
  ontology?: IOntology;
  generationPlaceholder?: boolean;
  regestId?: string;
  annotationVersion?: string;
  onDataUpdate?: () => Promise<void>;
  dialogState?: WorkflowDialogState;
  ontologyReviewVersionFromUrl?: string;
  onDialogStateChange?: (
    nextState: WorkflowDialogState,
    payload?: { nerVersion?: string; ontologyVersion?: string }
  ) => void;
}

interface OntologyFilesResponse {
  success?: boolean;
  files?: {
    ttl_raw?: { content?: string };
    ttl_processed?: { content?: string };
  };
  changelog_entry?: string;
  error?: string;
}
const FETCH_ONTOLOGY_FILES_FALLBACK_ERROR = "Failed to fetch ontology files.";

const OntologyField: React.FC<OntologyFieldProps> = ({
  ontology,
  generationPlaceholder = false,
  regestId,
  annotationVersion,
  onDataUpdate,
  dialogState = "none",
  ontologyReviewVersionFromUrl = "",
  onDialogStateChange,
}) => {
  const { t, i18n } = useTranslation();
  const { fetchJSON } = useAuth();
  const { activeBranch } = useOntologyBranch();
  const api = createApiClient(fetchJSON);

  const [ontologyDropdownOpen, setOntologyDropdownOpen] = useState(false);
  const ontologyDropdownRef = useRef<HTMLDivElement>(null);

  const [ontologyImportOpen, setOntologyImportOpen] = useState(false);
  const [ontologyVersionsOpen, setOntologyVersionsOpen] = useState(false);
  const [versionBumpDialogOpen, setVersionBumpDialogOpen] = useState(false);
  const [ttlContent, setTtlContent] = useState("");
  const [ttlFile, setTtlFile] = useState<File | null>(null);
  const [ontologyFileContent, setOntologyFileContent] = useState<{ ttl_processed?: string } | null>(null);
  const [ontologyChangelogEntry, setOntologyChangelogEntry] = useState<string>("");
  const [selectedOntologyTag, setSelectedOntologyTag] = useState("");

  const [generationDialogOpen, setGenerationDialogOpen] = useState(false);
  const [reviewDialogOpen, setReviewDialogOpen] = useState(false);
  const [generatedOntologyData, setGeneratedOntologyData] = useState<OntologyGeneratedData | null>(null);
  const [generatedVersion, setGeneratedVersion] = useState("");
  const loadedBranchRef = useRef("");

  const {
    tags: ontologyTags,
    loading: ontologyVersionsLoading,
    error: ontologyVersionsError,
    reload: reloadOntologyVersions,
  } = useGithubTags({ api, kind: "ontology", branch: activeBranch });

  const latestOntologyVersion = normalizeTagVersion(ontologyTags[0]?.name || "");
  const versionOptions = useMemo(
    () =>
      ontologyTags.map((tag) => ({
        value: tag.name,
        label: tag.name,
      })),
    [ontologyTags]
  );

  useEffect(() => {
    if (loadedBranchRef.current === activeBranch) {
      return;
    }
    loadedBranchRef.current = activeBranch;
    setSelectedOntologyTag("");
    setOntologyFileContent(null);
    setOntologyChangelogEntry("");
    void reloadOntologyVersions();
  }, [activeBranch, reloadOntologyVersions]);

  useEffect(() => {
    const ontologyVersionTag = ontology?.version ? `v${ontology.version}` : "";
    setSelectedOntologyTag((previous) => {
      if (previous && ontologyTags.some((tag) => tag.name === previous)) {
        return previous;
      }
      const matching = ontologyTags.find((tag) => tag.name === ontologyVersionTag);
      return matching?.name || ontologyTags[0]?.name || "";
    });
  }, [ontology?.version, ontologyTags]);

  useEffect(() => {
    setGenerationDialogOpen(false);
    setReviewDialogOpen(false);
    setGeneratedOntologyData(null);
    setGeneratedVersion("");
  }, [regestId]);

  useEffect(() => {
    if (dialogState === "ontology-generate") {
      setGenerationDialogOpen(true);
      setReviewDialogOpen(false);
      return;
    }
    if (dialogState === "ontology-review") {
      const versionForReview = ontologyReviewVersionFromUrl || generatedVersion;
      if (versionForReview) {
        setGeneratedVersion(versionForReview);
        setReviewDialogOpen(true);
      } else {
        setReviewDialogOpen(false);
      }
      setGenerationDialogOpen(false);
      return;
    }
    setGenerationDialogOpen(false);
    setReviewDialogOpen(false);
  }, [dialogState, generatedVersion, ontologyReviewVersionFromUrl]);

  useEffect(() => {
    const closeDropdown = (event: MouseEvent) => {
      if (
        ontologyDropdownRef.current &&
        !ontologyDropdownRef.current.contains(event.target as Node)
      ) {
        setOntologyDropdownOpen(false);
      }
    };
    document.addEventListener("mousedown", closeDropdown);
    return () => document.removeEventListener("mousedown", closeDropdown);
  }, []);

  const fetchOntologyFiles = useCallback(
    async (tag: string) => {
      try {
        const response = await fetchJSON<OntologyFilesResponse>(
          apiUrl(withBranchQuery(`/api/github_ontology/files/${tag}`, activeBranch))
        );
        if (!response.success || !response.files) {
          throw new Error(response.error || FETCH_ONTOLOGY_FILES_FALLBACK_ERROR);
        }
        setOntologyFileContent({
          ttl_processed: response.files.ttl_processed?.content,
        });
        setOntologyChangelogEntry(response.changelog_entry || "");
      } catch {
        setOntologyFileContent(null);
        setOntologyChangelogEntry("");
      }
    },
    [activeBranch, fetchJSON]
  );

  useEffect(() => {
    if (!ontologyVersionsOpen || !selectedOntologyTag) {
      return;
    }
    void fetchOntologyFiles(selectedOntologyTag);
  }, [fetchOntologyFiles, ontologyVersionsOpen, selectedOntologyTag]);

  const clearImportedFile = () => {
    setTtlFile(null);
    setTtlContent("");
  };

  const handleOntologyVersionSubmit = async (
    versionType: "major" | "minor" | "patch",
    commitMessage: string
  ): Promise<boolean> => {
    if (!ttlFile) {
      throw new Error(t("ontologyField.errors.noFileSelected"));
    }

    if (!ttlContent.trim()) {
      throw new Error(t("ontologyField.errors.ttlEmpty"));
    }

    const baseVersion = latestOntologyVersion || "0.0.0";
    const nextVersion = formatVersionWithoutPrefix(calculateNextVersion(baseVersion, versionType));

    const response = await fetchJSON<{ success?: boolean; error?: string; message?: string }>(
      apiUrl("/api/github_ontology/upload"),
      {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          ttl_content: ttlContent,
          ontology_identity: ontologyVersionIdentity(activeBranch, nextVersion),
          changelog_entry: commitMessage,
          commit_prefix: `[${versionType.toUpperCase()}] `,
        }),
      }
    );

    if (!response.success) {
      throw new Error(
        response.error || response.message || t("ontologyField.errors.uploadFailed")
      );
    }

    clearImportedFile();
    setVersionBumpDialogOpen(false);
    setOntologyImportOpen(false);
    void reloadOntologyVersions();
    return true;
  };

  const handleFileRead = (file: File) => {
    setTtlFile(file);
    const reader = new FileReader();
    reader.onload = (event) => {
      setTtlContent((event.target?.result as string) || "");
    };
    reader.readAsText(file);
  };

  const handleGenerationSuccess = (data: OntologyGeneratedData, version: string) => {
    setGeneratedOntologyData(data);
    setGeneratedVersion(version);
    setGenerationDialogOpen(false);
    setReviewDialogOpen(true);
    onDialogStateChange?.("ontology-review", { ontologyVersion: version });
  };

  const handleRetryGeneration = () => {
    setReviewDialogOpen(false);
    setGeneratedVersion("");
    setGenerationDialogOpen(true);
    onDialogStateChange?.("ontology-generate");
  };

  return (
    <div>
      <div className="flex items-center justify-between px-4 sm:px-0">
        <h3 className="app-title text-base font-semibold">
          {t("ontologyField.title")}
          {ontology?.version ? (
            <span className="app-text-muted ml-2 text-sm font-normal">v{ontology.version}</span>
          ) : null}
        </h3>

        {ontology?.date ? (
          <span className="app-text-muted text-sm">
            {t("ontologyField.createdAt", {
              date: new Date(ontology.date).toLocaleDateString(
                i18n.language === "en" ? "en-US" : "de-DE"
              ),
            })}
          </span>
        ) : null}

        <ActionBar>
          {regestId ? (
            <AppButton
              type="button"
              onClick={() => {
                setGeneratedOntologyData(null);
                setGeneratedVersion("");
                setReviewDialogOpen(false);
                setGenerationDialogOpen(true);
                onDialogStateChange?.("ontology-generate");
              }}
              variant="primary"
              size="sm"
            >
              {t("ontologyField.generate")}
            </AppButton>
          ) : null}

          <div className="app-dropdown-anchor" ref={ontologyDropdownRef}>
            <AppButton
              type="button"
              onClick={() => setOntologyDropdownOpen((previous) => !previous)}
              variant="secondary"
              size="sm"
            >
              {t("ontologyField.versioning")}
              <DropdownChevron open={ontologyDropdownOpen} />
            </AppButton>

            <DropdownPopover open={ontologyDropdownOpen} align="right" width="md">
              <div className="app-dropdown-panel-content">
                {ontology?.version ? (
                  <p className="app-dropdown-panel-text">
                    {t("ontologyField.version", { version: ontology.version })}
                  </p>
                ) : (
                  <p className="app-help-text">{t("ontologyField.noVersionHint")}</p>
                )}
                <div className="app-dropdown-panel-actions">
                  <AppButton
                    type="button"
                    onClick={() => {
                      setOntologyImportOpen(true);
                      setOntologyDropdownOpen(false);
                    }}
                    variant="primary"
                    size="sm"
                    fullWidth={true}
                  >
                    {t("ontologyField.import")}
                  </AppButton>
                  <AppButton
                    type="button"
                    onClick={() => {
                      setOntologyVersionsOpen(true);
                      setOntologyDropdownOpen(false);
                      if (ontologyTags.length === 0 && !ontologyVersionsLoading) {
                        void reloadOntologyVersions();
                      }
                    }}
                    variant="primary"
                    size="sm"
                    fullWidth={true}
                  >
                    {t("ontologyField.fullView")}
                  </AppButton>
                </div>
              </div>
            </DropdownPopover>
          </div>
        </ActionBar>
      </div>

      {generationPlaceholder ? (
        <StatusMessage tone="warning" className="mt-4">
          {t("generationPlaceholder.detailHint")}
        </StatusMessage>
      ) : null}

      {ontology && ontology.tbox && ontology.tbox.length > 1 ? (
        <OntologyContentView ontology={ontology} t={t} />
      ) : null}

      <OntologyImportDialog
        isOpen={ontologyImportOpen}
        ttlFile={ttlFile}
        ttlContent={ttlContent}
        canPushToGithub={Boolean(ttlFile && ttlContent.trim())}
        onClose={() => {
          setOntologyImportOpen(false);
          clearImportedFile();
        }}
        onFileInputChange={(event) => {
          const file = event.target.files?.[0];
          if (file) {
            handleFileRead(file);
          }
        }}
        onDragOver={(event) => {
          event.preventDefault();
          event.stopPropagation();
        }}
        onDrop={(event) => {
          event.preventDefault();
          event.stopPropagation();
          const file = event.dataTransfer.files?.[0];
          if (file && file.name.endsWith(".ttl")) {
            handleFileRead(file);
          }
        }}
        onRemoveFile={clearImportedFile}
        onPushToGithub={() => setVersionBumpDialogOpen(true)}
        t={t}
      />

      <VersionBumpDialog
        isOpen={versionBumpDialogOpen}
        onClose={() => setVersionBumpDialogOpen(false)}
        onSubmit={handleOntologyVersionSubmit}
        currentVersion={latestOntologyVersion || "0.0.0"}
      />

      <OntologyVersionsDialog
        isOpen={ontologyVersionsOpen}
        onClose={() => setOntologyVersionsOpen(false)}
        selectedTag={selectedOntologyTag}
        options={versionOptions}
        onSelectTag={setSelectedOntologyTag}
        loading={ontologyVersionsLoading}
        error={ontologyVersionsError}
        ttlProcessedContent={ontologyFileContent?.ttl_processed}
        changelogEntry={ontologyChangelogEntry}
        t={t}
      />

      <OntologyGenerationDialog
        isOpen={generationDialogOpen}
        onClose={() => {
          setGenerationDialogOpen(false);
          onDialogStateChange?.("none");
        }}
        regestId={regestId || ""}
        currentAnnotationVersion={annotationVersion}
        onGenerationSuccess={handleGenerationSuccess}
      />

      <OntologyReviewDialog
        isOpen={reviewDialogOpen}
        onClose={() => {
          setReviewDialogOpen(false);
          setGeneratedOntologyData(null);
          setGeneratedVersion("");
          onDialogStateChange?.("none");
        }}
        regestId={regestId || ""}
        version={generatedVersion}
        targetOntologyVersion={generatedVersion}
        annotationVersion={annotationVersion || ""}
        generatedData={generatedOntologyData}
        onRetry={handleRetryGeneration}
        onApplied={async () => {
          await onDataUpdate?.();
        }}
      />
    </div>
  );
};

export default OntologyField;
