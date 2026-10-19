import { useTranslation } from "react-i18next";
import { useNavigate, useParams, useSearchParams } from "react-router";
import { appPaths } from "../../app/appPaths";
import { useProjects } from "../../projects/projectContext";
import DiscussionPanel from "../discussion/DiscussionPanel";
import OntologyBrowser from "./OntologyBrowser";
import { readOntologyView, withOntologyView, type OntologySelection } from "./ontologySelection";

/**
 * The Ontology section: `/ontology/<version>/terms/<term IRI>`. Import and "Push to GitHub"
 * are gone (UX-13): in v2 an imported ontology becomes a proposal that goes through review.
 */
export default function OntologyPage() {
  const { t } = useTranslation();
  const navigate = useNavigate();
  const { ontologyVersion, termIri } = useParams();
  const [query] = useSearchParams();
  const projectId = useProjects().selectedProjectId;

  const selection: OntologySelection = {
    version: ontologyVersion ?? null,
    termIri: termIri ?? null,
    ...readOntologyView(query),
  };

  const handleSelectionChange = (next: OntologySelection) => {
    const path = next.version === null ? appPaths.ontology() : appPaths.ontology({ version: next.version, termIri: next.termIri });
    const nextQuery = withOntologyView(query, next).toString();
    void navigate(nextQuery === "" ? path : `${path}?${nextQuery}`);
  };

  return (
    <div className="flex-1 space-y-5 p-4">
      <h2 className="sr-only">{t("sections.ontology")}</h2>
      <OntologyBrowser selection={selection} onSelectionChange={handleSelectionChange} storageScope="page" />
      {selection.termIri !== null && projectId !== null ? (
        <section className="app-card space-y-2 p-3">
          <h3 className="app-title text-base font-semibold">{t("discussion.termTitle")}</h3>
          <DiscussionPanel projectId={projectId} subject={{ kind: "ontology_term", value: selection.termIri }} />
        </section>
      ) : null}
    </div>
  );
}
