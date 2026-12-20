import { useCallback, useState } from "react";
import { useTranslation } from "react-i18next";
import { readUpstreamVersion, type UpstreamRepository, type UpstreamVersion } from "../../../api/content/ontologyApi";
import { previewUpstreamImport } from "../../../api/content/upstreamPreviewApi";
import ErrorNotice from "../../../errors/ErrorNotice";
import { servedProjectDecision, useProjects } from "../../../projects/projectContext";
import { useQueryAfterTypingPause } from "../../../shared/loading/afterTypingPause";
import { useLoad } from "../../../shared/loading/useLoad";
import AppButton from "../../../ui/buttons/AppButton";
import StatusMessage from "../../../ui/feedback/StatusMessage";
import ReferenceDisplay from "../../../ui/content/ReferenceDisplay";
import Field from "../../../ui/forms/Field";
import { FORM_COMPACT_CONTROL_CLASS } from "../../../ui/styles/formStyles";
import { upstreamLink } from "../../sources";
import UpstreamPreviewResult from "./UpstreamPreviewResult";
import WaitingImports from "./WaitingImports";
import { useHerePath, useShippedWorkflow, useThreadPreparation } from "../../threads";

/** The input the import Workflow reads the version from: the line as the person wrote it. */
const VERSION_INPUT = "version";

interface UpstreamImportProps {
  readonly projectId: string;
  /** The model version shown: the one the line is read against and the Run binds. */
  readonly commit: string;
  /** Its `CollectionVersionRef`. */
  readonly contentVersion: string;
  /** The repositories its pins name, each with the branch or tag it follows. */
  readonly repositories: readonly UpstreamRepository[];
}

/**
 * Beside the modules of the newest version whose modules are pinned to another team's repository: one line for the
 * version to import, a repository link in any usual form or a branch, tag or commit, and what DMW understood of it,
 * read by module B as the import reads it (3 Dec: "the input field is unclear how to use for us"). "Check for a new
 * version" prepares a Run of the project's import Workflow (purpose `import_upstream`) at this model version, with
 * the line as read; its step proposes the newer version for review, the same change set the hourly check opens
 * (design: Daniel's ontology loop; ADR-0026 D6: work starts as a Run). Empty, it reads the branch or tag the pins
 * follow. Where the project's pinned DMW library predates that purpose, the button is unavailable and says that the
 * library update brings the import Workflow, as a release preparation says it (Sol review, 3 Dec). "What would it do?"
 * reads the same version as that Run would and shows what the import would change, break and be refused for, before
 * anything starts (#289); it proposes nothing, so it is asked for, never read while typing.
 */
