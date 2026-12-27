import { useCallback } from "react";
import { useTranslation } from "react-i18next";
import { readBoundVocabularies, type BoundVocabulary } from "../../../api/content/contextSourcesApi";
import { useLoad } from "../../../shared/loading/useLoad";
import { appPaths } from "../../../shared/routing/appPaths";
import { WorkspaceLink } from "../../../shell/workspace";
import LoadStatus from "../../../ui/feedback/LoadStatus";
import { classNames } from "../../../ui/styles/classNames";
import { chipClassName } from "../../../ui/styles/chipStyles";

/** The name the server gives the whole list where the artifact that names the vocabularies cannot be read. */
const UNREAD_LIST = "reference_vocabularies";

/** The reference vocabularies the project binds at the version shown, consulted and never imported (checks.md TA-1), so
 * no module above holds them: each with its number of terms and the way to its page, which holds its whole Turtle; one
 * that cannot be read says so and why. A project that binds none shows nothing. */
export default function ReferenceVocabularies({ projectId, commit }: { projectId: string; commit: string }) {
  const { t } = useTranslation();
  const load = useCallback(
    (signal: AbortSignal) => readBoundVocabularies(projectId, commit, signal),
    [projectId, commit],
  );
  const { state, reload } = useLoad(load);
  if (state.status === "loading" || (state.status === "loaded" && state.value.length === 0)) return null;
  const title = t("workflows.context.resources.reference_vocabularies");
  return (
    <section aria-label={title}>
      <p className="app-label mb-1 text-xs" title={t("ontologyViewer.vocabularies.hint")}>
        {title}
      </p>
      {state.status === "failed" ? (
        <LoadStatus state={state} loadingLabel={title} onRetry={reload} compact />
      ) : (
        <ul className="flex flex-wrap gap-1.5">
          {state.value.map((vocabulary, position) => (
            // Two entries may name one artifact, or have one name: the binding's order tells them apart.
            <li key={position}>
              <Vocabulary vocabulary={vocabulary} />
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}

function Vocabulary({ vocabulary: { name, version, terms, problem } }: { vocabulary: BoundVocabulary }) {
  const { t } = useTranslation();
  if (version === null)
    return (
      <span className="flex flex-wrap items-center gap-1.5 text-xs">
        <span className={chipClassName("warning")}>
          {t("ontologyViewer.vocabularies.unreadable", {
            name: name === UNREAD_LIST ? t("workflows.context.resources.reference_vocabularies") : name,
          })}
        </span>
        {problem === null ? null : <span className="app-text-muted min-w-0 break-words">{problem}</span>}
      </span>
    );
  return (
    <WorkspaceLink route={appPaths.item(version)} className={classNames(chipClassName(), "app-action-link")}>
      {`${name} · ${t("workflows.context.size.terms", { count: terms })}`}
    </WorkspaceLink>
  );
}
