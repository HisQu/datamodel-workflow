import React, { useRef, useState } from "react";
import { useMutation } from "@tanstack/react-query";
import useBackendClient from "../api/useBackendClient";
import AppButton from "../components/ui/AppButton";
import { exactCheckpoint, recipeKey, requireData, requireOwner } from "./contracts";
import type { Recording, Run, Schema } from "./contracts";
import { useRecipes } from "./useDiscussionData";
import { useActiveScope } from "./useActiveScope";

export function designFeedbackAvailable(run: Run, recording: Recording, checkpoint: Schema["RecordedCheckpointView"]): boolean {
  const reference = checkpoint.result?.reference, origin = reference?.origin;
  if (!reference || !origin) return false;
  try { if (exactCheckpoint(recording, reference).ordinal !== checkpoint.ordinal) return false; } catch { return false; }
  return (reference.kind === "extraction" || reference.kind === "verification") && origin.thread_id === run.thread_id
    && origin.attempt_id === run.prepared?.run_id && origin.attempt_id === recording.prepared.run_id
    && checkpoint.run_id === origin.attempt_id && checkpoint.step_id === origin.stage_id && reference.sha256 === origin.sha256
    && recording.prepared.scope.owner_id === run.owner_id && recording.prepared.scope.project_id === run.project_id
    && recording.prepared.documents.length > 0 && !["queued", "running"].includes(run.status);
}

export default function SendToDesign(props: { run: Run; recording: Recording; checkpoint: Schema["RecordedCheckpointView"];
  ownerId: string; onSaved: () => Promise<void>; onSelectThread: (id: string) => void; onOpenPipeline: (id: string) => void;
}) {
  if (props.ownerId !== props.run.owner_id || !designFeedbackAvailable(props.run, props.recording, props.checkpoint)) return null;
  return <DesignFeedback key={JSON.stringify([props.ownerId, props.run.thread_id, props.run.revision, props.checkpoint.result?.reference])} {...props} />;
}

function DesignFeedback({ run, checkpoint, ownerId, onSaved, onSelectThread, onOpenPipeline }: Parameters<typeof SendToDesign>[0]) {
  const client = useBackendClient();
  const active = useActiveScope();
  const recipes = useRecipes(ownerId, run.branch);
  const [reason, setReason] = useState("");
  const [chosen, setChosen] = useState("");
  const newId = useRef(crypto.randomUUID());
  const command = useRef<Schema["SendToDesign"] | undefined>(undefined);
  const choices = recipes.data?.items.filter(item => item.source.scope === "default"
    && item.result_types.some(kind => ["model", "tbox", "abox", "shacl", "plan", "cqs"].includes(kind))) ?? [];
  const recipe = choices.find(item => recipeKey(item) === chosen);
  const send = useMutation({
    mutationFn: async () => {
      const origin = checkpoint.result?.reference.origin;
      if (!active.current || !origin || !recipe || !reason.trim()) throw new Error("Choose a design recipe and enter a reason.");
      const body = command.current ??= { expected_revision: run.revision, draft_item_id: origin.item_id,
        draft_revision: checkpoint.ordinal + 1, new_thread_id: newId.current, reason: reason.trim(), recipe_id: recipe.recipe_id, recipe_source: recipe.source };
      const result = requireOwner(requireData(await client.POST("/api/threads/{thread_id}/send-to-design", {
        params: { path: { thread_id: run.thread_id } }, body,
      })), ownerId);
      if (result._id !== body.new_thread_id || result.branch !== run.branch) throw new Error("The design thread does not match this request.");
      return result;
    },
    onSuccess: result => { if (active.current) { onSelectThread(result._id); onOpenPipeline(result._id); void onSaved(); } },
    onError: () => { if (active.current) void onSaved(); },
  });
  function changed() { command.current = undefined; newId.current = crypto.randomUUID(); }
  return <details><summary>Send this result to design</summary><div className="discussion-form">
    <label className="app-label">Design recipe<select className="app-input app-select" value={chosen} disabled={send.isPending}
      onChange={event => { setChosen(event.target.value); changed(); }}><option value="">Choose recipe</option>
      {choices.map(item => <option key={recipeKey(item)} value={recipeKey(item)}>{item.display_name}</option>)}</select></label>
    <label className="app-label">Design reason<textarea className="app-input w-full" rows={2} value={reason} disabled={send.isPending}
      onChange={event => { setReason(event.target.value); changed(); }} /></label>
    <div><AppButton size="sm" disabled={!recipe || !reason.trim() || send.isPending} onClick={() => send.mutate()}>Create design thread</AppButton></div>
    {(send.error || recipes.error) && <p role="alert">{(send.error ?? recipes.error)?.message}</p>}
  </div></details>;
}
