import { useTranslation } from "react-i18next";
import type { Author, ThreadEntry } from "../../../api/threads/liveMessages";
import MarkdownRenderer from "../../../ui/content/MarkdownRenderer";
import { useThreadContext } from "../page/threadPageContext";
import EntryFrame from "./EntryFrame";
import { HumanInputBody, HumanStepRequestedBody } from "./HumanStepEntries";
import {
  ForkOfferedBody,
  ForkOriginBody,
  HostChangedBody,
  HostingChangedBody,
  ProblemBody,
  SettingsChangedBody,
  ThreadStartedBody,
  WorkflowEventBody,
} from "./LogEventEntries";
import { ToolTurnFinishedBody, ToolTurnRequestedBody } from "./ToolTurnEntries";
import { StepOutputBody, ToolCallBody, TurnFinishedBody, TurnRequestedBody } from "./TurnEntries";

/**
 * One entry, drawn by its kind (threads.md T-2). Messages and agent answers are cards;
 * records of what happened to the Thread are single lines; agent text is Markdown without
 * raw HTML (`MarkdownRenderer`).
 */
export default function ThreadEntryView({ entry }: { entry: ThreadEntry }) {
  const { t } = useTranslation();
  const { nameOf } = useThreadContext();
  const author = authorLabel(entry.author, nameOf, t("threads.entry.agent"), t("threads.entry.system"));
  const payload = entry.payload;

  switch (payload.kind) {
    case "message":
      return (
        <EntryFrame entry={entry} authorLabel={author} layout="card" tone="person">
          <MarkdownRenderer content={payload.text} className="app-markdown text-sm" />
        </EntryFrame>
      );
    case "turn_finished":
      return (
        <EntryFrame entry={entry} authorLabel={author} layout="card" tone="agent">
          <TurnFinishedBody entry={entry} payload={payload} />
        </EntryFrame>
      );
    case "human_step_requested":
      return (
        <EntryFrame entry={entry} authorLabel={t("threads.humanStep.title", { step: payload.step_key })} layout="card" tone="system">
          <HumanStepRequestedBody entry={entry} payload={payload} />
        </EntryFrame>
      );
    case "human_input":
      return (
        <EntryFrame entry={entry} authorLabel={author} layout="card" tone="person">
          <HumanInputBody payload={payload} />
        </EntryFrame>
      );
    case "step_output":
      return (
        <EntryFrame entry={entry} authorLabel={t("threads.output.title")} layout="card" tone="agent">
          <StepOutputBody payload={payload} />
        </EntryFrame>
      );
    case "problem":
      return (
        <EntryFrame entry={entry} authorLabel={t("threads.events.problem")} layout="card" tone="system">
          <ProblemBody payload={payload} />
        </EntryFrame>
      );
    case "fork_offered":
      return (
        <EntryFrame entry={entry} authorLabel={author} layout="card" tone="system">
          <ForkOfferedBody entry={entry} payload={payload} />
        </EntryFrame>
      );
    case "tool_turn_finished":
      return (
        <EntryFrame entry={entry} authorLabel={t("threads.toolTurn.title")} layout="card" tone="agent">
          <ToolTurnFinishedBody payload={payload} />
        </EntryFrame>
      );
    case "tool_turn_requested":
      return (
        <EntryFrame entry={entry} authorLabel={author} layout="line">
          <ToolTurnRequestedBody payload={payload} />
        </EntryFrame>
      );
    case "turn_requested":
      return (
        <EntryFrame entry={entry} authorLabel={author} layout="line">
          <TurnRequestedBody payload={payload} />
        </EntryFrame>
      );
    case "tool_call":
      return (
        <EntryFrame entry={entry} authorLabel={author} layout="line">
          <ToolCallBody payload={payload} />
        </EntryFrame>
      );
    case "thread_started":
      return (
        <EntryFrame entry={entry} authorLabel={author} layout="line">
          <ThreadStartedBody payload={payload} />
        </EntryFrame>
      );
    case "fork_origin":
      return (
        <EntryFrame entry={entry} authorLabel={author} layout="line">
          <ForkOriginBody payload={payload} />
        </EntryFrame>
      );
    case "settings_changed":
      return (
        <EntryFrame entry={entry} authorLabel={author} layout="line">
          {author}: <SettingsChangedBody payload={payload} />
        </EntryFrame>
      );
    case "workflow_event":
      return (
        <EntryFrame entry={entry} authorLabel={author} layout="line">
          <WorkflowEventBody payload={payload} />
        </EntryFrame>
      );
    case "host_changed":
      return (
        <EntryFrame entry={entry} authorLabel={author} layout="line">
          <HostChangedBody payload={payload} />
        </EntryFrame>
      );
    case "hosting_changed":
      return (
        <EntryFrame entry={entry} authorLabel={author} layout="line">
          <HostingChangedBody payload={payload} />
        </EntryFrame>
      );
  }
}

function authorLabel(author: Author, nameOf: (userId: string) => string, agent: string, system: string): string {
  switch (author.kind) {
    case "user":
      return nameOf(author.user_id);
    case "agent":
      return agent;
    case "system":
      return system;
  }
}