export default function UpstreamImport({ projectId, commit, contentVersion, repositories }: UpstreamImportProps) {
  const { t } = useTranslation();
  const [text, setText] = useState("");
  const named = useQueryAfterTypingPause(text);
  const { state } = useLoad(
    useCallback(
      (signal: AbortSignal) => readUpstreamVersion(projectId, commit, named, signal),
      [projectId, commit, named],
    ),
  );
  const shipped = useShippedWorkflow(projectId, "import_upstream");
  const preparation = useThreadPreparation();
  const here = useHerePath();
  const starting = servedProjectDecision(useProjects(), projectId, "propose_change") ?? undefined;
  // What is shown is always of the line as it reads now: an earlier read waits until typing pauses.
  const current = named === text.trim();
  const understood = current && state.status === "loaded" ? state.value : null;
  const [asked, setAsked] = useState<string | null>(null);
  const preview = useLoad(
    useCallback(
      (signal: AbortSignal) =>
        asked === null ? Promise.resolve(null) : previewUpstreamImport(projectId, commit, asked, signal),
      [projectId, commit, asked],
    ),
  );
  const previewShown = asked === named && current ? preview.state : null;
  const workflow = shipped.state.status === "loaded" ? (shipped.state.value.workflow?.reference ?? null) : undefined;
  const prepare = () => {
    if (workflow == null) return;
    preparation.prepare(
      {
        kind: "run",
        projectId,
        returnTo: here,
        workflow,
        contentVersion,
        entries: [],
        corpusVersion: null,
        inputValues: { [VERSION_INPUT]: named },
      },
      { placement: "newTab" },
    );
  };
  return (
    <div className="min-w-0 max-w-full space-y-1">
      <WaitingImports projectId={projectId} />
      <div className="flex flex-wrap items-end gap-2">
        <Field
          label={t("ontologyViewer.upstream.version")}
          explanation={t("ontologyViewer.upstream.versionHint")}
          className="w-80 max-w-full"
        >
          {(control) => (
            <input
              {...control}
              className={FORM_COMPACT_CONTROL_CLASS}
              placeholder={t("ontologyViewer.upstream.versionExample")}
              value={text}
              onChange={(event) => {
                setText(event.target.value);
              }}
            />
          )}
        </Field>
        <AppButton size="sm" requires={starting} disabled={understood === null || workflow == null} onClick={prepare}>
          {t("ontologyViewer.upstream.check")}
        </AppButton>
        <AppButton
          size="sm"
          requires={starting}
          disabled={understood === null || previewShown?.status === "loading"}
          onClick={() => {
            if (asked === named) preview.reload();
            else setAsked(named);
          }}
        >
          {t("ontologyViewer.upstream.preview.ask")}
        </AppButton>
      </div>
      {previewShown?.status === "loading" ? (
        <p className="app-text-muted text-xs">{t("ontologyViewer.upstream.preview.reading")}</p>
      ) : null}
      {previewShown?.status === "failed" ? (
        <ErrorNotice
          error={previewShown.error}
          compact={true}
          onRetry={preview.reload}
          className="max-w-prose text-xs"
        />
      ) : null}
      {previewShown?.status === "loaded" && previewShown.value !== null ? (
        <UpstreamPreviewResult preview={previewShown.value} />
      ) : null}
      {current && state.status === "failed" ? (
        <ErrorNotice error={state.error} compact={true} className="max-w-prose text-xs" />
      ) : null}
      {shipped.state.status === "failed" ? (
        <ErrorNotice
          error={shipped.state.error}
          compact={true}
          onRetry={shipped.reload}
          className="max-w-prose text-xs"
        />
      ) : null}
      {workflow === null ? (
        <StatusMessage
          tone="warning"
          title={t("ontologyViewer.upstream.noWorkflowTitle")}
          className="max-w-prose text-xs"
        >
          <p>{t("ontologyViewer.upstream.noWorkflowBody")}</p>
        </StatusMessage>
      ) : null}
      {understood === null ? null : <Understood understood={understood} />}
      {repositories.length > 1 && understood === null ? <Pinned repositories={repositories} /> : null}
    </div>
  );
}

/** "Repository …, branch or tag …": what the line names, the repository as a link and a commit shown short. */
function Understood({ understood }: { readonly understood: UpstreamVersion }) {
  const { t } = useTranslation();
  const { ref } = understood;
  const commit = understood.refKind === "commit";
  return (
    <p className="app-text-muted break-all text-xs">
      {t("ontologyViewer.upstream.understoodRepository")} <RepositoryLink repository={understood.repository} />
      {", "}
      {commit ? (
        <>
          {t("ontologyViewer.upstream.understoodCommit")} <ReferenceDisplay kind="gitObject" value={ref} copy={false} />
        </>
      ) : (
        t("ontologyViewer.upstream.understoodRef", { ref })
      )}
    </p>
  );
}

/** Where the line must name its repository: the ones the pins name, to copy one from. */
function Pinned({ repositories }: { readonly repositories: readonly UpstreamRepository[] }) {
  const { t } = useTranslation();
  return (
    <p className="app-text-muted break-all text-xs">
      {t("ontologyViewer.upstream.pinned")}{" "}
      {repositories.map((pinned, index) => (
        <span key={pinned.repository}>
          {index === 0 ? null : ", "}
          <RepositoryLink repository={pinned.repository} />
        </span>
      ))}
    </p>
  );
}

function RepositoryLink({ repository }: { readonly repository: string }) {
  const link = upstreamLink(repository);
  return link === null ? (
    <>{repository}</>
  ) : (
    <a className="app-link underline" href={link.href} target="_blank" rel="noreferrer">
      {link.label}
    </a>
  );
}
