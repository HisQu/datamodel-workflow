import { useTranslation } from "react-i18next";
import type { OntologyModule } from "../../../api/content/ontologyApi";
import { classNames } from "../../../ui/styles/classNames";
import { chipClassName } from "../../../ui/styles/chipStyles";
import EmptyState from "../../../ui/feedback/EmptyState";

interface ModuleListProps {
  modules: readonly OntologyModule[];
  chosenModuleId: string | null;
  onChoose: (moduleId: string | null) => void;
}

/** The ontology modules of the version; choosing one shows only its terms. */
export default function ModuleList({ modules, chosenModuleId, onChoose }: ModuleListProps) {
  const { t } = useTranslation();
  const choice = (moduleId: string | null, label: string, title: string) => (
    <li key={moduleId ?? "all"}>
      <button
        type="button"
        aria-pressed={chosenModuleId === moduleId}
        title={title}
        className={classNames(
          chipClassName(),
          chosenModuleId === moduleId ? "app-text-accent font-semibold" : "app-action-link",
        )}
        onClick={() => {
          onChoose(moduleId);
        }}
      >
        {label}
      </button>
    </li>
  );
  return (
    <nav aria-label={t("ontologyViewer.modules.title")}>
      <p className="app-label mb-1 text-xs">{t("ontologyViewer.modules.title")}</p>
      {modules.length === 0 ? (
        <EmptyState>{t("ontologyViewer.modules.none")}</EmptyState>
      ) : (
        <ul className="flex flex-wrap gap-1.5">
          {choice(null, t("ontologyViewer.modules.all", { count: modules.length }), t("ontologyViewer.modules.allHint"))}
          {modules.map((module) => choice(module.itemId, module.name, module.reference))}
        </ul>
      )}
    </nav>
  );
}
