import { useTranslation } from "react-i18next";
import type { OntologyModule } from "../../../api/content/ontologyApi";
import { orderedLabels } from "../viewer/ontologyModel";

/** The chosen module's ontology header as its own file states it (F29, F77's "title and its source"): its title and
 * description in the reader's language, its IRI and version IRI, its licence, and each import marked when the
 * version does not hold it. Nothing for a module that declares no single ontology. */
export default function ModuleHeader({ module }: { module: OntologyModule }) {
  const { t, i18n } = useTranslation();
  const header = module.header;
  if (header === null) return null;
  const language = i18n.resolvedLanguage ?? "en";
  const title = orderedLabels(header.titles, language)[0]?.value ?? module.name;
  const description = orderedLabels(header.descriptions, language)[0]?.value;
  const missing = new Set(module.missingImports);
  return (
    <section
      aria-label={t("ontologyViewer.modules.header.label", { name: module.name })}
      className="space-y-0.5 text-sm"
    >
      <p>
        <span className="font-semibold">{title}</span>{" "}
        <code className="app-text-muted break-all text-xs">{header.iri}</code>
      </p>
      {description === undefined ? null : <p className="app-text-muted">{description}</p>}
      <dl className="app-text-muted flex flex-wrap gap-x-4 text-xs">
        {header.versionIri === null ? null : (
          <div>
            <dt className="inline">{t("ontologyViewer.modules.header.versionIri")}</dt>{" "}
            <dd className="inline break-all">
              <code>{header.versionIri}</code>
            </dd>
          </div>
        )}
        {header.licence === null ? null : (
          <div>
            <dt className="inline">{t("ontologyViewer.modules.header.licence")}</dt>{" "}
            <dd className="inline">{header.licence}</dd>
          </div>
        )}
        {header.imports.length === 0 ? null : (
          <div>
            <dt className="inline">{t("ontologyViewer.modules.header.imports")}</dt>{" "}
            <dd className="inline">
              {header.imports.map((iri, index) => (
                <span key={iri}>
                  {index > 0 ? ", " : null}
                  <code className="break-all">{iri}</code>
                  {missing.has(iri) ? ` (${t("ontologyViewer.notHeld")})` : null}
                </span>
              ))}
            </dd>
          </div>
        )}
      </dl>
    </section>
  );
}
