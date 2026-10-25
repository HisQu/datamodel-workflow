import { useMemo } from "react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router";
import { builtInToolName } from "../../../api/content/processDefinitions";
import type { CheckRun, CheckStatus } from "../../../api/content/reviewDecoders";
import type { ToolTurnFinishedPayload, ToolTurnRequestedPayload, ToolValueOutput } from "../../../api/threads/liveMessages";
import { readableJsonText } from "../../../shared/formatting/readableJson";
import { appPaths } from "../../../shared/routing/appPaths";
import ErrorNotice from "../../../errors/ErrorNotice";
import CopyReference from "../../../ui/content/CopyReference";
import MarkdownRenderer from "../../../ui/content/MarkdownRenderer";
import DefinitionListItem from "../../../ui/layout/DefinitionListItem";
import { classNames } from "../../../ui/styles/classNames";
import CheckResultList from "../../reviews/checks/CheckResultList";
import { useThreadContext } from "../page/threadPageContext";
import { recordedProblemError } from "./recordedProblems";
import { checkCounts, formatDuration, hasUsage, runDurationMilliseconds, valuePreview, type RankedResult } from "./toolValues";
import { CostLine, UsageLine } from "./VersionsUsedList";

/**
 * Entries of tool turns (processes.md P-1, P-6, P-7): the frozen run (tool, runtime,
 * parameters, the inputs with what they read), and its result (outcome, runtime, whether
 * recorded outputs were reused, duration, and the output entries). Each output is its own
 * `step_output` entry; a proposal links to its review.
 */

const OUTCOME_CHIP: Record<ToolTurnFinishedPayload["outcome"], string> = {
  completed: "app-chip-success",
  failed: "app-chip-danger",
  cancelled: "app-chip-warning",
};

function ToolName({ tool, name }: { tool: string; name: string }) {
  const { t } = useTranslation();
  const builtIn = builtInToolName(tool);
  if (builtIn !== null) {
    return <span className="font-mono">{t("workflows.node.builtInTool", { tool: builtIn })}</span>;
  }
  return <Link to={appPaths.item(tool)} className="app-link font-mono underline">{name}</Link>;
}

