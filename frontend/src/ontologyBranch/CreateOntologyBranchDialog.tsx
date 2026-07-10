import React, { useMemo, useState } from "react";
import { useTranslation } from "react-i18next";
import { useAuth } from "../auth/AuthContext";
import { createApiClient } from "../api/client";
import AppButton from "../components/ui/AppButton";
import ModalShell from "../components/ui/ModalShell";
import {
  FORM_CONTROL_CLASS,
  FORM_LABEL_CLASS,
  FORM_LABEL_WITH_SPACING_CLASS,
} from "../components/ui/formStyles";
import OntologyImportDialog from "../components/ontology/OntologyImportDialog";
import VersionBumpDialog from "../components/VersionBump";
import { useOntologyBranch } from "./OntologyBranchContext";
import { calculateNextVersion, formatVersionWithoutPrefix } from "../utils/versionUtils";
import { ontologyVersionIdentity } from "../types/ontologyContracts";

type Step = "details" | "ontology" | "changelog";

interface CreateOntologyBranchDialogProps {
  isOpen: boolean;
  onClose: () => void;
}

function slugFromName(value: string): string {
  return value
    .trim()
    .toLowerCase()
    .replace(/[^a-z0-9_-]+/g, "_")
    .replace(/^_+|_+$/g, "")
    .replace(/_{2,}/g, "_");
}

function isValidBranchSlug(value: string): boolean {
  return /^[a-z0-9][a-z0-9_-]*$/.test(value) && value !== "main";
}

export default function CreateOntologyBranchDialog({
  isOpen,
  onClose,
}: CreateOntologyBranchDialogProps) {
  const { t } = useTranslation();
  const { fetchJSON } = useAuth();
  const api = createApiClient(fetchJSON);
  const { branches, refreshBranches, setActiveBranch } = useOntologyBranch();

  const [step, setStep] = useState<Step>("details");
  const [branchName, setBranchName] = useState("");
  const [branchSlug, setBranchSlug] = useState("");
  const [slugTouched, setSlugTouched] = useState(false);
  const [ttlFile, setTtlFile] = useState<File | null>(null);
  const [ttlContent, setTtlContent] = useState("");
  const [error, setError] = useState<string | null>(null);

  const branchExists = useMemo(
    () => branches.some((branch) => branch.branch_slug === branchSlug),
    [branchSlug, branches]
  );
  const slugValid = isValidBranchSlug(branchSlug);
  const canContinueDetails = Boolean(branchName.trim()) && slugValid && !branchExists;

  const resetAndClose = () => {
    setStep("details");
    setBranchName("");
    setBranchSlug("");
    setSlugTouched(false);
    setTtlFile(null);
    setTtlContent("");
    setError(null);
    onClose();
  };

  const handleBranchNameChange = (value: string) => {
    setBranchName(value);
    if (!slugTouched) {
      setBranchSlug(slugFromName(value));
    }
  };

  const handleFileRead = (file: File) => {
    setTtlFile(file);
    const reader = new FileReader();
    reader.onload = (event) => {
      setTtlContent((event.target?.result as string) || "");
    };
    reader.readAsText(file);
  };

  const clearFile = () => {
    setTtlFile(null);
    setTtlContent("");
  };

  const createBranch = async (versionType: "major" | "minor" | "patch", changelog: string) => {
    if (!ttlContent.trim()) {
      setError(t("ontologyBranch.errors.ttlRequired"));
      return false;
    }

    try {
      setError(null);
      const version = formatVersionWithoutPrefix(
        calculateNextVersion("0.0.0", versionType)
      );
      const response = await api.post<{
        success?: boolean;
        branch?: { branch_slug?: string };
        message?: string;
        detail?: string;
      }>("/api/github_ontology/branches", {
        ontology_identity: ontologyVersionIdentity(branchSlug, version),
        branch_name: branchName,
        ttl_content: ttlContent,
        changelog_entry: changelog,
      });

      if (!response?.success) {
        throw new Error(response?.detail || response?.message || t("ontologyBranch.errors.createFailed"));
      }

      await refreshBranches();
      setActiveBranch(response.branch?.branch_slug || branchSlug);
      resetAndClose();
      return true;
    } catch (requestError) {
      setError(
        requestError instanceof Error
          ? requestError.message
          : t("ontologyBranch.errors.createFailed")
      );
      return false;
    }
  };

  if (!isOpen) {
    return null;
  }

  if (step === "ontology") {
    return (
      <OntologyImportDialog
        isOpen={true}
        title={t("ontologyBranch.importTitle")}
        actionLabel={t("ontologyBranch.continue")}
        ttlFile={ttlFile}
        ttlContent={ttlContent}
        canPushToGithub={Boolean(ttlFile && ttlContent.trim())}
        onClose={() => setStep("details")}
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
        onRemoveFile={clearFile}
        onPushToGithub={() => setStep("changelog")}
        t={t}
      />
    );
  }

  if (step === "changelog") {
    return (
      <>
        <VersionBumpDialog
          isOpen={true}
          currentVersion="v0.0.0"
          onClose={() => setStep("ontology")}
          onSubmit={createBranch}
        />
        {error ? (
          <div className="pointer-events-none fixed inset-x-0 bottom-6 z-[80] flex justify-center px-4">
            <div className="app-status app-status-error max-w-xl p-3 text-sm">
              {error}
            </div>
          </div>
        ) : null}
      </>
    );
  }

  return (
    <ModalShell
      title={t("ontologyBranch.title")}
      subtitle={t("ontologyBranch.subtitle")}
      onClose={resetAndClose}
      size="md"
      footer={
        <div className="flex justify-end gap-2">
          <AppButton type="button" variant="secondary" onClick={resetAndClose}>
            {t("common.cancel")}
          </AppButton>
          <AppButton
            type="button"
            variant="primary"
            disabled={!canContinueDetails}
            onClick={() => setStep("ontology")}
          >
            {t("ontologyBranch.continue")}
          </AppButton>
        </div>
      }
    >
      <div className="space-y-4">
        <div>
          <label htmlFor="ontology-branch-name" className={FORM_LABEL_CLASS}>
            {t("ontologyBranch.name")}
          </label>
          <input
            id="ontology-branch-name"
            className={FORM_CONTROL_CLASS}
            value={branchName}
            onChange={(event) => handleBranchNameChange(event.target.value)}
            placeholder={t("ontologyBranch.namePlaceholder")}
          />
        </div>

        <div>
          <label htmlFor="ontology-branch-slug" className={FORM_LABEL_WITH_SPACING_CLASS}>
            {t("ontologyBranch.slug")}
          </label>
          <input
            id="ontology-branch-slug"
            className={FORM_CONTROL_CLASS}
            value={branchSlug}
            onChange={(event) => {
              setSlugTouched(true);
              setBranchSlug(slugFromName(event.target.value));
            }}
            placeholder={t("ontologyBranch.slugPlaceholder")}
          />
          <p className="app-help-text">{t("ontologyBranch.slugHint")}</p>
          {!slugValid && branchSlug ? (
            <p className="app-error-text mt-1">{t("ontologyBranch.errors.invalidSlug")}</p>
          ) : null}
          {branchExists ? (
            <p className="app-error-text mt-1">{t("ontologyBranch.errors.exists")}</p>
          ) : null}
        </div>
      </div>
    </ModalShell>
  );
}
