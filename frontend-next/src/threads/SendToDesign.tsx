import type { InternalLinkEvent } from "../ui/internalLink";
import { useRef, useState } from "react";
import { useMutation, useQuery } from "@tanstack/react-query";
import { api, requireData } from "../api/client";
import type { components } from "../api/schema.generated";
import { useAuth } from "../auth";
import AppButton from "../ui/AppButton";
import type { RecordedRun, Reference, Thread } from "./threadTypes";
import { designFeedbackAvailable } from "./designFeedback";
import type { RecordedCheckpoint } from "./designFeedback";
import ReferenceChip from "./ReferenceChip";
import { recipeChoiceKey } from "./recipeChoices";

export default function SendToDesign({ thread, recording, checkpoint, onSaved, onOpenThread, onOpenReference }: {
  thread: Thread; recording: RecordedRun; checkpoint: RecordedCheckpoint; onSaved: () => Promise<void>; onOpenThread?: (id: string) => void; onOpenReference: (reference: Reference, event?: InternalLinkEvent) => void;
}) {
  const { account } = useAuth();
  const [open, setOpen] = useState(false);
  const [reason, setReason] = useState("");
  const [chosen, setChosen] = useState("");
  const [createdThread, setCreatedThread] = useState<string>();
  const newThreadId = useRef(crypto.randomUUID());
  const command = useRef<components["schemas"]["SendToDesign"] | null>(null);
  const available = designFeedbackAvailable(thread, recording, checkpoint) && account?.id === thread.owner_id;
  const starters = useQuery({ queryKey: ["pipeline-starters", account?.id, thread.branch], enabled: available && open,
    queryFn: async ({ signal }) => requireData(await api.GET("/api/pipelines/starters", { signal })) });
  const choices = starters.data?.items.filter(item => item.source.scope === "default" && item.result_types.some(kind => ["model", "tbox", "abox", "shacl", "plan", "cqs"].includes(kind))) ?? [];
  const recipe = choices.find(item => recipeChoiceKey(item) === chosen);
  function changed() { command.current = null; newThreadId.current = crypto.randomUUID(); }
  const send = useMutation({ mutationFn: async () => {
    const origin = checkpoint.result?.reference.origin;
    if (!available || !origin || !recipe || !reason.trim()) throw new Error("Select a design pipeline and explain the requested change.");
    const body = command.current ??= {
      expected_revision: thread.revision, draft_item_id: origin.item_id, draft_revision: checkpoint.ordinal + 1,
      new_thread_id: newThreadId.current, reason: reason.trim(), recipe_id: recipe.recipe_id, recipe_source: recipe.source,
    };
    return requireData(await api.POST("/api/threads/{thread_id}/send-to-design", { params: { path: { thread_id: thread.thread_id } }, body }));
  }, onSuccess: async result => { setCreatedThread(result._id); await onSaved(); }, onError: onSaved });
  if (!available) return null;
  return <details className="thread-design-feedback" onToggle={event => setOpen(event.currentTarget.open)}><summary>Send this result to design</summary>
    <p>Open a design thread with this recorded result, its sources and your reason.</p>
    <ReferenceChip reference={checkpoint.result!.reference} onOpen={onOpenReference} />
    {recording.prepared.documents.map(source => <ReferenceChip key={source.source_id} reference={source.document} onOpen={onOpenReference} />)}
    <label>Design pipeline<select value={chosen} disabled={send.isPending || Boolean(createdThread)} onChange={event => { setChosen(event.target.value); changed(); }}>
      <option value="">Choose configured design pipeline</option>{choices.map(item => <option key={recipeChoiceKey(item)} value={recipeChoiceKey(item)}>{item.display_name}</option>)}
    </select></label>
    {recipe && <p>{recipe.source.repository} · {recipe.source.path} · {recipe.source.commit_sha}</p>}
    <label>Design feedback reason<textarea value={reason} disabled={send.isPending || Boolean(createdThread)} onChange={event => { setReason(event.target.value); changed(); }} /></label>
    <AppButton disabled={send.isPending || !recipe || !reason.trim() || Boolean(createdThread)} onClick={() => send.mutate()}>Create design thread</AppButton>
    {createdThread && <p>Created design thread {createdThread}. {onOpenThread && <AppButton onClick={() => onOpenThread(createdThread)}>Open design thread</AppButton>}</p>}
    {(starters.error || send.error) && <p role="alert">{(starters.error ?? send.error)?.message}</p>}
  </details>;
}
