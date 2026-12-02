import { useState } from "react";
import { useTranslation } from "react-i18next";
import type { OntologyModule } from "../../../api/content/ontologyApi";
import { servedProjectDecision, useProjects } from "../../../projects/projectContext";
import AppButton from "../../../ui/buttons/AppButton";
import Field from "../../../ui/forms/Field";
import { FORM_COMPACT_CONTROL_CLASS } from "../../../ui/styles/formStyles";
import { upstreamLink } from "../../sources";
import { useHerePath, useThreadPreparation } from "../../threads";
import { pinnedRepositories, type PinnedRepository } from "./versionComparison";

/** The input the import Workflow reads the version from: a repository and a branch, tag or commit. */
const VERSION_INPUT = "version";

/** Under the newest version's modules: each repository they are pinned to and the branch it
 * follows, and "Check for a new version", which prepares a Run with that repository and branch
 * filled in (design: Daniel's ontology loop; ADR-0026 D6: work starts as a Run). The person
 * picks the import Workflow there; its step proposes the newer version for review, the same
 * change set the hourly check opens. Nothing for a version that pins nothing. */
export default function UpstreamFollows({ projectId, modules }: { readonly projectId: string; readonly modules: readonly OntologyModule[] }) {
  const repositories = pinnedRepositories(modules);
  if (repositories.length === 0) return null;
  return (
    <ul className="space-y-3 border-t px-4 py-3 text-sm">
      {repositories.map((pinned) => <RepositoryRow key={pinned.repository} projectId={projectId} pinned={pinned} />)}
    </ul>
  );
}

function RepositoryRow({ projectId, pinned }: { readonly projectId: string; readonly pinned: PinnedRepository }) {
  const { t } = useTranslation();
  const [ref, setRef] = useState(pinned.ref ?? "");
  const preparation = useThreadPreparation();
  const here = useHerePath();
  const starting = servedProjectDecision(useProjects(), projectId, "propose_change") ?? undefined;
  const link = upstreamLink(pinned.repository);
  const prepare = () => {
    const version = `${pinned.repository} ${ref.trim()}`.trim();
    preparation.prepare({ kind: "run", projectId, returnTo: here, workflow: null, entries: [], corpusVersion: null, inputValues: { [VERSION_INPUT]: version } }, { placement: "newTab" });
  };
  return (
    <li className="flex flex-wrap items-end gap-2">
      <p className="min-w-0 basis-full break-all">{link === null ? pinned.repository : <a className="app-link underline" href={link.href} target="_blank" rel="noreferrer">{link.label}</a>}</p>
      <Field label={t("ontologyViewer.upstream.branch")} explanation={t("ontologyViewer.upstream.branchHint")} className="w-48">
        {(control) => <input {...control} className={FORM_COMPACT_CONTROL_CLASS} value={ref} onChange={(event) => { setRef(event.target.value); }} />}
      </Field>
      <AppButton size="sm" requires={starting} onClick={prepare}>{t("ontologyViewer.upstream.check")}</AppButton>
    </li>
  );
}
