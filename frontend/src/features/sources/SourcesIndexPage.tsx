import { useState } from "react";
import { useTranslation } from "react-i18next";
import { Link, useNavigate } from "react-router";
import { appPaths } from "../../shared/routing/appPaths";
import { chosenProjectPermits, useProjects } from "../../projects/projectContext";
import { usePaneSidebar } from "../../shell/workspace";
import StatusMessage from "../../ui/feedback/StatusMessage";
import { useCorpusSelection } from "./corpus/corpusSelectionContext";
import SourceConnections from "./connections/SourceConnections";
import ImportDialog from "./import/ImportDialog";

/**
 * `/documents` with no document open: says what to do next (UX-3) and lists the connected
 * sources. `/documents/import` is the same page with the import dialog open (web-app.md WA-9).
 */
export default function SourcesIndexPage({ importing = false }: { importing?: boolean }) {
  const { t } = useTranslation();
  const navigate = useNavigate();
  const projects = useProjects();
  const { corpora, selectedCorpus } = useCorpusSelection();
  const mayImport = chosenProjectPermits(projects, "propose_change");
  const sidebar = usePaneSidebar();
  const [connectionsRevision, setConnectionsRevision] = useState(0);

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
    // F24: with the document list closed, the hint opens it.
    nextStep = (
      <p className="app-text-muted text-sm">
        {t("sources.index.intro")}
        {sidebar === null || sidebar.isOpen ? null : (
          <> <button type="button" className="app-link underline" onClick={sidebar.open}>{t("sources.index.openList")}</button></>
        )}
      </p>
    );
  }

  return (
    <div className="max-w-2xl space-y-4 p-4">
      <h2 className="app-title text-xl font-bold">{t("sections.sources")}</h2>
      {nextStep}
      {projects.selectedProjectId === null ? null : (
        <SourceConnections key={`${projects.selectedProjectId}/${connectionsRevision}`} projectId={projects.selectedProjectId} mayUpdate={mayImport}
          corpusNames={new Map(corpora?.status === "loaded" ? corpora.value.map((corpus) => [corpus.corpusId, corpus.name]) : [])} />
      )}
      {importing ? (
        <ImportDialog onClose={() => { void navigate(appPaths.sources()); }} onImported={() => { setConnectionsRevision((value) => value + 1); }} />
      ) : null}
    </div>
  );
}
