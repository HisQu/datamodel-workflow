import { useCallback, useState } from "react";
import { useTranslation } from "react-i18next";
import { commitItemEdits } from "../../../api/content/changeSetsApi";
import { getItemVersion } from "../../../api/content/itemsApi";
import type { ItemChange, Review } from "../../../api/content/reviewDecoders";
import ErrorNotice from "../../../errors/ErrorNotice";
import type { UiError } from "../../../errors/uiError";
import { useLoad } from "../../../shared/loading/useLoad";
import { useSubmission } from "../../../shared/state/useSubmission";
import AppButton from "../../../ui/buttons/AppButton";
import LoadingIndicator from "../../../ui/feedback/LoadingIndicator";

/**
 * A curator's raw Turtle edit of one ontology module or shapes graph on the head shown
 * (v1's TBox and ABox editors), committed to this change set; anyone with `propose_change`
 * may, not only its proposer. A parse error is shown with the parser's own words.
 */
export default function TurtleEditor({ review, item, onClose, onChanged }: { review: Review; item: ItemChange; onClose: () => void; onChanged: () => void }) {
  const { t } = useTranslation();
  const reference = item.newReference ?? "";
  const load = useCallback((signal: AbortSignal) => getItemVersion(reference, signal), [reference]);
  const version = useLoad(load);
  const submission = useSubmission();
  const [text, setText] = useState<string | null>(null);
  if (version.state.status === "loading") {
    return <LoadingIndicator label={t("common.loading")} />;
  }
  if (version.state.status === "failed") {
    return <ErrorNotice error={version.state.error} onRetry={version.reload} compact={true} />;
  }
  const stored = version.state.value;
  const value = text ?? stored.text;
  const blob = reference.split("@")[1] ?? null;
  const save = () => {
    submission.submit(async () => {
      const content =
        item.kind === "shapes"
          ? { kind: "shapes" as const, name: item.name, turtle: value, inference: headerValue(stored.text, "inference") === "owl_2_rl" ? ("owl_2_rl" as const) : ("none" as const), graph: headerValue(stored.text, "graph") === "process" ? ("process" as const) : ("model" as const) }
          : { kind: "ontology_module" as const, name: item.name, turtle: value };
      await commitItemEdits(review.changeSet.changeSetId, review.head, [{ operation: "replace", item_id: item.itemId, based_on: blob, content }]);
      onChanged();
      onClose();
    });
  };
  const failure = submission.state.status === "failed" ? submission.state.error : null;
  return (
    <section className="app-card space-y-2 p-3" aria-labelledby="turtle-editor">
      <h4 id="turtle-editor" className="app-subsection-title text-sm">{t("reviews.curation.edit.title", { name: item.name })}</h4>
      <textarea
        className="app-input h-80 w-full font-mono text-xs"
        spellCheck={false}
        aria-label={t("reviews.curation.edit.title", { name: item.name })}
        value={value}
        onChange={(event) => {
          setText(event.target.value);
        }}
      />
      {failure !== null ? <ParseProblem error={failure} /> : null}
      <p className="app-text-muted text-xs">{t("reviews.curation.edit.explain")}</p>
      <div className="flex gap-2">
        <AppButton size="sm" variant="primary" disabled={submission.state.status === "submitting" || value === stored.text} onClick={save}>
          {t("reviews.curation.edit.save")}
        </AppButton>
        <AppButton size="sm" variant="ghost" onClick={onClose}>
          {t("common.cancel")}
        </AppButton>
      </div>
    </section>
  );
}

/** A stored RDF item's header line `# <key>: <value>` (content D-9), or `null`. */
function headerValue(text: string, key: string): string | null {
  const line = text.split("\n").find((entry) => entry.startsWith(`# ${key}: `));
  return line === undefined ? null : line.slice(key.length + 4).trim();
}

function ParseProblem({ error }: { error: UiError }) {
  const problem = error.kind === "problem" ? error.problem.details["problem"] : undefined;
  return (
    <div className="space-y-1">
      <ErrorNotice error={error} compact={true} />
      {typeof problem === "string" ? <pre className="app-code-panel app-error-text whitespace-pre-wrap p-2 text-xs">{problem}</pre> : null}
    </div>
  );
}
