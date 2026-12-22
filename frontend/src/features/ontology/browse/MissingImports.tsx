import type { ReactNode } from "react";
import { useTranslation } from "react-i18next";
import type { OntologyModule } from "../../../api/content/ontologyApi";
import AppButton from "../../../ui/buttons/AppButton";
import StatusMessage from "../../../ui/feedback/StatusMessage";
import { useImportRun } from "./useImportRun";

interface MissingImportsProps {
  readonly modules: readonly OntologyModule[];
  readonly projectId: string;
  /** The version shown, as its `CollectionVersionRef`, when it is the newest: only it takes additions. */
  readonly newest: string | null;
  /** Whether the version's pins follow a repository: the import adds files of such a repository only. */
  readonly followsRepository: boolean;
}

/** The ontologies a module imports that the version does not hold, by module: DMW fetches no
 * import (content D-8), so their terms and axioms are missing from the tree and the checks until the
 * project adds each as a module. On the newest version each module offers that step (P-B): the import
 * Run, whose files to pin name the file, from a repository the project follows; a project that follows
 * none is told it cannot add one here yet. Nothing when every import is held. */
export default function MissingImports({ modules, projectId, newest, followsRepository }: MissingImportsProps) {
  const { t } = useTranslation();
  const missing = modules.filter((module) => module.missingImports.length > 0);
  if (missing.length === 0) return null;
  return (
    <StatusMessage tone="warning" className="p-2" title={t("ontologyViewer.modules.missingImportsTitle")}>
      <p>{t("ontologyViewer.modules.missingImportsWhy")}</p>
      {newest !== null && followsRepository ? (
        <AddableImports missing={missing} projectId={projectId} contentVersion={newest} />
      ) : (
        <>
          <ImportList missing={missing} />
          {newest === null ? null : <p className="mt-1">{t("ontologyViewer.modules.missingImportsNoRepository")}</p>}
        </>
      )}
    </StatusMessage>
  );
}

/** The list with "Add as a module …" on each module: the import Run at this version, the server deciding who may. */
function AddableImports({
  missing,
  projectId,
  contentVersion,
}: {
  readonly missing: readonly OntologyModule[];
  readonly projectId: string;
  readonly contentVersion: string;
}) {
  const { t } = useTranslation();
  const { workflow, starting, prepare } = useImportRun(projectId, contentVersion);
  return (
    <>
      <ImportList
        missing={missing}
        action={(module) => (
          <AppButton
            size="sm"
            className="ml-2"
            requires={starting}
            aria-label={t("ontologyViewer.modules.missingImportsAddLabel", { name: module.name })}
            unavailable={workflow === null ? t("ontologyViewer.upstream.noWorkflowBody") : undefined}
            disabled={workflow === undefined}
            onClick={() => {
              prepare({});
            }}
          >
            {t("ontologyViewer.modules.missingImportsAdd")}
          </AppButton>
        )}
      />
      <p className="mt-1">{t("ontologyViewer.modules.missingImportsAddHint")}</p>
    </>
  );
}

function ImportList({
  missing,
  action,
}: {
  readonly missing: readonly OntologyModule[];
  readonly action?: (module: OntologyModule) => ReactNode;
}) {
  const { t } = useTranslation();
  return (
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
          {action?.(module)}
        </li>
      ))}
    </ul>
  );
}
