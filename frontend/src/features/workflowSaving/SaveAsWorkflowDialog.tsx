import { useCallback, useState } from "react";
import { useTranslation } from "react-i18next";
import { useNavigate } from "react-router";
import { getSaveOffer, saveAsWorkflow, type SaveCandidate } from "../../api/content/workflowSavesApi";
import { listWorkflows } from "../../api/content/workflowsApi";
import { appPaths } from "../../shared/routing/appPaths";
import ErrorNotice from "../../errors/ErrorNotice";
import { useLoad } from "../../shared/loading/useLoad";
import { useSubmission } from "../../shared/state/useSubmission";
import AppButton from "../../ui/buttons/AppButton";
import ModalShell from "../../ui/overlays/ModalShell";
import KeepAsDefaults from "./KeepAsDefaults";
import { nameOutcome, savesKnown, type NameAnswer } from "./nameOutcome";
import Chip from "../../ui/feedback/Chip";
import { stepKindText } from "../workflows/inputCards/typeWords";
import Field from "../../ui/forms/Field";
import EmptyState from "../../ui/feedback/EmptyState";
import LoadStatus from "../../ui/feedback/LoadStatus";

interface Pick {
  readonly picked: boolean;
  readonly start: "automatic" | "on_request";
  /** The inputs whose values become defaults: none until the person ticks one (PRV-198). */
  readonly keep: readonly string[];
}

/**
 * "Save as Workflow" (FR-WF-3): pick the steps and replies of this Thread's path that made
 * the better path, from those module C says the save takes; they are proposed as a Workflow
 * change set, and its review opens. A name a current Workflow holds saves as its next version,
 * or as the project's version of a library's (workflow-names WN-4): one line under the name
 * says which, as Content finds the name's Workflow, and Save waits for it, so the dialog never
 * compares names itself.
 */
