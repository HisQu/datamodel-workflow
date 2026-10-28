import { PaperAirplaneIcon } from "@heroicons/react/24/solid";
import { useRef, useState, type KeyboardEvent } from "react";
import { useTranslation } from "react-i18next";
import { newClientKey, postMessage } from "../../../api/threads/threadsApi";
import ErrorNotice from "../../../errors/ErrorNotice";
import { useSubmission } from "../../../shared/state/useSubmission";
import AppButton from "../../../ui/buttons/AppButton";
import ForkIcon from "../../../ui/icons/ForkIcon";
import { FORM_CONTROL_CLASS } from "../../../ui/styles/formStyles";
import ChooseAgent from "../hosting/ChooseAgent";
import { useThreadContext } from "../page/threadPageContext";
import { describeComposer, type ComposerFacts } from "./answeringState";
import ComposerSuggestionList from "./ComposerSuggestionList";
import { mentionsOf, toolsStillIn, type MemberCandidate, type PickedTool } from "./mentions";
import TurnControls from "./TurnControls";
import { useComposerSuggestions } from "./useComposerSuggestions";
import { insertReferenceAt } from "./suggestions";
import { LibraryPicker } from "../../search";
import type { ItemKind } from "../../../api/content/reviewDecoders";
import Field from "../../../ui/forms/Field";
import { suggestionOptionId } from "../../../ui/forms/suggestionNavigation";
import ToolRunForm from "./ToolRunForm";

/** What Add… finds: the library items `@` inserts by reference. */
const ADDABLE_KINDS: readonly ItemKind[] = ["artifact", "tool"];

interface ComposerProps {
  /** Everything about the Thread except the draft. */
  facts: ComposerFacts;
  members: readonly MemberCandidate[];
  onFork: () => void;
}

/**
 * Write in the Thread (FR-THREAD-3): Markdown, agent (Q-64) and `@member` mentions, and entry
 * references; `@` and `/` suggest what to insert (F21, `suggestions.ts`), and Add… finds an
 * artifact or tool with the library search and inserts it at the caret (F38). A tool inserted
 * either way is given to the agent, whose turn may run it, and can be run here (W2-6). Every message
 * is to the agent (OW-01): the chat is for working with it. It says when the agent won't
 * answer at once, and keeps a message queued for the agent's next turn while it works (T-6).
 * Enter sends; Shift+Enter breaks.
 */
export default function Composer({ facts, members, onFork }: ComposerProps) {
  const { t } = useTranslation();
  const { threadId, overview } = useThreadContext();
  const { agentMention, projectId } = overview;
  const textArea = useRef<HTMLTextAreaElement>(null);
  const [text, setText] = useState("");
  const [caret, setCaret] = useState(0);
  const [picked, setPicked] = useState<MemberCandidate[]>([]);
  const [pickedTools, setPickedTools] = useState<PickedTool[]>([]);
  const [runningTool, setRunningTool] = useState<string | null>(null);
  const [clientMessageId, setClientMessageId] = useState(newClientKey);
  const { state: sending, submit } = useSubmission();
  const outlook = describeComposer(facts);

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
      } else if (suggestion.kind === "tool") {
        setPickedTools((current) => [...current, { reference: suggestion.reference, name: suggestion.name }]);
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
      await postMessage(threadId, { text: message, mentions: mentionsOf(message, picked, pickedTools), clientMessageId });
      setText("");
      setCaret(0);
      setPicked([]);
      setPickedTools([]);
      setRunningTool(null);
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
      {toolsStillIn(text, pickedTools).map((tool) => (
        <div key={tool.reference} className="space-y-2">
          <AppButton variant="secondary" size="sm" aria-expanded={runningTool === tool.reference} onClick={() => { setRunningTool(runningTool === tool.reference ? null : tool.reference); }}>
            {t("threads.composer.toolRun.open", { tool: tool.name })}
          </AppButton>
          {runningTool === tool.reference ? <ToolRunForm tool={tool} canRun={!outlook.agentBusy} onRequested={() => { setRunningTool(null); }} /> : null}
        </div>
      ))}
      {sending.status === "failed" ? <ErrorNotice error={sending.error} /> : null}
      <div className="flex flex-wrap items-center gap-2">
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
            if (item.kind === "tool") setPickedTools((current) => [...current, { reference: item.reference, name: item.name }]);
            setText(inserted.text);
            setCaret(inserted.caret);
            placeCaret(inserted.caret);
          }}
        />
        <AppButton variant="primary" size="sm" onClick={send} disabled={text.trim() === "" || sending.status === "submitting"}>
          <PaperAirplaneIcon className="h-4 w-4" aria-hidden="true" />
          {outlook.agentBusy ? t("threads.composer.queue") : t("threads.composer.send")}
        </AppButton>
      </div>
    </div>
  );
}
