import { ArrowDownTrayIcon } from "@heroicons/react/20/solid";
import type { ReactNode } from "react";
import { useTranslation } from "react-i18next";
import { TURN_OUTCOME_TONE } from "../status/turnOutcomeTone";
import type {
  StepOutputPayload,
  ThreadEntry,
  ToolCallPayload,
  TurnFinishedPayload,
  TurnRequestedPayload,
} from "../../../api/threads/liveMessages";
import { downloadText, textFileName } from "../../../shared/files/textDownload";
import AppButton from "../../../ui/buttons/AppButton";
import CopyReference from "../../../ui/content/CopyReference";
import RunMarkdown from "./RunMarkdown";
import DefinitionListItem from "../../../ui/layout/DefinitionListItem";
import { capabilityLabel, hintText } from "../hosting/routeFitText";
import CurrentStepLink from "../page/currentStep/CurrentStepLink";
import { stepStopped } from "../page/currentStep/stepFocus";
import { useThreadContext } from "../page/threadPageContext";
import { AgentSetupSummary, TryReplyAgain, TryWithDmwOnly } from "./AgentSetupView";
import EntryLink from "./EntryLink";
import { resultGlance } from "./resultGlance";
import { incompleteReasonOf, type IncompleteReason } from "./turnEnding";
import AnnotationSetView from "../../annotation/AnnotationSetView";
import { SelectionToChat } from "../../chatReferences";
import { ReviewedChangeSet } from "../../reviews";
import InstanceDataOutput from "./InstanceDataOutput";
import type { TurnStep } from "./logBlocks";
import RecordedProblemNotice from "./RecordedProblemNotice";
import { recordedRequestText } from "./recordedRequest";
import { ToolValueBody } from "./ToolTurnEntries";
import { useRouteName } from "./routeNames";
import ToolCallDetails from "./ToolCallDetails";
import { hasUsage } from "./toolValues";
import VersionsUsedList, { CostLine, UsageLine } from "./VersionsUsedList";
import Chip from "../../../ui/feedback/Chip";
import SourceView from "../../../ui/content/source/SourceView";

/**
 * Entries of agent turns (threads.md T-2, T-4, T-12): the request with its frozen input and
 * exact versions, tool calls (collapsed, mcp-endpoint.md "What is recorded"), step outputs,
 * and the result with the agent's answer, usage and what ran it.
 */

