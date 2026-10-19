import { useTranslation } from "react-i18next";
import { Link } from "react-router";
import type {
  StepOutputPayload,
  ThreadEntry,
  ToolCallPayload,
  TurnFinishedPayload,
  TurnRequestedPayload,
} from "../../../api/threads/liveMessages";
import { appPaths } from "../../../app/appPaths";
import ErrorNotice from "../../../errors/ErrorNotice";
import MarkdownRenderer from "../../../ui/content/MarkdownRenderer";
import DefinitionListItem from "../../../ui/layout/DefinitionListItem";
import { classNames } from "../../../ui/styles/classNames";
import { recordedProblemError } from "./recordedProblems";
import { ToolValueBody } from "./ToolTurnEntries";
import { routeLabel } from "./routeLabels";
import VersionsUsedList, { UsageLine } from "./VersionsUsedList";

/**
 * Entries of agent turns (threads.md T-2, T-4, T-12): the request with its frozen input and
 * exact versions, tool calls (collapsed, mcp-endpoint.md "What is recorded"), step outputs,
 * and the result with the agent's answer, usage and what ran it.
 */

export function TurnRequestedBody({ payload }: { payload: TurnRequestedPayload }) {
  const { t } = useTranslation();
  const what = payload.turn_kind === "step" ? t("threads.turn.step", { step: payload.step_key ?? payload.step ?? "" }) : t("threads.turn.reply");
  return (
    <>
      <span>
        {t("threads.turn.requested", { what, route: routeLabel(payload.route, t) })}
        {payload.covers.length === 0 ? null : ` ${t("threads.turn.covers", { entries: payload.covers.map((number) => `#${String(number)}`).join(", ") })}`}
      </span>
      <details className="mt-1">
        <summary className="app-link cursor-pointer text-[11px]">{t("threads.turn.details")}</summary>
        <div className="mt-2 space-y-3">
          <dl className="space-y-1 text-xs">
            <DefinitionListItem term={t("threads.turn.permissionProfile")}>{payload.permission_profile}</DefinitionListItem>
            <DefinitionListItem term={t("threads.turn.session")}>{t(`threads.turn.sessionModes.${payload.session.mode}`)}</DefinitionListItem>
            <DefinitionListItem term={t("threads.turn.tools")} valueClassName="font-mono">
              {[...payload.tools.dmw, ...payload.tools.skill_servers, ...payload.tools.agent_skills].join(", ") || "–"}
            </DefinitionListItem>
            <DefinitionListItem term={t("threads.turn.basedOn")} valueClassName="font-mono">#{payload.based_on_entry}</DefinitionListItem>
            <DefinitionListItem term={t("threads.turn.inputDigest")} valueClassName="break-all font-mono">{payload.input_digest}</DefinitionListItem>
          </dl>
          <VersionsUsedList versions={payload.versions_used} />
          {payload.input.map((block, index) => (
            <details key={`${block.purpose}-${String(index)}`}>
              <summary className="app-text-muted cursor-pointer text-[11px]">{t(`threads.turn.inputPurposes.${block.purpose}`)}</summary>
              <pre className="app-code-panel mt-1 max-h-64 overflow-auto whitespace-pre-wrap p-2 text-[11px]">{block.text}</pre>
            </details>
          ))}
        </div>
      </details>
    </>
  );
}

export function TurnFinishedBody({ entry, payload }: { entry: ThreadEntry; payload: TurnFinishedPayload }) {
  const { t } = useTranslation();
  return (
    <div className="space-y-2">
      {payload.agent_messages.map((text, index) => (
        <MarkdownRenderer key={`${entry.number.toString()}-${String(index)}`} content={text} className="app-markdown text-sm" />
      ))}
      {payload.problem === null ? null : <ErrorNotice error={recordedProblemError(payload.problem)} />}
      {payload.redacted_patterns.length === 0 ? null : (
        <p className="app-status-text-warning text-xs">{t("threads.turn.redacted", { patterns: payload.redacted_patterns.join(", ") })}</p>
      )}
      <div className="flex flex-wrap items-center gap-2">
        <span className={classNames("app-chip px-2 py-0.5 text-[11px]", OUTCOME_CHIP[payload.outcome])}>{t(`threads.turn.outcomes.${payload.outcome}`)}</span>
        {payload.agent === null ? null : (
          <span className="app-text-muted text-[11px]">
            {[payload.agent.name, payload.agent.version, payload.agent.model_id].filter((part) => part !== null).join(" · ")}
          </span>
        )}
        <UsageLine usage={payload.usage} />
      </div>
      <details>
        <summary className="app-link cursor-pointer text-[11px]">{t("threads.turn.details")}</summary>
        <dl className="mt-2 space-y-1 text-xs">
          <DefinitionListItem term={t("threads.turn.answers")} valueClassName="font-mono">#{payload.request_entry}</DefinitionListItem>
          {payload.output_entry === null ? null : (
            <DefinitionListItem term={t("threads.turn.output")} valueClassName="font-mono">#{payload.output_entry}</DefinitionListItem>
          )}
          <DefinitionListItem term={t("threads.turn.providerContact")}>{t(`threads.turn.providerContacts.${payload.provider_contact}`)}</DefinitionListItem>
          {payload.session_use === null ? null : (
            <DefinitionListItem term={t("threads.turn.session")}>{t(`threads.turn.sessionModes.${sessionModeOf(payload.session_use)}`)}</DefinitionListItem>
          )}
          <DefinitionListItem term={t("threads.turn.permissionProfile")}>{payload.permission_profile}</DefinitionListItem>
          {payload.connector_id === null ? null : (
            <DefinitionListItem term={t("threads.turn.connector")} valueClassName="font-mono">{payload.connector_id}</DefinitionListItem>
          )}
        </dl>
        {payload.local_tool_calls.length === 0 ? null : (
          <ul className="mt-2 space-y-1 text-xs">
            {payload.local_tool_calls.map((call) => (
              <li key={call.tool_call_id} className="app-text-muted">
                {t("threads.turn.localToolCall", { title: call.title, kind: call.tool_kind, status: call.status })}
                {call.locations.length === 0 ? null : ` · ${call.locations.join(", ")}`}
              </li>
            ))}
          </ul>
        )}
      </details>
    </div>
  );
}

/** A DMW tool the agent called, collapsed by default: its arguments and what it read. */
export function ToolCallBody({ payload }: { payload: ToolCallPayload }) {
  const { t } = useTranslation();
  return (
    <details>
      <summary className="cursor-pointer">
        {t("threads.toolCall.summary", { tool: payload.tool, outcome: payload.outcome, milliseconds: payload.duration_milliseconds })}
      </summary>
      <div className="mt-1 space-y-1">
        <pre className="app-code-panel max-h-48 overflow-auto whitespace-pre-wrap p-2 text-[11px]">{JSON.stringify(payload.arguments, null, 2)}</pre>
        {payload.references_read.length === 0 ? null : (
          <p className="break-all font-mono text-[11px]">{t("threads.toolCall.read", { references: payload.references_read.join(", ") })}</p>
        )}
      </div>
    </details>
  );
}

export function StepOutputBody({ payload }: { payload: StepOutputPayload }) {
  const { t } = useTranslation();
  const output = payload.output;
  if (output.output_kind === "value") {
    return <ToolValueBody part={payload.part} output={output} />;
  }
  if (output.output_kind === "change_set") {
    return (
      <p className="text-sm">
        {t("threads.output.changeSet", { changeSet: output.change_set_id, head: output.head })}{" "}
        <Link to={output.collection === "corpus" ? appPaths.importProposal(output.change_set_id) : appPaths.review(output.change_set_id)} className="app-link underline">
          {t("threads.output.openReview")}
        </Link>
      </p>
    );
  }
  return (
    <div className="space-y-1 text-sm">
      <p>{t("threads.output.annotations", { count: output.annotations.length, document: output.document, labels: output.label_list })}</p>
      <ul className="space-y-0.5 text-xs">
        {output.annotations.map((annotation) => (
          <li key={`${annotation.segment}:${String(annotation.start)}:${String(annotation.end)}:${annotation.label}`}>
            <span className="app-chip mr-1 px-1.5 py-0 text-[10px]">{annotation.label}</span>
            <q>{annotation.quote}</q>
            <span className="app-text-muted ml-1 font-mono text-[10px]">{annotation.segment}</span>
            {annotation.note === "" ? null : <span className="app-text-muted"> — {annotation.note}</span>}
          </li>
        ))}
      </ul>
    </div>
  );
}

const OUTCOME_CHIP: Record<TurnFinishedPayload["outcome"], string> = {
  completed: "app-chip-success",
  failed: "app-chip-danger",
  cancelled: "app-chip-warning",
};

function sessionModeOf(use: NonNullable<TurnFinishedPayload["session_use"]>): "continue" | "fresh" | "isolated" {
  return use === "continued" ? "continue" : use;
}
