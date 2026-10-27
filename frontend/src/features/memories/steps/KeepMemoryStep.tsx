import { useTranslation } from "react-i18next";
import type { HumanStepRequestedPayload, ThreadEntry } from "../../../api/threads/liveMessages";
import { answerHumanStep, newClientKey } from "../../../api/threads/threadsApi";
import { chosenProjectPermits, useProjects } from "../../../projects/projectContext";
import { FORM_HELP_TEXT_CLASS } from "../../../ui/styles/formStyles";
import { inputText } from "../../threads/entries/humanStepResponse";
import KeepMemoryForm from "../keep/KeepMemoryForm";
import { PASSAGES_INPUT, readPassagesInput } from "../keep/passageInput";
import { notifyMemoriesChanged } from "../memoryEvents";

interface KeepMemoryStepProps {
  readonly threadId: string;
  readonly projectId: string;
  readonly entry: ThreadEntry;
  readonly payload: HumanStepRequestedPayload;
}

/**
 * "Keep a memory"'s first step (ADR-0031 D5): the keep form over the passages the step's
 * input names. Keeping answers the step; the memories service keeps it in this Thread, and
 * the project's policy decides whether it is active at once or waits for the review step.
 */
export default function KeepMemoryStep({ threadId, projectId, entry, payload }: KeepMemoryStepProps) {
  const { t } = useTranslation();
  const projects = useProjects();
  const text = inputText(payload, PASSAGES_INPUT);
  const sources = text === null ? null : readPassagesInput(text);
  // The chosen project's rights are known only for the chosen project; for another one the server decides.
  const mayShare = projects.selectedProjectId !== projectId || chosenProjectPermits(projects, "keep_project_memory");
  if (sources === null) return <p className={FORM_HELP_TEXT_CLASS}>{t("memories.step.noPassages")}</p>;
  return (
    <KeepMemoryForm
      sources={sources}
      mayShare={mayShare}
      onKeep={async (memory) => {
        await answerHumanStep(threadId, { answersEntry: entry.number, comment: null, choice: null, result: null, memory: { ...memory, sources: [...memory.sources] }, clientRequestId: newClientKey() });
        notifyMemoriesChanged();
      }}
    />
  );
}