export function TurnRequestedBody({ entry, payload }: { entry: number; payload: TurnRequestedPayload }) {
  const { t } = useTranslation();
  const { stepName, overview } = useThreadContext();
  const what = payload.turn_kind === "step" ? stepName(payload.step_key, payload.step) : t("threads.turn.reply");
  const unknown = unknownCapabilities(payload);
  const talk = payload.talk ?? null;
  const route = useRouteName(payload.route);
  return (
    <>
      <span>
        {t(talk === null ? "threads.turn.askedAgent" : "threads.turn.talked", { what })}
        {payload.covers.length === 0
          ? null
          : ` ${t("threads.turn.covers", { count: payload.covers.length, entries: payload.covers.join(", ") })}`}
      </span>
      {talk === null ? null : (
        <>
          <p className="mt-1 whitespace-pre-wrap text-sm">{talk.request}</p>
          <p className="app-text-muted text-xs">{t(`threads.turn.talkContinuations.${talk.continuation}`)}</p>
        </>
      )}
      {unknown.length === 0 ? null : (
        <p className="app-warning-highlight-text mt-1 text-xs">
          {t("threads.turn.capabilitiesUnknown", {
            capabilities: unknown
              .map(({ capability, hint }) =>
                hint === null
                  ? capabilityLabel(t, capability)
                  : `${capabilityLabel(t, capability)} (${hintText(t, hint)})`,
              )
              .join(", "),
          })}
        </p>
      )}
      <details className="mt-1">
        <summary className="app-link cursor-pointer text-[11px]">{t("threads.turn.details")}</summary>
        <div className="mt-2 space-y-3">
          <dl className="space-y-1 text-xs">
            <DefinitionListItem term={t("threads.turn.route")}>{route}</DefinitionListItem>
            <DefinitionListItem term={t("threads.turn.permissionProfile")}>
              {payload.permission_profile}
            </DefinitionListItem>
            <DefinitionListItem term={t("threads.turn.session")}>
              {t(`threads.turn.sessionModes.${payload.session.mode}`)}
            </DefinitionListItem>
            <DefinitionListItem term={t("threads.turn.tools")} valueClassName="font-mono">
              {[...payload.tools.dmw, ...payload.tools.skill_servers, ...payload.tools.agent_skills].join(", ") || "–"}
            </DefinitionListItem>
            <DefinitionListItem term={t("threads.turn.basedOn")}>
              <EntryLink entry={payload.based_on_entry} />
            </DefinitionListItem>
          </dl>
          <VersionsUsedList versions={payload.versions_used} />
          {/* The exact request as a text file, to review apart from the Run (#133). */}
          {payload.input.length === 0 ? null : (
            <AppButton
              variant="ghost"
              size="xs"
              onClick={() => {
                downloadText(
                  textFileName(`request ${String(entry)} ${overview.title}`, "request", "txt"),
                  recordedRequestText(payload.input, t),
                  "text/plain",
                );
              }}
            >
              <ArrowDownTrayIcon className="size-3.5" aria-hidden="true" />
              {t("threads.turn.downloadRequest")}
            </AppButton>
          )}
          {payload.input.map((block, index) => (
            <details key={`${block.purpose}-${String(index)}`}>
              <summary className="app-text-muted cursor-pointer text-[11px]">
                {t(`threads.turn.inputPurposes.${block.purpose}`)}
              </summary>
              <SourceView
                label={t(`threads.turn.inputPurposes.${block.purpose}`)}
                language="plaintext"
                value={block.text}
                className="mt-1"
              />
            </details>
          ))}
        </div>
      </details>
    </>
  );
}

/** The requirements no fact stated when the turn was prepared, with an agent's estimate if any: it ran with a warning (D17). */
function unknownCapabilities(
  payload: TurnRequestedPayload,
): { readonly capability: string; readonly hint: boolean | number | string | null }[] {
  const unknown = new Map<string, boolean | number | string | null>();
  for (const requirement of payload.capabilities?.requirements ?? []) {
    if (requirement.outcome === "unknown" && !unknown.has(requirement.capability))
      unknown.set(requirement.capability, requirement.hint?.value ?? null);
  }
  return [...unknown].map(([capability, hint]) => ({ capability, hint }));
}

