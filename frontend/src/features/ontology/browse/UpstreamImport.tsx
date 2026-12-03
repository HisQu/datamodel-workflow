import { useCallback, useState } from "react";
import { useTranslation } from "react-i18next";
import { readUpstreamVersion, type UpstreamRepository } from "../../../api/content/ontologyApi";
import ErrorNotice from "../../../errors/ErrorNotice";
import { servedProjectDecision, useProjects } from "../../../projects/projectContext";
import { useQueryAfterTypingPause } from "../../../shared/loading/afterTypingPause";
import { useLoad } from "../../../shared/loading/useLoad";
import AppButton from "../../../ui/buttons/AppButton";
import Field from "../../../ui/forms/Field";
import { FORM_COMPACT_CONTROL_CLASS } from "../../../ui/styles/formStyles";
import { upstreamLink } from "../../sources";
import { useHerePath, useShippedWorkflow, useThreadPreparation } from "../../threads";

/** The input the import Workflow reads the version from: the line as the person wrote it. */
const VERSION_INPUT = "version";
const COMMIT = /^[0-9a-f]{40}$/;

/**
 * Beside the modules of the newest version whose modules are pinned to another team's repository: one line for the
 * version to import, a repository link in any usual form or a branch, tag or commit, and what DMW understood of it,
 * read by module B as the import reads it (3 Dec: "the input field is unclear how to use for us"). "Check for a new
 * version" prepares a Run of the project's import Workflow (purpose `import_upstream`) with the line as written; its
 * step proposes the newer version for review, the same change set the hourly check opens (design: Daniel's ontology
 * loop; ADR-0026 D6: work starts as a Run). Empty, it reads the branch or tag the pins follow.
 */
export default function UpstreamImport({ projectId, commit }: { readonly projectId: string; readonly commit: string }) {
  const { t } = useTranslation();
  const [text, setText] = useState("");
  const named = useQueryAfterTypingPause(text);
  const { state } = useLoad(useCallback((signal: AbortSignal) => readUpstreamVersion(projectId, commit, named, signal), [projectId, commit, named]));
  const shipped = useShippedWorkflow(projectId, "import_upstream").state;
  const preparation = useThreadPreparation();
  const here = useHerePath();
  const starting = servedProjectDecision(useProjects(), projectId, "propose_change") ?? undefined;
  const understood = state.status === "loaded" && named === text.trim() ? state.value : null;
  const workflow = shipped.status === "loaded" ? (shipped.value.workflow?.reference ?? null) : null;
  const prepare = () => {
    preparation.prepare({ kind: "run", projectId, returnTo: here, workflow, entries: [], corpusVersion: null, inputValues: { [VERSION_INPUT]: named } }, { placement: "newTab" });
  };
  return (
    <div className="min-w-0 max-w-full space-y-1">
      <div className="flex flex-wrap items-end gap-2">
        <Field label={t("ontologyViewer.upstream.version")} explanation={t("ontologyViewer.upstream.versionHint")} className="w-80 max-w-full">
          {(control) => <input {...control} className={FORM_COMPACT_CONTROL_CLASS} placeholder={t("ontologyViewer.upstream.versionExample")} value={text} onChange={(event) => { setText(event.target.value); }} />}
        </Field>
        <AppButton size="sm" requires={starting} disabled={understood === null} onClick={prepare}>{t("ontologyViewer.upstream.check")}</AppButton>
      </div>
      {state.status === "failed" ? <ErrorNotice error={state.error} compact={true} className="max-w-prose text-xs" /> : understood === null ? null : <Understood understood={understood} />}
    </div>
  );
}

/** "Repository …, branch or tag …": what the line names, the repository as a link. */
function Understood({ understood }: { readonly understood: UpstreamRepository }) {
  const { t } = useTranslation();
  const link = upstreamLink(understood.repository);
  const repository = link === null ? understood.repository : <a className="app-link underline" href={link.href} target="_blank" rel="noreferrer">{link.label}</a>;
  const ref = understood.ref ?? "";
  return (
    <p className="app-text-muted break-all text-xs">
      {t("ontologyViewer.upstream.understoodRepository")} {repository}
      {", "}
      {t(COMMIT.test(ref) ? "ontologyViewer.upstream.understoodCommit" : "ontologyViewer.upstream.understoodRef", { ref: COMMIT.test(ref) ? ref.slice(0, 12) : ref })}
    </p>
  );
}
