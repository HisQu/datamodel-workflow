import { useMemo, useState } from "react";
import { useTranslation } from "react-i18next";
import ErrorNotice from "../../../errors/ErrorNotice";
import { classNames } from "../../../ui/styles/classNames";
import LoadingIndicator from "../../../ui/feedback/LoadingIndicator";
import FieldChangeList from "../../items/changes/FieldChangeList";
import { readableJsonText } from "../../../shared/formatting/readableJson";
import { fieldDiff } from "../../../shared/diff/fieldDiff";
import type { DefinitionCheck } from "./useDefinitionCheck";
import StatusMessage from "../../../ui/feedback/StatusMessage";

type PanelView = "file" | "changes";

interface DefinitionPanelProps {
  /** The definition the draft becomes. */
  content: unknown;
  /** The version the draft started from; `null` for a new item. */
  base: unknown;
  check: DefinitionCheck;
}

/**
 * Beside every form (AU-3): the stored file the draft becomes, its changes against the
 * version it started from, and the server's checks, so people see that a step is data.
 */
export default function DefinitionPanel({ content, base, check }: DefinitionPanelProps) {
  const { t } = useTranslation();
  const [view, setView] = useState<PanelView>("file");
  const text = useMemo(() => readableJsonText(content), [content]);
  const changes = useMemo(() => (base === null ? null : fieldDiff(base, content)), [base, content]);
  return (
    <aside className="space-y-3" aria-label={t("authoring.definition.label")}>
      <section className="app-card space-y-2 p-3">
        <div className="flex flex-wrap items-center gap-2">
          <h3 className="app-title flex-1 text-sm font-semibold">{t("authoring.definition.title")}</h3>
          {changes === null ? null : (
            <div className="flex gap-1" role="tablist" aria-label={t("authoring.definition.views")}>
              {(["file", "changes"] as const).map((candidate) => (
                <button
                  key={candidate}
                  type="button"
                  role="tab"
                  aria-selected={view === candidate}
                  className={classNames("app-page-switcher-button rounded px-2 py-0.5 text-xs", view === candidate ? "app-nav-item-active" : "")}
                  onClick={() => {
                    setView(candidate);
                  }}
                >
                  {candidate === "file" ? t("authoring.definition.file") : t("authoring.definition.changes", { count: changes.length })}
                </button>
              ))}
            </div>
          )}
        </div>
        {view === "changes" && changes !== null ? (
          <FieldChangeList changes={changes} />
        ) : (
          <>
            <p className="app-help-text text-xs">{t("authoring.definition.fileHint")}</p>
            <pre className="app-code-panel max-h-[28rem] overflow-auto rounded p-2 text-[11px] leading-snug" tabIndex={0}>{text}</pre>
          </>
        )}
      </section>
      <CheckSummary check={check} />
    </aside>
  );
}

/** The server's verdict on the draft: checking, the problems, or that it passes. */
export function CheckSummary({ check }: { check: DefinitionCheck }) {
  const { t } = useTranslation();
  return (
    <section className="app-card space-y-2 p-3" aria-live="polite">
      <h3 className="app-title text-sm font-semibold">{t("authoring.check.title")}</h3>
      {check.status === "checking" ? <LoadingIndicator label={t("authoring.check.checking")} /> : null}
      {check.status === "failed" ? <ErrorNotice error={check.error} compact={true} /> : null}
      {check.status === "checked" && check.problems.length === 0 ? <StatusMessage tone="success" className="px-2 py-1 text-sm">{t("authoring.check.passes")}</StatusMessage> : null}
      {check.status === "checked" && check.problems.length > 0 ? (
        <StatusMessage tone="error" className="px-2 py-1 text-sm">
          <ul className="space-y-1">
            {check.problems.map((problem) => (
              <li key={`${problem.path} ${problem.message}`}>
                <span className="font-mono text-xs">{problem.path}</span> {problem.message}
              </li>
            ))}
          </ul>
        </StatusMessage>
      ) : null}
      <p className="app-help-text text-xs">{t("authoring.check.hint")}</p>
    </section>
  );
}
