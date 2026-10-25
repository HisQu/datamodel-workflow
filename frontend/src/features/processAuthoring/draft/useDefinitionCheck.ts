import { useEffect, useMemo, useState } from "react";
import { validateDefinition, type DefinitionProblem, type ProcessContentBody } from "../../../api/content/authoring/processAuthoringApi";
import { isAbortError } from "../../../api/http/httpClient";
import { toUiError, type UiError } from "../../../errors/uiError";
import { readableJsonText } from "../../../shared/formatting/readableJson";

/** How long a draft must stay unchanged before the server checks it (AU-3). */
export const CHECK_DELAY_MILLISECONDS = 400;

/** The server's check of the current draft: the same problems a commit would report. */
export type DefinitionCheck =
  | { readonly status: "checking" }
  | { readonly status: "checked"; readonly problems: readonly DefinitionProblem[] }
  | { readonly status: "failed"; readonly error: UiError };

/**
 * Check `content` with the server whenever it stays unchanged for a moment; an earlier
 * request is aborted when the draft changes again. `content` is compared by its canonical
 * JSON, so a new object with the same definition starts no request.
 */
export function useDefinitionCheck(projectId: string, content: ProcessContentBody, itemId: string | null): DefinitionCheck {
  const key = useMemo(() => readableJsonText({ content, itemId }), [content, itemId]);
  const [result, setResult] = useState<{ readonly key: string; readonly check: DefinitionCheck } | null>(null);
  const [request, setRequest] = useState({ key, content, itemId });
  // A new definition replaces the pending request; render-time adjustment, not an effect.
  if (request.key !== key) {
    setRequest({ key, content, itemId });
  }

  useEffect(() => {
    const controller = new AbortController();
    const timer = window.setTimeout(() => {
      validateDefinition(projectId, request.content, request.itemId, controller.signal).then(
        (problems) => {
          setResult({ key: request.key, check: { status: "checked", problems } });
        },
        (caught: unknown) => {
          if (!controller.signal.aborted && !isAbortError(caught)) {
            setResult({ key: request.key, check: { status: "failed", error: toUiError(caught) } });
          }
        },
      );
    }, CHECK_DELAY_MILLISECONDS);
    return () => {
      window.clearTimeout(timer);
      controller.abort();
    };
  }, [projectId, request]);

  return result !== null && result.key === key ? result.check : { status: "checking" };
}

/** The tags of tagged unions in the server's paths: the item kind, then the step kind. */
const ITEM_KIND_TAG = /^(?:prompt|label_list|step|workflow|tool|skill|artifact)\./;
const STEP_KIND_TAG = /^(?:agent|human|tool)\./;

/**
 * A problem's path inside the definition the form edits. The server's paths start at the
 * item content and may name the union members they pass through, such as
 * `content.step.definition.agent.prompt`; both forms end as `prompt`.
 */
export function definitionPath(problem: DefinitionProblem): string {
  const inContent = problem.path.replace(/^content(?:\.|$)/, "").replace(ITEM_KIND_TAG, "");
  const inDefinition = inContent.replace(/^definition(?:\.|$)/, "");
  return inDefinition === inContent ? inDefinition : inDefinition.replace(STEP_KIND_TAG, "");
}

/** The problems that belong to one field of the form: those at `path` or inside it. */
export function problemsAt(problems: readonly DefinitionProblem[], path: string): readonly DefinitionProblem[] {
  return problems.filter((problem) => {
    const own = definitionPath(problem);
    return own === path || own.startsWith(`${path}.`);
  });
}
