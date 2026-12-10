import { useTranslation } from "react-i18next";
import type { OntologyModule } from "../../../api/content/ontologyApi";
import StatusMessage from "../../../ui/feedback/StatusMessage";

/** The ontologies a module imports that the version does not hold, by module: DMW fetches no
 * import, so their terms and axioms are missing from the tree and the checks until the project
 * adds each as a module. Nothing when every import is held. */
export default function MissingImports({ modules }: { modules: readonly OntologyModule[] }) {
  const { t } = useTranslation();
  const missing = modules.filter((module) => module.missingImports.length > 0);
  if (missing.length === 0) return null;
  return (
    <StatusMessage tone="warning" className="p-2" title={t("ontologyViewer.modules.missingImportsTitle")}>
      <p>{t("ontologyViewer.modules.missingImportsWhy")}</p>
      <ul className="mt-1 space-y-0.5">
        {missing.map((module) => (
          <li key={module.reference}>
            {t("ontologyViewer.modules.missingImportsOf", { name: module.name })}{" "}
            {module.missingImports.map((iri, index) => (
              <span key={iri}>
                {index > 0 ? ", " : null}
                <code className="break-all">{iri}</code>
              </span>
            ))}
          </li>
        ))}
      </ul>
    </StatusMessage>
  );
}
