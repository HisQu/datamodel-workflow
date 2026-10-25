import { useTranslation } from "react-i18next";
import { useNavigate, useParams, useSearchParams } from "react-router";
import { appPaths } from "../../shared/routing/appPaths";
import OntologyBrowser from "./OntologyBrowser";
import { readOntologyView, withOntologyView, type OntologySelection } from "./ontologySelection";

/**
 * The Ontology section: `/ontology` (the latest version) and
 * `/ontology/<commit>/terms/<term IRI>`. Import and "Push to GitHub" are gone (UX-13):
 * changes are proposed as change sets and go through review.
 */
export default function OntologyPage() {
  const { t } = useTranslation();
  const navigate = useNavigate();
  const { ontologyVersion, termIri } = useParams();
  const [query] = useSearchParams();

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
      <h2 className="app-title text-xl font-semibold">{t("ontologyViewer.title")}</h2>
      <OntologyBrowser selection={selection} onSelectionChange={handleSelectionChange} storageScope="page" versionPicker={false} />
    </div>
  );
}
