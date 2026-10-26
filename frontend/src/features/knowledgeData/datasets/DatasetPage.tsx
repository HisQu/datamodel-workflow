import { useCallback, useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { Link, useLocation, useParams } from "react-router";
import { getDataset, updateDataset } from "../../../api/knowledgeData/knowledgeDataApi";
import type { Dataset, DatasetVersionSummary } from "../../../api/knowledgeData/knowledgeDataDecoders";
import { appPaths } from "../../../shared/routing/appPaths";
import ErrorNotice from "../../../errors/ErrorNotice";
import { chosenProjectPermits, useProjects } from "../../../projects/projectContext";
import { formatTimeAgo } from "../../../shared/formatting/relativeTimes";
import { useLoad } from "../../../shared/loading/useLoad";
import AppButton from "../../../ui/buttons/AppButton";
import CopyReference from "../../../ui/content/CopyReference";
import LoadingIndicator from "../../../ui/feedback/LoadingIndicator";
import DefinitionListItem from "../../../ui/layout/DefinitionListItem";
import { useMemberNames } from "../../threads/data/useMemberNames";
import ResearchSpaceLink from "../ResearchSpaceLink";
import DatasetMetadataForm from "./DatasetMetadataForm";
import ExportDialog from "./ExportDialog";
import NewVersionForm from "./NewVersionForm";
import VersionChecks from "./VersionChecks";

/**
 * `/data/datasets/<dataset>`: a dataset's metadata and its immutable versions. A new
 * version freezes exactly the accepted results picked; each version downloads as the same
 * bytes every time and exports to the configured targets.
 */
export default function DatasetPage() {
  const { t } = useTranslation();
  const { datasetId = "" } = useParams();
  const { hash } = useLocation();
  const load = useCallback((signal: AbortSignal) => getDataset(datasetId, signal), [datasetId]);
  const dataset = useLoad(load);
  const projects = useProjects();
  const [editing, setEditing] = useState(false);
  const [exporting, setExporting] = useState<DatasetVersionSummary | null>(null);
  useEffect(() => {
    if (dataset.state.status === "loaded" && hash.startsWith("#version-")) {
      document.getElementById(hash.slice(1))?.scrollIntoView({ block: "nearest" });
    }
  }, [dataset.state, hash]);
  if (dataset.state.status === "loading") {
    return <LoadingIndicator label={t("common.loading")} className="py-10" />;
  }
  if (dataset.state.status === "failed") {
    return <ErrorNotice error={dataset.state.error} onRetry={dataset.reload} />;
  }
  const value = dataset.state.value;
  const canChange = chosenProjectPermits(projects, "propose_change");

  return (
    <div className="mx-auto max-w-5xl space-y-4 py-4">
      <header className="space-y-1">
        <Link to={appPaths.data()} className="app-link text-sm">← {t("sections.data")}</Link>
        <div className="flex flex-wrap items-center gap-2">
          <h2 className="app-title text-xl font-bold">{value.metadata.title}</h2>
          <CopyReference value={value.iri} label={t("data.dataset.copyIri")} />
        </div>
      </header>
      <section className="app-card space-y-2 p-3" aria-labelledby="dataset-metadata">
        <div className="flex items-center gap-2">
          <h3 id="dataset-metadata" className="app-title flex-1 text-base font-semibold">{t("data.dataset.metadata")}</h3>
          {canChange ? (
            <button type="button" className="app-link text-sm" onClick={() => { setEditing(!editing); }}>
              {editing ? t("common.cancel") : t("data.dataset.edit")}
            </button>
          ) : null}
        </div>
        {editing ? (
          <DatasetMetadataForm
            initial={value.metadata}
            submitLabel={t("data.dataset.save")}
            onSubmit={async (metadata) => {
              await updateDataset(value.datasetId, metadata);
              setEditing(false);
              dataset.refresh();
            }}
          />
        ) : (
          <Metadata dataset={value} />
        )}
      </section>
      <section className="app-card space-y-2 p-3" aria-labelledby="dataset-versions">
        <h3 id="dataset-versions" className="app-title text-base font-semibold">{t("data.dataset.versions")}</h3>
        <p className="app-text-muted text-xs">{t("data.dataset.versionsImmutable")}</p>
        <VersionList dataset={value} onExport={setExporting} />
      </section>
      {canChange ? (
        <section className="app-card space-y-2 p-3" aria-labelledby="dataset-new-version">
          <h3 id="dataset-new-version" className="app-title text-base font-semibold">{t("data.dataset.newVersion")}</h3>
          <NewVersionForm dataset={value} onCreated={dataset.refresh} />
        </section>
      ) : null}
      {exporting !== null ? (
        <ExportDialog datasetId={value.datasetId} version={exporting} canExport={canChange} onClose={() => { setExporting(null); }} />
      ) : null}
    </div>
  );
}

function Metadata({ dataset }: { dataset: Dataset }) {
  const { t } = useTranslation();
  const metadata = dataset.metadata;
  return (
    <dl className="space-y-1 text-sm">
      <DefinitionListItem term={t("data.dataset.fields.description")}>{metadata.description || "—"}</DefinitionListItem>
      <DefinitionListItem term={t("data.dataset.fields.licence")}>{metadata.licence}</DefinitionListItem>
      <DefinitionListItem term={t("data.dataset.fields.keywords")}>{metadata.keywords.join(", ") || "—"}</DefinitionListItem>
    </dl>
  );
}

function VersionList({ dataset, onExport }: { dataset: Dataset; onExport: (version: DatasetVersionSummary) => void }) {
  const { t, i18n } = useTranslation();
  const people = useMemberNames(dataset.projectId);
  if (dataset.versions.length === 0) {
    return <p className="app-text-muted text-sm">{t("data.dataset.noVersions")}</p>;
  }
  return (
    <ul className="space-y-2">
      {dataset.versions.map((version) => (
        <li id={`version-${version.number}`} key={version.number} className="app-surface flex flex-wrap items-center gap-2 rounded border p-2 text-sm">
          <span className="flex-1">
            <span className="flex items-center gap-1">
              <span className="font-semibold">{t("data.dataset.version", { number: version.number })}</span>
              <CopyReference value={version.packageDigest} label={t("data.dataset.copyDigest")} />
            </span>
            <span className="app-text-muted block text-xs">
              {t("data.dataset.versionFacts", {
                count: version.members,
                name: people.nameOf(version.createdBy),
                time: formatTimeAgo(version.createdAt, i18n.resolvedLanguage),
              })}
            </span>
          </span>
          <ResearchSpaceLink iri={version.iri} />
          <AppButton size="sm" onClick={() => { onExport(version); }}>
            {t("data.dataset.export")}
          </AppButton>
          <div className="w-full">
            <VersionChecks datasetId={dataset.datasetId} version={version} />
          </div>
        </li>
      ))}
    </ul>
  );
}
