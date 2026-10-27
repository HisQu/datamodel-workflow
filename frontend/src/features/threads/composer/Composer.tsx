import { PaperAirplaneIcon } from "@heroicons/react/24/solid";
import { useRef, useState, type KeyboardEvent } from "react";
import { useTranslation } from "react-i18next";
import type { ThreadSettings } from "../../../api/threads/liveMessages";
import { newClientKey, postMessage } from "../../../api/threads/threadsApi";
import ErrorNotice from "../../../errors/ErrorNotice";
import { useSubmission } from "../../../shared/state/useSubmission";
import AppButton from "../../../ui/buttons/AppButton";
import { FORM_CONTROL_CLASS } from "../../../ui/styles/formStyles";
import { changeThreadSettings } from "../data/settingsChanges";
import { useThreadContext } from "../page/threadPageContext";
import { describeComposer, type ComposerFacts } from "./answeringState";
import { addressesAgent, insertMention, matchingCandidates, mentionQueryAt, mentionsOf, mentionText, type MemberCandidate, type MentionCandidate } from "./mentions";
import TurnControls from "./TurnControls";
import Field from "../../../ui/forms/Field";
import SuggestionList from "../../../ui/forms/SuggestionList";
import { nextSuggestionIndex } from "../../../ui/forms/suggestionNavigation";

interface ComposerProps {
  /** Everything about the Thread except the draft. */
  facts: Omit<ComposerFacts, "draftAddressesAgent">;
  members: readonly MemberCandidate[];
  /** The last entry number the viewer has, for conditional changes. */
  lastEntryNumber: number;
  onFork: () => void;
}

/**
 * Write in the Thread (FR-THREAD-3): Markdown, agent (Q-64) and `@member` mentions, and entry
 * references. It says before sending whether the agent will answer, and keeps a message
 * queued for the agent's next turn while it works (T-6). Enter sends; Shift+Enter breaks.
 */
