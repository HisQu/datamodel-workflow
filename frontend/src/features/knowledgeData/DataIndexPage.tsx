import { useState } from "react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router";
import type { CurationState } from "../../api/knowledgeData/knowledgeDataDecoders";
import { CURATION_STATES } from "../../api/knowledgeData/knowledgeDataDecoders";
import { appPaths } from "../../shared/routing/appPaths";
import { useProjects } from "../../projects/projectContext";
import ExtractionList from "./extractions/ExtractionList";
import SegmentedControl from "../../ui/navigation/SegmentedControl";

/**
 * `/data`: the project's extraction results, which come from Thread outputs and wait for a
 * curator. Accepted results are released from the Ontology page (K-12, F2): there is no
 * "new dataset" here, since the first release creates it.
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
          <h2 className="app-title text-xl font-bold">{t("sections.data")}</h2>
          <p className="app-text-muted text-sm">{t("data.index.intro")}</p>
          <Extractions projectId={projectId} />
        </>
      )}
    </div>
  );
}


function Extractions({ projectId }: { projectId: string }) {
  const { t } = useTranslation();
  const [state, setState] = useState<CurationState | null>("proposed");
  const filters: readonly (CurationState | "all")[] = [...CURATION_STATES, "all"];
  return (
    <section className="space-y-2" aria-labelledby="extractions">
      <h3 id="extractions" className="app-title text-base font-semibold">{t("data.index.extractions")}</h3>
      <SegmentedControl
        label={t("data.index.extractions")}
        options={filters.map((candidate) => ({ key: candidate, label: candidate === "all" ? t("data.index.all") : t(`data.states.${candidate}`) }))}
        selected={state ?? "all"}
        onSelect={(candidate) => { setState(candidate === "all" ? null : candidate); }}
        size="regular"
      />
      <ExtractionList projectId={projectId} state={state} />
    </section>
  );
}
