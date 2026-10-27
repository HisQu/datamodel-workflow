import { useCallback, useState } from "react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router";
import { listWorkflows } from "../../../../api/content/workflowsApi";
import ErrorNotice from "../../../../errors/ErrorNotice";
import { useLoad } from "../../../../shared/loading/useLoad";
import { appPaths } from "../../../../shared/routing/appPaths";
import { useSubmission } from "../../../../shared/state/useSubmission";
import { useWorkspace } from "../../../../shell/workspace";
import AppButton from "../../../../ui/buttons/AppButton";
import LoadStatus from "../../../../ui/feedback/LoadStatus";
import ChoiceCard from "../../../../ui/forms/ChoiceCard";
import Field from "../../../../ui/forms/Field";
import FieldGroup from "../../../../ui/forms/FieldGroup";
import { FORM_CONTROL_CLASS, FORM_HELP_TEXT_CLASS } from "../../../../ui/styles/formStyles";
import type { PreparationViewProps } from "../preparationView";
import { shippedWorkflowOf } from "../shippedWorkflow";
import { startAuthoring, startEdit } from "../startCommands";
import { authoringTitle, byHandPath, preparedMessage, type ItemIntent } from "./authorChoices";

/** The ways to make the item: by hand in its form, the agent in a free Thread, or a Workflow. */
const BY_HAND = "by-hand";
const WITH_THE_AGENT = "";

/**
 * Making a new item or working on one (F37; SB-10 to SB-12, SB-16): one view for "New … with
 * the agent", "Ask the agent", "Write with the agent" and Edit. It offers the item's form (by
 * hand), the agent, and the project's Workflows; which Workflows match the item's input and
 * output is the server's `prepare` (ADR-0032 D7) once it lands. The prepared message names
 * the item at its exact version; it is sent in a free Thread, or answers the Workflow's first
 * person step.
 */
export default function AuthorPreparation({ intent, requestKey, onStarted }: PreparationViewProps<ItemIntent>) {
  const { t } = useTranslation();
  const workspace = useWorkspace();
  const { projectId } = intent;
  const load = useCallback((signal: AbortSignal) => listWorkflows(projectId, null, signal), [projectId]);
  const { state: listing, reload } = useLoad(load);
  const handPath = byHandPath(intent);
  const [way, setWay] = useState(WITH_THE_AGENT);
  const [message, setMessage] = useState(() => preparedMessage(intent, t));
  const { state: submission, submit } = useSubmission();
  const starting = submission.status === "submitting" || submission.status === "succeeded";

  if (listing.status !== "loaded") return <LoadStatus state={listing} loadingLabel={t("threads.prepare.run.loadingWorkflows")} onRetry={reload} />;
  // Shipped Workflows for one job (editing, memories) start from their own actions.
  const workflows = listing.value.workflows.filter((candidate) => candidate.purpose === null);
  // An edit by hand is always a Thread of the DMW library's "Edit an item" (ADR-0031 D2), which
  // every project pins (ADR-0037 D6); a new item by hand opens its form.
  const editWorkflow = intent.kind === "edit" ? shippedWorkflowOf(listing.value.workflows, "edit_item") : null;
  const byHandOffered = intent.kind === "edit" ? editWorkflow !== null : handPath !== null;
  const workflow = workflows.find((candidate) => candidate.reference === way) ?? null;
  const byHand = way === BY_HAND && byHandOffered;

  const start = () => {
    if (byHand && intent.kind === "edit" && editWorkflow !== null) {
      const item = intent.item;
      submit(async () => {
        const thread = await startEdit({ projectId, title: authoringTitle(intent, t), workflow: editWorkflow.reference, contentVersion: listing.value.version, item, requestKey });
        onStarted(thread.threadId);
      });
      return;
    }
    if (byHand && handPath !== null) {
      workspace.open(handPath);
      return;
    }
    submit(async () => {
      const thread = await startAuthoring({
        projectId,
        title: authoringTitle(intent, t),
        workflow: workflow?.reference ?? null,
        contentVersion: listing.value.version,
        message,
        requestKey,
      });
      onStarted(thread.threadId);
    });
  };

  return (
    <div className="space-y-5">
      {intent.kind === "edit" ? (
        <p className="text-sm">
          {t("threads.prepare.author.about", { kind: t(`authoring.ask.kinds.${intent.itemKind}`) })}{" "}
          <Link to={appPaths.item(intent.item)} className="app-link" title={intent.item}>{intent.name}</Link>
        </p>
      ) : null}
      <FieldGroup legend={t("threads.prepare.author.how")} className="space-y-2" disabled={starting}>
        <ChoiceCard
          name={`${requestKey}-way`}
          checked={way === WITH_THE_AGENT}
          onChoose={() => { setWay(WITH_THE_AGENT); }}
          title={t("threads.prepare.author.agent")}
          description={t("threads.prepare.author.agentHint")}
        />
        {byHandOffered ? (
          <ChoiceCard
            name={`${requestKey}-way`}
            checked={way === BY_HAND}
            onChoose={() => { setWay(BY_HAND); }}
            title={t("threads.prepare.author.byHand")}
            description={t("threads.prepare.author.byHandHint")}
          />
        ) : null}
        {workflows.map((candidate) => (
          <ChoiceCard
            key={candidate.reference}
            name={`${requestKey}-way`}
            checked={way === candidate.reference}
            onChoose={() => { setWay(candidate.reference); }}
            title={candidate.name}
            description={candidate.description}
          />
        ))}
      </FieldGroup>
      {byHand ? null : (
        <Field label={t("threads.prepare.author.message")} hint={workflow === null ? t("threads.prepare.author.messageHint") : t("threads.prepare.author.answerHint")}>
          {(control) => (
            <textarea {...control} className={`${FORM_CONTROL_CLASS} font-mono text-xs`} rows={8} value={message} disabled={starting} onChange={(event) => { setMessage(event.target.value); }} />
          )}
        </Field>
      )}
      <p className={FORM_HELP_TEXT_CLASS}>
        {byHand && editWorkflow !== null
          ? t("threads.prepare.author.byHandThread", { workflow: editWorkflow.name })
          : byHand ? t("threads.prepare.author.byHandNote") : t("threads.prepare.run.title", { title: authoringTitle(intent, t) })}
      </p>
      {submission.status === "failed" ? <ErrorNotice error={submission.error} /> : null}
      <div className="flex justify-end">
        <AppButton variant="primary" size="sm" onClick={start} disabled={starting || (!byHand && message.trim() === "")}>
          {starting ? t("threads.prepare.starting") : byHand && editWorkflow === null ? t("threads.prepare.author.openForm") : t("threads.prepare.run.start")}
        </AppButton>
      </div>
    </div>
  );
}