export default function Composer({ facts, members, lastEntryNumber, onFork }: ComposerProps) {
  const { t } = useTranslation();
  const { threadId, overview } = useThreadContext();
  const { agentMention } = overview;
  const textArea = useRef<HTMLTextAreaElement>(null);
  const [text, setText] = useState("");
  const [caret, setCaret] = useState(0);
  const [picked, setPicked] = useState<MemberCandidate[]>([]);
  const [activeSuggestion, setActiveSuggestion] = useState(0);
  const [clientMessageId, setClientMessageId] = useState(newClientKey);
  const { state: sending, submit } = useSubmission();
  const outlook = describeComposer({ ...facts, draftAddressesAgent: addressesAgent(text, agentMention) });

  const mentionListId = `composer-${threadId}-mentions`;
  const query = mentionQueryAt(text, caret);
  const suggestions = query === null ? [] : matchingCandidates(query.query, members, agentMention);

  if (!outlook.availability.canWrite) {
    return (
      <div className="app-surface space-y-2 rounded border p-3">
        <p className="app-text text-sm">{t(`threads.composer.cannotWrite.${outlook.availability.reason}`)}</p>
        <AppButton variant="secondary" size="sm" onClick={onFork}>{t("threads.fork.atLatest")}</AppButton>
        {outlook.agentBusy ? <TurnControls /> : null}
      </div>
    );
  }

  const choose = (candidate: MentionCandidate) => {
    if (query === null) return;
    const next = insertMention(text, query, caret, candidate);
    setText(next.text);
    setCaret(next.caret);
    setActiveSuggestion(0);
    if (candidate.kind === "user") {
      setPicked((current) => [...current, { userId: candidate.userId, displayName: candidate.displayName }]);
    }
    requestAnimationFrame(() => {
      textArea.current?.focus();
      textArea.current?.setSelectionRange(next.caret, next.caret);
    });
  };

  const send = () => {
    const message = text.trim();
    if (message === "" || sending.status === "submitting") return;
    submit(async () => {
      await postMessage(threadId, { text: message, mentions: mentionsOf(message, picked, agentMention), clientMessageId });
      setText("");
      setCaret(0);
      setPicked([]);
      setClientMessageId(newClientKey());
    });
  };

  const onKeyDown = (event: KeyboardEvent<HTMLTextAreaElement>) => {
    const next = nextSuggestionIndex(event.key, activeSuggestion, suggestions.length);
    if (next !== null) {
      event.preventDefault();
      setActiveSuggestion(next);
      return;
    }
    if (event.key === "Enter" && !event.shiftKey && !event.nativeEvent.isComposing) {
      event.preventDefault();
      const candidate = suggestions[Math.min(activeSuggestion, suggestions.length - 1)];
      if (candidate === undefined) {
        send();
      } else {
        choose(candidate);
      }
    }
  };

  return (
    <div className="app-surface space-y-2 rounded border p-3">
      {outlook.agentBusy ? <TurnControls /> : null}
      <div className="relative">
        {suggestions.length > 0 ? (
          <SuggestionList
            id={mentionListId}
            label={t("threads.composer.mentions")}
            items={suggestions}
            activeIndex={activeSuggestion}
            itemKey={(candidate) => (candidate.kind === "agent" ? "agent" : candidate.userId)}
            renderItem={(candidate) => (
              <>
                <span className="font-medium">{mentionText(candidate)}</span>
                <span className="app-text-muted ml-2 text-xs">
                  {candidate.kind === "agent" ? t("threads.composer.agentCandidate") : t("threads.composer.memberCandidate")}
                </span>
              </>
            )}
            onChoose={choose}
            placement="above"
          />
        ) : null}
        <Field id={`composer-${threadId}`} labelHidden label={t("threads.composer.label")}>
          {(control) => (
            <textarea
              {...control}
              ref={textArea}
              rows={3}
              className={`${FORM_CONTROL_CLASS} resize-y`}
              value={text}
              placeholder={t("threads.composer.placeholder", { mention: agentMention })}
              onChange={(event) => {
                setText(event.target.value);
                setCaret(event.target.selectionStart);
                // A changed text is a new message: a retry of the old one must not reuse its key.
                if (sending.status === "failed") setClientMessageId(newClientKey());
              }}
              onSelect={(event) => { setCaret(event.currentTarget.selectionStart); }}
              onKeyDown={onKeyDown}
            />
          )}
        </Field>
      </div>
      {sending.status === "failed" ? <ErrorNotice error={sending.error} /> : null}
      <div className="flex flex-wrap items-center gap-2">
        <p className="app-text-muted min-w-0 flex-1 text-xs" aria-live="polite">
          {outlook.agentOutlook === null ? null : t(`threads.composer.outlook.${outlook.agentOutlook}`, { mention: agentMention })}
        </p>
        {facts.viewerIsHost ? <AnsweringPolicyControl lastEntryNumber={lastEntryNumber} /> : null}
        <AppButton variant="primary" size="sm" onClick={send} disabled={text.trim() === "" || sending.status === "submitting"}>
          <PaperAirplaneIcon className="h-4 w-4" aria-hidden="true" />
          {outlook.agentBusy && addressesAgent(text, agentMention) ? t("threads.composer.queue") : t("threads.composer.send")}
        </AppButton>
      </div>
    </div>
  );
}

const POLICIES: readonly ThreadSettings["answering_policy"][] = ["addressed_or_step_due", "every_message"];

/** The host's setting of when the agent answers (FR-THREAD-7). */
function AnsweringPolicyControl({ lastEntryNumber }: { lastEntryNumber: number }) {
  const { t } = useTranslation();
  const { threadId, overview } = useThreadContext();
  const { state, submit } = useSubmission();
  const policy = overview.settings.answering_policy;
  return (
    <Field
      layout="inline"
      label={t("threads.answering.label")}
      errors={state.status === "failed" ? <span className="app-status-text-error">{t("threads.answering.failed")}</span> : undefined}
      className="app-text-muted gap-1 text-xs"
    >
      {(control) => (
        <select
          {...control}
          className="app-input app-select app-input-compact w-auto py-0.5 text-xs"
          value={policy}
          disabled={state.status === "submitting"}
          onChange={(event) => {
            const chosen = POLICIES.find((candidate) => candidate === event.target.value);
            if (chosen === undefined || chosen === policy) return;
            submit(() => changeThreadSettings(threadId, lastEntryNumber, { ...overview.settings, answering_policy: chosen }, overview.bindings));
          }}
        >
          {POLICIES.map((candidate) => (
            <option key={candidate} value={candidate}>{t(`threads.answering.policies.${candidate}`)}</option>
          ))}
        </select>
      )}
    </Field>
  );
}
