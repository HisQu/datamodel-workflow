import { useState } from "react";
import { useTranslation } from "react-i18next";
import { Link, useNavigate } from "react-router";
import { createDataset } from "../../api/knowledgeData/knowledgeDataApi";
import type { CurationState } from "../../api/knowledgeData/knowledgeDataDecoders";
import { CURATION_STATES } from "../../api/knowledgeData/knowledgeDataDecoders";
import { appPaths } from "../../shared/routing/appPaths";
import { chosenProjectPermits, useProjects } from "../../projects/projectContext";
import AppButton from "../../ui/buttons/AppButton";
import { classNames } from "../../ui/styles/classNames";
import DatasetMetadataForm from "./datasets/DatasetMetadataForm";
import ExtractionList from "./extractions/ExtractionList";

/**
 * `/data`: the project's extraction results, which come from Thread outputs and wait for a
 * curator, and a new dataset. The datasets themselves, licensed and versioned releases of
 * accepted results, are listed in the sidebar.
 */
export default function DataIndexPage() {
  const { t } = useTranslation();
  const projectId = useProjects().selectedProjectId;
  return (
    <div className="mx-auto max-w-5xl space-y-4 py-4">
      {projectId === null ? (
        <>
          <h2 className="app-title text-xl font-bold">{t("sections.data")}</h2>
          <Link to={appPaths.projects()} className="app-link text-sm underline">{t("threads.list.chooseProject")}</Link>
        </>
      ) : (
        <>
          <NewDataset projectId={projectId} />
          <Extractions projectId={projectId} />
        </>
      )}
    </div>
  );
}


/** The page title with "New dataset", and its form while open. */
function NewDataset({ projectId }: { projectId: string }) {
  const { t } = useTranslation();
  const navigate = useNavigate();
  const projects = useProjects();
  const [creating, setCreating] = useState(false);
  return (
    <>
      <div className="flex items-center gap-2">
        <h2 className="app-title flex-1 text-xl font-bold">{t("sections.data")}</h2>
        {chosenProjectPermits(projects, "propose_change") ? (
          <AppButton variant="secondary" size="sm" onClick={() => { setCreating(!creating); }}>
            {creating ? t("common.cancel") : t("data.index.newDataset")}
          </AppButton>
        ) : null}
      </div>
      <p className="app-text-muted text-sm">{t("data.index.intro")}</p>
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
    </>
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
