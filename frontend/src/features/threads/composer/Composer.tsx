import { PaperAirplaneIcon } from "@heroicons/react/24/solid";
import { useRef, useState, type KeyboardEvent } from "react";
import { useTranslation } from "react-i18next";
import { newClientKey, postMessage } from "../../../api/threads/threadsApi";
import ErrorNotice from "../../../errors/ErrorNotice";
import { useSubmission } from "../../../shared/state/useSubmission";
import AppButton from "../../../ui/buttons/AppButton";
import ForkIcon from "../../../ui/icons/ForkIcon";
import { FORM_CONTROL_CLASS } from "../../../ui/styles/formStyles";
import SegmentedControl from "../../../ui/navigation/SegmentedControl";
import ChooseAgent from "../hosting/ChooseAgent";
import { useThreadContext } from "../page/threadPageContext";
import { describeComposer, type ComposerFacts } from "./answeringState";
import ComposerSuggestionList from "./ComposerSuggestionList";
import { addressesAgent, mentionsOf, type MemberCandidate } from "./mentions";
import TurnControls from "./TurnControls";
import { useComposerSuggestions } from "./useComposerSuggestions";
import { insertReferenceAt } from "./suggestions";
import { LibraryPicker } from "../../search";
import type { ItemKind } from "../../../api/content/reviewDecoders";
import Field from "../../../ui/forms/Field";
import { suggestionOptionId } from "../../../ui/forms/suggestionNavigation";

/** What Add… finds: the library items `@` inserts by reference. */
const ADDABLE_KINDS: readonly ItemKind[] = ["artifact", "tool"];

interface ComposerProps {
  /** Everything about the Thread except the draft. */
  facts: Omit<ComposerFacts, "toAgent">;
  members: readonly MemberCandidate[];
  onFork: () => void;
}

/**
 * Write in the Thread (FR-THREAD-3): Markdown, agent (Q-64) and `@member` mentions, and entry
 * references; `@` and `/` suggest what to insert (F21, `suggestions.ts`), and Add… finds an
 * artifact or tool with the library search and inserts it at the caret (F38). One switch says
 * whom the message is to, people or the agent (F56); a message to people costs no model
 * call. It says when the agent won't answer at once, and keeps a message queued for the
 * agent's next turn while it works (T-6). Enter sends; Shift+Enter breaks.
 */
