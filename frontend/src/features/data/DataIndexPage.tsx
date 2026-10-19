import { useCallback, useState } from "react";
import { useTranslation } from "react-i18next";
import { Link, useNavigate } from "react-router";
import { createDataset, listDatasets } from "../../api/data/knowledgeDataApi";
import type { CurationState } from "../../api/data/knowledgeDataDecoders";
import { CURATION_STATES } from "../../api/data/knowledgeDataDecoders";
import { appPaths } from "../../app/appPaths";
import ErrorNotice from "../../errors/ErrorNotice";
import { chosenProjectPermits, useProjects } from "../../projects/projectContext";
import { useLoad } from "../../shared/loading/useLoad";
import LoadingIndicator from "../../ui/feedback/LoadingIndicator";
import { classNames } from "../../ui/styles/classNames";
import DatasetMetadataForm from "./datasets/DatasetMetadataForm";
import ExtractionList from "./extractions/ExtractionList";

/**
 * `/data`: the project's knowledge data. Datasets are licensed, versioned releases of
 * accepted results; extraction results come from Thread outputs and wait for a curator.
 */
export default function DataIndexPage() {
  const { t } = useTranslation();
  const projectId = useProjects().selectedProjectId;
  return (
    <div className="mx-auto max-w-5xl space-y-4 py-4">
      <h2 className="app-title text-xl font-bold">{t("sections.data")}</h2>
      <p className="app-text-muted max-w-3xl text-sm">{t("data.index.intro")}</p>
      {projectId === null ? (
        <Link to={appPaths.projects()} className="app-link text-sm underline">{t("threads.list.chooseProject")}</Link>
      ) : (
        <div className="grid gap-4 lg:grid-cols-2">
          <Datasets projectId={projectId} />
          <Extractions projectId={projectId} />
        </div>
      )}
    </div>
  );
}

export function DatasetList({ projectId, compact = false }: { projectId: string; compact?: boolean }) {
  const { t } = useTranslation();
  const load = useCallback((signal: AbortSignal) => listDatasets(projectId, signal), [projectId]);
  const datasets = useLoad(load);
  if (datasets.state.status === "loading") {
    return <LoadingIndicator label={t("common.loading")} />;
  }
  if (datasets.state.status === "failed") {
    return <ErrorNotice error={datasets.state.error} onRetry={datasets.reload} compact={compact} />;
  }
  if (datasets.state.value.length === 0) {
    return <p className={classNames("app-text-muted text-sm", compact ? "px-4 py-3" : "")}>{t("data.index.noDatasets")}</p>;
  }
  return (
    <ul className={compact ? "space-y-1 px-2 py-2" : "space-y-2"}>
      {datasets.state.value.map((dataset) => (
        <li key={dataset.datasetId}>
          <Link to={appPaths.dataset(dataset.datasetId)} className={classNames("app-card block hover:shadow", compact ? "p-2" : "p-3")}>
            <span className="app-title block text-sm font-semibold">{dataset.metadata.title}</span>
            <span className="app-text-muted block text-xs">
              {t("data.index.versions", { count: dataset.latestVersion })} · {dataset.metadata.licence}
            </span>
          </Link>
        </li>
      ))}
    </ul>
  );
}

function Datasets({ projectId }: { projectId: string }) {
  const { t } = useTranslation();
  const navigate = useNavigate();
  const projects = useProjects();
  const [creating, setCreating] = useState(false);
  return (
    <section className="space-y-2" aria-labelledby="datasets">
      <div className="flex items-center gap-2">
        <h3 id="datasets" className="app-title flex-1 text-base font-semibold">{t("data.index.datasets")}</h3>
        {chosenProjectPermits(projects, "propose_change") ? (
          <button type="button" className="app-link text-sm" onClick={() => { setCreating(!creating); }}>
            {creating ? t("common.cancel") : t("data.index.newDataset")}
          </button>
        ) : null}
      </div>
      {creating ? (
        <div className="app-card p-3">
          <DatasetMetadataForm
            submitLabel={t("data.index.createDataset")}
            onSubmit={async (metadata) => {
              const created = await createDataset(projectId, metadata);
              void navigate(appPaths.dataset(created.datasetId));
            }}
          />
        </div>
      ) : null}
      <DatasetList projectId={projectId} />
    </section>
  );
}

function Extractions({ projectId }: { projectId: string }) {
  const { t } = useTranslation();
  const [state, setState] = useState<CurationState | null>("proposed");
  const filters: readonly (CurationState | null)[] = [...CURATION_STATES, null];
  return (
    <section className="space-y-2" aria-labelledby="extractions">
      <h3 id="extractions" className="app-title text-base font-semibold">{t("data.index.extractions")}</h3>
      <div className="flex flex-wrap gap-2" role="tablist">
        {filters.map((candidate) => (
          <button
            key={candidate ?? "all"}
            type="button"
            role="tab"
            aria-selected={candidate === state}
            className={classNames("app-page-switcher-button rounded px-3 py-1 text-sm", candidate === state ? "app-nav-item-active" : "")}
            onClick={() => {
              setState(candidate);
            }}
          >
            {candidate === null ? t("data.index.all") : t(`data.states.${candidate}`)}
          </button>
        ))}
      </div>
      <ExtractionList projectId={projectId} state={state} />
    </section>
  );
}
