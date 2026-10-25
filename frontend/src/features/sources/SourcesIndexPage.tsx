import { useTranslation } from "react-i18next";
import { Link } from "react-router";
import { appPaths } from "../../shared/routing/appPaths";
import { chosenProjectPermits, useProjects } from "../../projects/projectContext";
import StatusMessage from "../../ui/feedback/StatusMessage";
import { useCorpusSelection } from "./corpus/corpusSelectionContext";
import SourceConnections from "./connections/SourceConnections";

/** `/sources` with no document open: says what to do next (UX-3). */
export default function SourcesIndexPage() {
  const { t } = useTranslation();
  const projects = useProjects();
  const { corpora, selectedCorpus } = useCorpusSelection();
  const mayImport = chosenProjectPermits(projects, "propose_change");

  let nextStep;
  if (projects.selectedProjectId === null) {
    nextStep = (
      <StatusMessage tone="info" title={t("sources.index.noProjectTitle")}>
        <Link to={appPaths.projects()} className="app-link underline">{t("sources.index.noProjectAction")}</Link>
      </StatusMessage>
    );
  } else if (corpora?.status === "loaded" && selectedCorpus === null) {
    nextStep = (
      <StatusMessage tone="info" title={t("sources.index.noCorpusTitle")}>
        {mayImport ? (
          <Link to={appPaths.sourcesImport()} className="app-link underline">{t("sources.index.noCorpusAction")}</Link>
        ) : (
          <p>{t("sources.index.noCorpusAskSomeone")}</p>
        )}
      </StatusMessage>
    );
  } else {
    nextStep = <p className="app-text-muted text-sm">{t("sources.index.intro")}</p>;
  }

  return (
    <div className="max-w-2xl space-y-4 p-4">
      <h2 className="app-title text-xl font-bold">{t("sections.sources")}</h2>
      {nextStep}
      {projects.selectedProjectId === null ? null : (
        <SourceConnections key={projects.selectedProjectId} projectId={projects.selectedProjectId} mayUpdate={mayImport}
          corpusNames={new Map(corpora?.status === "loaded" ? corpora.value.map((corpus) => [corpus.corpusId, corpus.name]) : [])} />
      )}
    </div>
  );
}
