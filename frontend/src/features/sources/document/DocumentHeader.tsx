import { useTranslation } from "react-i18next";
import { milestoneOf } from "../../../milestones/plannedFeatures";
import AppButton from "../../../ui/buttons/AppButton";
import ActionBar from "../../../ui/layout/ActionBar";
import { formatVersionForDisplay } from "./documentVersions";

interface DocumentHeaderProps {
  documentId: string;
  /** The exact version once known; `null` while the latest version is still loading. */
  version: string | null;
  ontologyBeside: boolean;
  onToggleOntologyBeside: () => void;
}

/** Title and actions of a document page; shown whether or not the document has loaded. */
export default function DocumentHeader({ documentId, version, ontologyBeside, onToggleOntologyBeside }: DocumentHeaderProps) {
  const { t } = useTranslation();

  return (
    <header className="space-y-1 px-4 pt-4 sm:px-0">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <h2 className="app-text text-xl font-bold">
          {t("sources.document.title", { documentId })}
          {version === null ? null : (
            <span className="app-chip ml-2 px-2 py-1 text-sm font-normal" title={version}>
              {t("sources.document.version", { version: formatVersionForDisplay(version) })}
            </span>
          )}
        </h2>
        <ActionBar>
          <AppButton
            type="button"
            variant="primary"
            size="sm"
            disabled={true}
            title={t("milestones.comingIn", { milestone: milestoneOf("threads") })}
          >
            {t("sources.document.startThread")}
          </AppButton>
          <AppButton type="button" variant="secondary" size="sm" onClick={onToggleOntologyBeside} aria-pressed={ontologyBeside}>
            {ontologyBeside ? t("sources.document.closeOntologyBeside") : t("sources.document.openOntologyBeside")}
          </AppButton>
        </ActionBar>
      </div>
      <p className="app-text-muted text-xs">
        {t("sources.document.startThreadLater", { milestone: milestoneOf("threads") })}
      </p>
    </header>
  );
}