export function ToolTurnRequestedBody({ payload }: { payload: ToolTurnRequestedPayload }) {
  const { t } = useTranslation();
  const { stepName } = useThreadContext();
  const route = payload.route.kind === "built_in" ? t("threads.toolTurn.onServer") : t("threads.toolTurn.onRuntime", { runtime: payload.route.runtime });
  const inputUses = new Map(payload.versions_used.inputs.map((use) => [use.input, use]));
  return (
    <>
      <span>
        {t("threads.toolTurn.requested", { step: stepName(payload.step_key, payload.step), route })} <ToolName tool={payload.run.tool} name={payload.run.tool_name} />
      </span>
      <details className="mt-1">
        <summary className="app-link cursor-pointer text-[11px]">{t("threads.turn.details")}</summary>
        <div className="mt-2 space-y-3 text-xs">
          <dl className="space-y-1">
            <DefinitionListItem term={t("threads.versions.step")} valueClassName="break-all font-mono">{payload.step}</DefinitionListItem>
            <DefinitionListItem term={t("threads.toolTurn.tool")} valueClassName="break-all font-mono">{payload.run.tool}</DefinitionListItem>
            {payload.versions_used.workflow === null ? null : (
              <DefinitionListItem term={t("threads.versions.workflow")} valueClassName="break-all font-mono">{payload.versions_used.workflow}</DefinitionListItem>
            )}
            <DefinitionListItem term={t("threads.versions.contentVersion")} valueClassName="break-all font-mono">{payload.versions_used.content_version}</DefinitionListItem>
            {payload.permission_profile === null ? null : <DefinitionListItem term={t("threads.turn.permissionProfile")}>{payload.permission_profile}</DefinitionListItem>}
            <DefinitionListItem term={t("threads.toolTurn.modelUse")}>{payload.run.model_use}</DefinitionListItem>
            {payload.proposes === null ? null : <DefinitionListItem term={t("threads.toolTurn.proposes")} valueClassName="font-mono">{payload.proposes}</DefinitionListItem>}
            <DefinitionListItem term={t("threads.toolTurn.runDigest")} valueClassName="break-all font-mono">{payload.run.run_digest}</DefinitionListItem>
            <DefinitionListItem term={t("threads.versions.serverVersion")} valueClassName="font-mono">{payload.versions_used.server_version}</DefinitionListItem>
          </dl>
          {Object.keys(payload.run.parameters).length === 0 ? null : (
            <div>
              <p className="app-text-muted text-[11px] font-semibold">{t("threads.toolTurn.parameters")}</p>
              <pre className="app-code-panel mt-1 max-h-40 overflow-auto whitespace-pre-wrap p-2 text-[11px]">{readableJsonText(payload.run.parameters, { sortKeys: false })}</pre>
            </div>
          )}
          <ul className="space-y-1">
            {Object.entries(payload.run.inputs).map(([name, value]) => {
              const use = inputUses.get(name);
              return (
                <li key={name}>
                  <span className="font-mono">{name}</span>{" "}
                  <span className="app-chip px-1.5 py-0 text-[10px]">{t(`threads.toolTurn.valueKinds.${value.kind}`)}</span>
                  {use === undefined || use.references_read.length === 0 ? null : (
                    <span className="app-text-muted break-all"> · {t("threads.toolCall.read", { references: use.references_read.join(", ") })}</span>
                  )}
                  {use === undefined || use.input_entry === null ? null : <span className="app-text-muted"> · #{use.input_entry}</span>}
                </li>
              );
            })}
          </ul>
        </div>
      </details>
    </>
  );
}

export function ToolTurnFinishedBody({ payload }: { payload: ToolTurnFinishedPayload }) {
  const { t, i18n } = useTranslation();
  const { threadId } = useThreadContext();
  const duration = runDurationMilliseconds(payload.started_at, payload.finished_at);
  const runtime = payload.runtime;
  return (
    <div className="space-y-2">
      {payload.problem === null ? null : <ErrorNotice error={recordedProblemError(payload.problem)} />}
      <ToolTurnOutcome payload={payload} />
      {payload.output_entries.length === 0 ? null : (
        <p className="text-xs">
          {t("threads.toolTurn.outputs")}{" "}
          {payload.output_entries.map((number, index) => (
            <span key={number}>
              {index === 0 ? "" : ", "}
              <Link to={appPaths.thread(threadId, number)} className="app-link font-mono underline">#{number}</Link>
            </span>
          ))}
        </p>
      )}
      <details>
        <summary className="app-link cursor-pointer text-[11px]">{t("threads.turn.details")}</summary>
        <dl className="mt-2 space-y-1 text-xs">
          <DefinitionListItem term={t("threads.turn.outcome")}>{t(`threads.turn.outcomes.${payload.outcome}`)}</DefinitionListItem>
          {runtime === null ? null : (
            <DefinitionListItem term={t("threads.toolTurn.ranOn")}>
              {runtime.runtime === "built_in"
                ? t("threads.toolTurn.builtInRuntime", { version: runtime.version })
                : t("threads.toolTurn.runtime", { runtime: runtime.runtime, version: runtime.version })}
              {runtime.sdk_version === null ? null : `, ${t("threads.toolTurn.sdk", { version: runtime.sdk_version })}`}
            </DefinitionListItem>
          )}
          {duration === null ? null : <DefinitionListItem term={t("threads.toolTurn.duration")}>{formatDuration(duration, i18n.resolvedLanguage)}</DefinitionListItem>}
          {hasUsage(payload.usage) ? (
            <DefinitionListItem term={t("threads.usage.title")}><UsageLine usage={payload.usage} /></DefinitionListItem>
          ) : null}
          {runtime?.environment_digest === undefined || runtime.environment_digest === null ? null : (
            <DefinitionListItem term={t("threads.toolTurn.environmentLabel")} valueClassName="break-all font-mono">{runtime.environment_digest}</DefinitionListItem>
          )}
          {Object.entries(payload.input_files ?? {}).map(([input, file]) => (
            <DefinitionListItem key={input} term={t("threads.toolTurn.inputFileLabel", { input })} valueClassName="break-all">
              {file.path} <span className="font-mono">{file.sha256}</span>
            </DefinitionListItem>
          ))}
          <DefinitionListItem term={t("threads.turn.answers")} valueClassName="font-mono">#{payload.request_entry}</DefinitionListItem>
          <DefinitionListItem term={t("threads.turn.providerContact")}>{t(`threads.turn.providerContacts.${payload.provider_contact}`)}</DefinitionListItem>
          <DefinitionListItem term={t("threads.toolTurn.reportedBy")}>{t(`threads.toolTurn.reporters.${payload.reported_by}`)}</DefinitionListItem>
          {payload.connector_id === null ? null : (
            <DefinitionListItem term={t("threads.turn.connector")} valueClassName="font-mono">{payload.connector_id}</DefinitionListItem>
          )}
        </dl>
      </details>
    </div>
  );
}

/**
 * What the reader needs of a finished tool run: the outcome when it isn't the expected one,
 * whether recorded outputs were reused, and what model calls cost.
 */
export function ToolTurnOutcome({ payload }: { payload: ToolTurnFinishedPayload }) {
  const { t } = useTranslation();
  // A tool that called no model has nothing to count.
  const cost = hasUsage(payload.usage) ? <CostLine usage={payload.usage} /> : null;
  if (payload.outcome === "completed" && !payload.memoized && cost === null) {
    return null;
  }
  return (
    <div className="flex flex-wrap items-center gap-2 text-[11px]">
      {payload.outcome === "completed" ? null : (
        <span className={classNames("app-chip px-2 py-0.5", OUTCOME_CHIP[payload.outcome])}>{t(`threads.turn.outcomes.${payload.outcome}`)}</span>
      )}
      {payload.memoized ? <span className="app-chip px-2 py-0.5">{t("threads.toolTurn.memoized")}</span> : null}
      {cost}
    </div>
  );
}

/** A ranking, best first: each result's score, label or reference (linked when it leads somewhere) and snippet. */
function RankedResultList({ results, more }: { results: readonly RankedResult[]; more: number }) {
  const { t, i18n } = useTranslation();
  const score = useMemo(() => new Intl.NumberFormat(i18n.language, { maximumFractionDigits: 3 }), [i18n.language]);
  return (
    <ol className="list-decimal space-y-1 pl-5 text-xs">
      {results.map((result) => {
        const name = result.label ?? result.reference;
        return (
          <li key={result.reference}>
            <span className="app-chip mr-1 px-1.5 py-0 font-mono text-[10px]">{t("threads.toolTurn.score", { score: score.format(result.score) })}</span>
            {result.href === null ? (
              <span className="break-all">{name}</span>
            ) : (
              <Link to={result.href} className="app-link break-all underline">{name}</Link>
            )}
            {result.label === null ? null : <span className="app-text-muted ml-1 break-all font-mono text-[10px]">{result.reference}</span>}
            {result.snippet === null ? null : <p className="app-text-muted whitespace-pre-wrap">{result.snippet}</p>}
          </li>
        );
      })}
      {more === 0 ? null : <li className="app-text-muted list-none">{t("threads.toolTurn.more", { count: more })}</li>}
    </ol>
  );
}

/** One output of a tool run: its name and kind, a short view, and the value as JSON. */
export function ToolValueBody({ part, output }: { part: string; output: ToolValueOutput }) {
  const { t } = useTranslation();
  return (
    <div className="space-y-1 text-sm">
      <p>
        {t("threads.toolTurn.output", { part })}{" "}
        <span className="app-chip px-1.5 py-0 text-[10px]">{t(`threads.toolTurn.valueKinds.${output.value_kind}`)}</span>
      </p>
      <ToolValuePreview output={output} />
      <details>
        <summary className="app-link cursor-pointer text-[11px]">{t("threads.toolTurn.value")}</summary>
        <pre className="app-code-panel mt-1 max-h-64 overflow-auto whitespace-pre-wrap p-2 text-[11px]">{readableJsonText(output.value, { sortKeys: false })}</pre>
        <p className="app-text-muted mt-1 break-all font-mono text-[10px]">{output.digest}</p>
      </details>
    </div>
  );
}

/**
 * A value at a glance. In a step's summary (`summary`), a check report reads as counts and
 * the checks that didn't pass; the output entry lists every check.
 */
export function ToolValuePreview({ output, summary = false }: { output: ToolValueOutput; summary?: boolean }) {
  const { t } = useTranslation();
  const preview = valuePreview(output.value_kind, output.value);
  return (
    <>
      {preview.kind === "text" && output.value_kind === "text" ? <MarkdownRenderer content={preview.text} className="app-markdown text-xs" /> : null}
      {preview.kind === "text" && output.value_kind !== "text" ? <p className="whitespace-pre-wrap text-xs">{preview.text}</p> : null}
      {preview.kind === "documents" ? <p className="text-xs">{t("threads.toolTurn.documents", { count: preview.count })}</p> : null}
      {preview.kind === "units" ? (
        <ul className="space-y-0.5 text-xs">
          {preview.units.map((unit) => (
            <li key={unit.reference}>
              <span className="app-text-muted break-all font-mono text-[10px]">{unit.reference}</span> {unit.text}
            </li>
          ))}
          {preview.more === 0 ? null : <li className="app-text-muted">{t("threads.toolTurn.more", { count: preview.more })}</li>}
        </ul>
      ) : null}
      {preview.kind === "ranked" ? <RankedResultList results={preview.results} more={preview.more} /> : null}
      {preview.kind === "item" ? (
        <p className="text-xs">
          {preview.reference === null ? (
            t("threads.toolTurn.newItem", { kind: preview.itemKind ?? "" })
          ) : (
            <>
              <Link to={appPaths.item(preview.reference)} className="app-link underline">{t("threads.toolTurn.openItem")}</Link>
              <CopyReference value={preview.reference} className="ml-1 inline-flex align-middle" />
            </>
          )}
        </p>
      ) : null}
      {preview.kind === "checks" && summary ? <CheckSummary run={preview.run} changeSetId={preview.changeSetId} /> : null}
      {preview.kind === "checks" && !summary ? (
        <div className="space-y-1">
          <CheckResultList results={preview.run.results} />
          {preview.run.processResults ? (
            <>
              <p className="app-title text-xs font-semibold">{t("reviews.checks.process")}</p>
              <CheckResultList results={preview.run.processResults} />
            </>
          ) : null}
          {preview.changeSetId === null ? null : <p className="text-xs"><OpenReviewLink changeSetId={preview.changeSetId} /></p>}
        </div>
      ) : null}
    </>
  );
}

/** "3 passed", or "1 failed, 2 passed" with the checks that didn't pass listed. */
function CheckSummary({ run, changeSetId }: { run: CheckRun; changeSetId: string | null }) {
  const { t } = useTranslation();
  const results = [...run.results, ...(run.processResults ?? [])];
  const notPassed = results.filter((result) => result.status !== "pass");
  return (
    <div className="space-y-1">
      <p className="text-sm">
        {checkCounts(results).map(({ status, count }) => t(CHECK_COUNT_KEYS[status], { count })).join(", ")}
        {changeSetId === null ? null : (
          <>
            {" "}
            <OpenReviewLink changeSetId={changeSetId} />
          </>
        )}
      </p>
      {notPassed.length === 0 ? null : <CheckResultList results={notPassed} />}
    </div>
  );
}

const CHECK_COUNT_KEYS: Record<CheckStatus, string> = {
  fail: "threads.toolStep.checks.failed",
  cannot_run: "threads.toolStep.checks.cannotRun",
  pass: "threads.toolStep.checks.passed",
};

function OpenReviewLink({ changeSetId }: { changeSetId: string }) {
  const { t } = useTranslation();
  return <Link to={appPaths.review(changeSetId)} className="app-link underline">{t("threads.output.openReview")}</Link>;
}