export default function Composer({ facts, members, onFork }: ComposerProps) {
  const { t } = useTranslation();
  const { threadId, overview } = useThreadContext();
  const { agentMention, projectId } = overview;
  const textArea = useRef<HTMLTextAreaElement>(null);
  const [text, setText] = useState("");
  const [caret, setCaret] = useState(0);
  const [picked, setPicked] = useState<MemberCandidate[]>([]);
  const [clientMessageId, setClientMessageId] = useState(newClientKey);
  const [toAgentChosen, setToAgentChosen] = useState(false);
  const { state: sending, submit } = useSubmission();
  const namesAgent = addressesAgent(text, agentMention);
  const everyMessage = facts.answeringPolicy === "every_message";
  const toAgent = toAgentChosen || namesAgent || everyMessage;
  const outlook = describeComposer({ ...facts, toAgent });

  const placeCaret = (next: number) => {
    requestAnimationFrame(() => {
      textArea.current?.focus();
      textArea.current?.setSelectionRange(next, next);
    });
  };
  const suggestionListId = `composer-${threadId}-suggestions`;
  const { suggestions, activeIndex, someFailed, choose, handleKey } = useComposerSuggestions({
    text,
    caret,
    projectId,
    agentMention,
    members,
    onInsert: (inserted, suggestion) => {
      setText(inserted.text);
      setCaret(inserted.caret);
      if (suggestion.kind === "member") {
        setPicked((current) => [...current, suggestion.member]);
      }
      placeCaret(inserted.caret);
    },
  });

  if (!outlook.availability.canWrite) {
    return (
      <div className="app-surface space-y-2 rounded border p-3">
        <p className="app-text text-sm">{t(`threads.composer.cannotWrite.${outlook.availability.reason}`)}</p>
        <AppButton variant="secondary" size="sm" title={t("threads.fork.explanation")} onClick={onFork}>
          <ForkIcon />
          {t("threads.fork.atLatest")}
        </AppButton>
        {outlook.agentBusy ? <TurnControls /> : null}
      </div>
    );
  }

  const send = () => {
    const message = text.trim();
    if (message === "" || sending.status === "submitting") return;
    submit(async () => {
      await postMessage(threadId, { text: message, mentions: mentionsOf(message, picked, agentMention, toAgentChosen), clientMessageId });
      setText("");
      setCaret(0);
      setPicked([]);
      setToAgentChosen(false);
      setClientMessageId(newClientKey());
    });
  };

  const onKeyDown = (event: KeyboardEvent<HTMLTextAreaElement>) => {
    if (handleKey(event)) return;
    if (event.key === "Enter" && !event.shiftKey && !event.nativeEvent.isComposing) {
      event.preventDefault();
      send();
    }
  };

  return (
    <div className="app-surface space-y-2 rounded border p-3">
      {outlook.agentBusy ? <TurnControls /> : null}
      <div className="relative">
        <ComposerSuggestionList id={suggestionListId} suggestions={suggestions} activeIndex={activeIndex} onChoose={choose} />
        <Field id={`composer-${threadId}`} labelHidden label={t("threads.composer.label")}>
          {(control) => (
            <textarea
              {...control}
              ref={textArea}
              rows={3}
              className={`${FORM_CONTROL_CLASS} resize-y`}
              aria-autocomplete="list"
              aria-controls={suggestions.length > 0 ? suggestionListId : undefined}
              aria-activedescendant={suggestions.length > 0 ? suggestionOptionId(suggestionListId, activeIndex) : undefined}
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
        {someFailed ? <p className="app-text-muted mt-1 text-xs">{t("threads.composer.suggestions.someFailed")}</p> : null}
      </div>
      {sending.status === "failed" ? <ErrorNotice error={sending.error} /> : null}
      <div className="flex flex-wrap items-center gap-2">
        <span className="app-text-muted text-xs" aria-hidden="true">{t("threads.composer.to.label")}</span>
        <SegmentedControl
          label={t("threads.composer.to.label")}
          size="small"
          selected={toAgent ? "agent" : "people"}
          onSelect={(chosen) => { setToAgentChosen(chosen === "agent"); }}
          options={[
            // The Thread's policy, or the message itself, may send it to the agent whatever is chosen.
            { key: "people", label: t("threads.composer.to.people"), disabled: everyMessage || namesAgent, title: everyMessage ? t("threads.composer.to.everyMessage") : namesAgent ? t("threads.composer.to.mentioned", { mention: agentMention }) : undefined },
            { key: "agent", label: t("threads.composer.to.agent") },
          ]}
        />
        <p className="app-text-muted min-w-0 flex-1 text-xs" aria-live="polite">
          {outlook.agentOutlook === null ? null : outlook.agentOutlook === "needsRoute" ? <ChooseAgent /> : t(`threads.composer.outlook.${outlook.agentOutlook}`)}
        </p>
        <LibraryPicker
          projectId={projectId}
          kinds={ADDABLE_KINDS}
          buttonLabel={t("threads.composer.add")}
          searchLabel={t("threads.composer.addSearch")}
          align="right"
          onPick={(item) => {
            const inserted = insertReferenceAt(text, caret, item.reference);
            setText(inserted.text);
            setCaret(inserted.caret);
            placeCaret(inserted.caret);
          }}
        />
        <AppButton variant="primary" size="sm" onClick={send} disabled={text.trim() === "" || sending.status === "submitting"}>
          <PaperAirplaneIcon className="h-4 w-4" aria-hidden="true" />
          {outlook.agentBusy && addressesAgent(text, agentMention) ? t("threads.composer.queue") : t("threads.composer.send")}
        </AppButton>
      </div>
    </div>
  );
}