export default function SaveAsWorkflowDialog({
  projectId,
  threadId,
  stepName,
  onClose,
}: {
  projectId: string;
  threadId: string;
  /** A step's name as the Run page shows it; its key while it isn't known. */
  stepName: (stepKey: string | null, step: string | null) => string;
  onClose: () => void;
}) {
  const { t } = useTranslation();
  const navigate = useNavigate();
  const load = useCallback((signal: AbortSignal) => getSaveOffer(threadId, signal), [threadId]);
  const { state, reload } = useLoad(load);
  const submission = useSubmission();
  const [name, setName] = useState("");
  // Content says what Save does with the name, before Save proposes (review of E3 round 3).
  const asked = name.trim();
  const loadAnswer = useCallback(
    (signal: AbortSignal): Promise<NameAnswer> =>
      asked === ""
        ? Promise.resolve({ name: "", held: null })
        : listWorkflows(projectId, null, signal, asked).then((listing) => ({
            name: asked,
            held: listing.workflows[0] ?? null,
          })),
    [projectId, asked],
  );
  const { state: answer, reload: askAgain } = useLoad(loadAnswer);
  const outcome = nameOutcome(name, answer);
  const [picks, setPicks] = useState<Readonly<Record<number, Pick>>>({});
  const candidates = state.status === "loaded" ? state.value.candidates : [];
  const pickOf = (candidate: SaveCandidate): Pick =>
    picks[candidate.entry] ?? { picked: true, start: candidate.defaultStart, keep: [] };
  const chosen = candidates.filter((candidate) => pickOf(candidate).picked);
  const chosenEntries = new Set<number | null>(chosen.map((candidate) => candidate.entry));
  // Who will read what goes with the proposal, only where something does.
  const keepsSome = (candidate: SaveCandidate) => candidate.given.some(({ value }) => value !== null);
  const defaults = chosen.some(keepsSome);
  const replies = chosen.some((candidate) => candidate.kind === "reply_turn");
  const published = defaults ? (replies ? "defaultsAndReplies" : "defaults") : replies ? "replies" : null;
  const savedAt = state.status === "loaded" ? state.value.savedAt : 1;

  const save = () => {
    submission.submit(async () => {
      const changeSetId = await saveAsWorkflow(threadId, {
        name: name.trim(),
        description: t("workflowSaving.description"),
        savedAt,
        steps: chosen.map((candidate) => {
          const { start, keep } = pickOf(candidate);
          return { entry: candidate.entry, key: null, start, keep };
        }),
      });
      void navigate(appPaths.review(changeSetId));
    });
  };

  return (
    <ModalShell
      title={t("workflowSaving.title")}
      subtitle={published === null ? undefined : t(`workflowSaving.published.${published}`)}
      onClose={onClose}
      size="2xl"
      footer={
        <div className="flex justify-end gap-2">
          <AppButton variant="secondary" size="sm" onClick={onClose}>
            {t("common.cancel")}
          </AppButton>
          <AppButton
            variant="primary"
            size="sm"
            disabled={!savesKnown(outcome) || chosen.length === 0 || submission.state.status === "submitting"}
            onClick={save}
          >
            {t("workflowSaving.save")}
          </AppButton>
        </div>
      }
    >
      <div className="space-y-3">
        <Field
          label={t("workflowSaving.name")}
          hint={
            outcome.kind === "continues"
              ? t(outcome.held.library === null ? "workflowSaving.nextVersion" : "workflowSaving.projectVersion", {
                  name: outcome.held.name,
                })
              : outcome.kind === "new"
                ? t("workflowSaving.newWorkflow")
                : outcome.kind === "asking"
                  ? t("workflowSaving.checkingName")
                  : undefined
          }
        >
          {(control) => (
            <input
              {...control}
              className="app-input w-full rounded border px-2 py-1"
              value={name}
              onChange={(event) => {
                setName(event.target.value);
              }}
            />
          )}
        </Field>
        {outcome.kind === "failed" ? (
          <LoadStatus
            state={answer}
            loadingLabel={t("workflowSaving.checkingName")}
            onRetry={askAgain}
            compact={true}
          />
        ) : null}
        <LoadStatus state={state} loadingLabel={t("common.loading")} onRetry={reload} />
        {state.status === "loaded" && candidates.length === 0 ? (
          <EmptyState>{t("refusals.nothing_to_save")}</EmptyState>
        ) : null}
        <ol className="space-y-1">
          {candidates.map((candidate) => {
            const pick = pickOf(candidate);
            const lost = candidate.given.filter(({ value }) => pick.picked && value === null);
            const asked = candidate.openInputs.filter(
              (input) => pick.picked && !chosenEntries.has(input.filledBy) && !pick.keep.includes(input.name),
            );
            return (
              <li
                key={candidate.entry}
                className="app-surface flex flex-wrap items-center gap-2 rounded border px-2 py-1.5 text-sm"
              >
                <input
                  type="checkbox"
                  checked={pick.picked}
                  aria-label={t("workflowSaving.pick", { number: candidate.entry })}
                  onChange={(event) => {
                    setPicks({ ...picks, [candidate.entry]: { ...pick, picked: event.target.checked } });
                  }}
                />
                <Chip>
                  {candidate.tool || candidate.kind === "human_step"
                    ? stepKindText(candidate.tool ? "tool" : "human", t)
                    : t(`workflowSaving.kinds.${candidate.kind}`)}
                </Chip>
                <span className="min-w-0 flex-1 basis-40 [overflow-wrap:anywhere]">
                  {t("threads.log.entry", { entry: candidate.entry })}{" "}
                  {candidate.kind === "reply_turn" ? candidate.preview : stepName(candidate.stepKey, candidate.step)}
                </span>
                <select
                  className="app-select rounded border px-1 py-0.5 text-xs"
                  value={pick.start}
                  aria-label={t("workflowSaving.start")}
                  onChange={(event) => {
                    setPicks({
                      ...picks,
                      [candidate.entry]: {
                        ...pick,
                        start: event.target.value === "automatic" ? "automatic" : "on_request",
                      },
                    });
                  }}
                >
                  <option value="on_request">{t("workflowSaving.starts.on_request")}</option>
                  <option value="automatic">{t("workflowSaving.starts.automatic")}</option>
                </select>
                {pick.picked && keepsSome(candidate) ? (
                  <KeepAsDefaults
                    candidate={candidate}
                    kept={pick.keep}
                    onChange={(keep) => {
                      setPicks({ ...picks, [candidate.entry]: { ...pick, keep } });
                    }}
                  />
                ) : null}
                {lost.length === 0 ? null : (
                  <p className="app-text-muted basis-full text-xs [overflow-wrap:anywhere]">
                    {t("workflowSaving.notKeepable", { inputs: lost.map(({ label }) => label).join(", ") })}
                  </p>
                )}
                {asked.length === 0 ? null : (
                  <p className="app-text-muted basis-full text-xs [overflow-wrap:anywhere]">
                    {t("workflowSaving.askedAtStart", { inputs: asked.map((input) => input.label).join(", ") })}
                  </p>
                )}
              </li>
            );
          })}
        </ol>
        {submission.state.status === "failed" ? <ErrorNotice error={submission.state.error} /> : null}
      </div>
    </ModalShell>
  );
}