export function TurnFinishedBody({
  entry,
  payload,
  turnStep = null,
}: {
  entry: ThreadEntry;
  payload: TurnFinishedPayload;
  turnStep?: TurnStep | null;
}) {
  const { t } = useTranslation();
  const setup = payload.agent_setup ?? null;
  const incomplete = incompleteReasonOf(payload);
  return (
    <div className="space-y-2">
      {payload.agent_messages.map((text, index) => (
        <RunMarkdown
          key={`${entry.number.toString()}-${String(index)}`}
          content={text}
          className="app-markdown text-sm"
        />
      ))}
      {payload.problem === null ? null : (
        <RecordedProblemNotice problem={payload.problem} connectorId={payload.connector_id} />
      )}
      {incomplete === null ? null : <IncompleteAnswer reason={incomplete} stepKey={turnStep?.stepKey ?? null} />}
      {payload.redacted_patterns.length === 0 ? null : (
        <p className="app-status-text-warning text-xs">
          {t("threads.turn.redacted", { patterns: payload.redacted_patterns.join(", ") })}
        </p>
      )}
      <div className="flex flex-wrap items-center gap-2">
        {/* A recorded problem's notice says the turn failed; the chip says an outcome only where nothing else does. */}
        {payload.outcome !== "completed" && payload.problem === null ? (
          <Chip tone={TURN_OUTCOME_TONE[payload.outcome]}>{t(`threads.turn.outcomes.${payload.outcome}`)}</Chip>
        ) : incomplete === null ? null : (
          <Chip tone="warning">{t("threads.turn.incomplete")}</Chip>
        )}
        {hasUsage(payload.usage) ? <CostLine usage={payload.usage} /> : null}
        {setup === null ? null : (
          <Chip size="compact">
            {t("threads.turn.agentSetup.chip", { setup: t(`threads.turn.agentSetup.${setup.setup}`) })}
          </Chip>
        )}
      </div>
      {payload.outcome === "failed" && turnStep === null ? (
        <TryReplyAgain requestEntry={payload.request_entry} />
      ) : null}
      {payload.outcome === "failed" && setup?.setup === "extend" ? (
        <TryWithDmwOnly turnStep={turnStep} requestEntry={payload.request_entry} />
      ) : null}
      <details>
        <summary className="app-link cursor-pointer text-[11px]">{t("threads.turn.details")}</summary>
        <dl className="mt-2 space-y-1 text-xs">
          <DefinitionListItem term={t("threads.turn.outcome")}>
            {t(`threads.turn.outcomes.${payload.outcome}`)}
          </DefinitionListItem>
          {payload.agent === null ? null : (
            <DefinitionListItem term={t("threads.turn.agent")}>
              {[payload.agent.name, payload.agent.version, payload.agent.model_id]
                .filter((part) => part !== null)
                .join(", ")}
            </DefinitionListItem>
          )}
          <DefinitionListItem term={t("threads.usage.title")}>
            <UsageLine usage={payload.usage} />
          </DefinitionListItem>
          <DefinitionListItem term={t("threads.turn.answers")}>
            <EntryLink entry={payload.request_entry} />
          </DefinitionListItem>
          {payload.output_entry === null ? null : (
            <DefinitionListItem term={t("threads.turn.output")}>
              <EntryLink entry={payload.output_entry} />
            </DefinitionListItem>
          )}
          <DefinitionListItem term={t("threads.turn.providerContact")}>
            {t(`threads.turn.providerContacts.${payload.provider_contact}`)}
          </DefinitionListItem>
          {payload.session_use === null ? null : (
            <DefinitionListItem term={t("threads.turn.session")}>
              {t(`threads.turn.sessionModes.${sessionModeOf(payload.session_use)}`)}
            </DefinitionListItem>
          )}
          <DefinitionListItem term={t("threads.turn.permissionProfile")}>
            {payload.permission_profile}
          </DefinitionListItem>
          {setup === null ? null : <AgentSetupSummary setup={setup} />}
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

/**
 * A completed turn that stopped short says why and what to do (F133); where its step failed for it, it leads to that
 * step's Try again, which says the rest.
 */
function IncompleteAnswer({ reason, stepKey }: { reason: IncompleteReason; stepKey: string | null }) {
  const { t } = useTranslation();
  const { overview } = useThreadContext();
  const current = overview.projection.current_step ?? null;
  const retryAtStep = stepKey !== null && current?.step_key === stepKey && stepStopped(current.display_state);
  return (
    <p className="flex flex-wrap items-center gap-x-2 text-sm">
      <span>{t(`threads.turn.stopReasons.${reason}`)}</span>
      {retryAtStep ? <CurrentStepLink purpose="look" /> : null}
    </p>
  );
}

/** A DMW tool the agent called, collapsed by default: its arguments and what it read. */
export function ToolCallBody({ payload, threadId }: { payload: ToolCallPayload; threadId?: string }) {
  const { t } = useTranslation();
  return (
    <details>
      <summary className="cursor-pointer">
        {t("threads.toolCall.summary", {
          tool: payload.tool,
          outcome: payload.outcome,
          milliseconds: payload.duration_milliseconds,
        })}
      </summary>
      <ToolCallDetails payload={payload} threadId={threadId} />
    </details>
  );
}

/** Selecting text in what a Thread entry shows asks the agent about the entry `<thread>#n` (F96): one boundary for every view of an entry's output. */
export function AskAboutEntry({ entry, children }: { entry: number; children: ReactNode }) {
  const { t } = useTranslation();
  const { threadId, overview } = useThreadContext();
  return (
    <SelectionToChat
      projectId={overview.projectId}
      subject={{ reference: `${threadId}#${String(entry)}`, name: t("chatReferences.entry", { number: entry }) }}
    >
      {children}
    </SelectionToChat>
  );
}

/** A step's output; with its entry number, selecting text in it asks the agent about that entry. */
/** `entryThread`: the Run the entry is stored in, its parent's for an entry a fork inherited. */
export function StepOutputBody({
  payload,
  entry,
  entryThread,
}: {
  payload: StepOutputPayload;
  entry?: number;
  entryThread?: string;
}) {
  const { t } = useTranslation();
  const { outputsInStep } = useThreadContext();
  // The current step shows what it reads, such as the result it asks to accept: the log names it and points there,
  // once (F104; hill climb round 1, C2).
  if (entry !== undefined && outputsInStep.has(entry)) {
    return (
      <p className="flex flex-wrap items-center gap-x-2 text-sm">
        <span>{resultGlance(payload.output, t)}</span>
        <CurrentStepLink purpose="look" />
      </p>
    );
  }
  const body = <StepOutputContent payload={payload} entry={entry} entryThread={entryThread} />;
  return entry === undefined ? body : <AskAboutEntry entry={entry}>{body}</AskAboutEntry>;
}

function StepOutputContent({
  payload,
  entry,
  entryThread,
}: {
  payload: StepOutputPayload;
  entry: number | undefined;
  entryThread: string | undefined;
}) {
  const { t } = useTranslation();
  const { changeSetReviewAt, changeSetOutputAt, requestInStep, outputsInStep } = useThreadContext();
  const output = payload.output;
  const reviewAt = output.output_kind === "change_set" ? changeSetReviewAt(output.change_set_id, entry) : null;
  const newest = output.output_kind === "change_set" ? changeSetOutputAt(output.change_set_id) : null;
  if (output.output_kind === "value") {
    return <ToolValueBody part={payload.part} output={output} entry={entry} entryThread={entryThread} />;
  }
  if (output.output_kind === "change_set") {
    // A later review draws the change set: this step's result is one line that links there (usability round 6).
    if (reviewAt !== null && (entry === undefined || reviewAt > entry)) {
      return (
        <p className="flex flex-wrap items-center gap-x-2 text-sm">
          <span>{t("threads.output.changeSetProposed")}</span>
          {requestInStep === reviewAt ? (
            <CurrentStepLink purpose="look" />
          ) : (
            <EntryLink entry={reviewAt} below={true}>
              {t("threads.output.reviewedIn", { entry: reviewAt })}
            </EntryLink>
          )}
        </p>
      );
    }
    // Else a later step's output of it draws it in its entry: this one is a line that links there, saying whether it was
    // revised since (Johannes, 19 Nov 09:44: "there is still redundant stuff in the run threads views"). Where the current
    // step reads that output instead, not every step draws it there, so this one stays drawn as before.
    if (newest !== null && entry !== undefined && newest.entry > entry && !outputsInStep.has(newest.entry)) {
      return (
        <p className="flex flex-wrap items-center gap-x-2 text-sm">
          <span>{t("threads.output.changeSetProposed")}</span>
          <EntryLink entry={newest.entry}>
            {t(newest.head === output.head ? "threads.output.shownIn" : "threads.output.revisedIn", {
              entry: newest.entry,
            })}
          </EntryLink>
        </p>
      );
    }
    // What the change set models shows in place, as its review step shows it (F163); a corpus import's proposal is listed under import proposals.
    return (
      <div>
        <p className="flex flex-wrap items-center gap-x-2 text-sm">
          <span>{t("threads.output.changeSetProposed")}</span>
          <CopyReference value={`${output.change_set_id}@${output.head}`} />
        </p>
        {output.collection === "corpus" ? null : <ReviewedChangeSet changeSetId={output.change_set_id} />}
      </div>
    );
  }
  if (output.output_kind === "instance_data") {
    return <InstanceDataOutput output={output} entry={entry} entryThread={entryThread} />;
  }
  return <AnnotationSetView output={output} />;
}

function sessionModeOf(use: NonNullable<TurnFinishedPayload["session_use"]>): TurnRequestedPayload["session"]["mode"] {
  switch (use) {
    case "continued":
      return "continue";
    case "resumed":
      return "resume";
    case "fresh":
    case "isolated":
      return use;
  }
}
