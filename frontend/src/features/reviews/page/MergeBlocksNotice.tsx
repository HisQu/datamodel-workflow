import { WorkspaceLink } from "../../../shell/workspace";
import { useTranslation } from "react-i18next";
import type { MergeBlocks, Review, ShapeViolation } from "../../../api/content/reviewDecoders";
import type { BlockGroup } from "../../../api/content/mergeBlockDecoders";
import { rebuildOnMyPc, updateFromMain } from "../../../api/threads/maintainedRebuildsApi";
import ErrorNotice from "../../../errors/ErrorNotice";
import { appPaths } from "../../../shared/routing/appPaths";
import { recordedProblemError } from "../../threads";
import { useSubmission } from "../../../shared/state/useSubmission";
import AppButton from "../../../ui/buttons/AppButton";
import StatusMessage from "../../../ui/feedback/StatusMessage";
import { useReviewTermNames } from "../conflicts/conflictTermNames";
import { checkNames } from "../state/mergeBlockReport";
import CheckFindingView from "../checks/CheckFindingView";
import { withItemNames } from "../checks/checkFindings";
import ContradictingItems from "./ContradictingItems";
import DocumentViewTerms from "./DocumentViewTerms";
import { commitItemEdits } from "../../../api/content/changeSetsApi";
import { allows, offeredActions, type DecisionAction } from "../state/decisionRules";
import { decisionComment } from "../state/mergeBlockReport";
import CheckVersionButton from "../checks/CheckVersionButton";
import { useSignedInUserId } from "../../../session/sessionContext";
import { useStatementCorrection } from "../../chatReferences";

/**
 * R-3: what blocks the merge, each reason with its fix, and baseline violations apart. What to do now, an unchecked
 * version's check included, is the decision bar's one sentence; this lists only what that sentence refers to.
 */
export default function MergeBlocksNotice({
  review,
  technical,
  onChanged,
  onOpenDecision,
}: {
  review: Review;
  technical: boolean;
  onChanged: () => void;
  /** Opens the decision bar's form for an action, as its key does. */
  onOpenDecision: (action: DecisionAction) => void;
}) {
  const { t } = useTranslation();
  const blocks = review.mergeBlocks;
  const shapes = blocks.shapeViolations;
  const labels = withItemNames(useReviewTermNames(review), review.items, [...shapes.introduced, ...shapes.preExisting]);
  const checks = checkNames(review, blocks.inconsistencyCheckIds, t);
  const uncompared = checkNames(review, shapes.uncomparedCheckIds, t);
  const maintained = blocks.maintainedItems.length > 0 || blocks.maintainedCycle.length > 0;
  const listed =
    blocks.blocked &&
    (checks.length > 0 ||
      shapes.introduced.length > 0 ||
      shapes.unlistedIntroduced > 0 ||
      maintained ||
      blocks.documentView.length > 0);
  if (!listed && shapes.preExisting.length === 0 && uncompared.length === 0) return null;
  const violations = (entries: readonly ShapeViolation[]) => (
    <ul className="space-y-2">
      {entries.map((entry, index) => (
        <li key={`${entry.checkId}:${String(index)}`}>
          <span className="font-medium">{entry.checkTitle ?? entry.checkId}</span>
          {" — "}
          <CheckFindingView finding={entry.finding} labels={labels} technical={technical} />
        </li>
      ))}
    </ul>
  );
  return (
    <StatusMessage tone={listed ? "error" : "info"} className="space-y-2 text-sm">
      {listed ? (
        <div className="space-y-2">
          <MaintainedBlocks review={review} onChanged={onChanged} />
          <DocumentViewBlocks review={review} onChanged={onChanged} />
          {checks.length > 0 ? (
            <div>
              <h3 className="font-semibold">{t("reviews.mergeBlocks.inconsistent")}</h3>
              <ul className="list-disc pl-5">
                {checks.map((name, index) => (
                  <li key={index}>{name}</li>
                ))}
              </ul>
              <ContradictingItems review={review} technical={technical} onChanged={onChanged} />
            </div>
          ) : null}
          {shapes.introduced.length > 0 || shapes.unlistedIntroduced > 0 ? (
            <div>
              <h3 className="font-semibold">{t("reviews.mergeBlocks.introduced")}</h3>
              {violations(shapes.introduced)}
              {shapes.unlistedIntroduced > 0 ? (
                <p>{t("reviews.mergeBlocks.more", { count: shapes.unlistedIntroduced })}</p>
              ) : null}
            </div>
          ) : null}
          <BlockRemedies review={review} onOpenDecision={onOpenDecision} onChanged={onChanged} />
        </div>
      ) : null}
      {uncompared.length > 0 ? <p>{t("reviews.mergeBlocks.uncompared", { checks: uncompared.join(", ") })}</p> : null}
      {shapes.preExisting.length > 0 ? (
        <details className="mt-2">
          <summary className="cursor-pointer font-medium">{t("reviews.mergeBlocks.preExisting")}</summary>
          {violations(shapes.preExisting)}
        </details>
      ) : null}
    </StatusMessage>
  );
}

/**
 * #336: what moves the listed blocks on, as module B serves it for each (`remedies`), shown where the caller may take
 * it: Send back opens the bar's form with the block report, "Check this version" checks the head again, and in a Run
 * whose step offers a talk, Talk opens it with that report. None of them merges past a block (R-3).
 */
/** The groups this notice lists; an unchecked head's check stays with the bar, which starts it (R-3). */
const LISTED_GROUPS: readonly BlockGroup[] = ["inconsistency", "shape_violations", "maintained_items", "document_view"];

function BlockRemedies({
  review,
  onOpenDecision,
  onChanged,
}: {
  review: Review;
  onOpenDecision: (action: DecisionAction) => void;
  onChanged: () => void;
}) {
  const { t, i18n } = useTranslation();
  const correction = useStatementCorrection();
  const offered = offeredActions(review, useSignedInUserId());
  const remedies = new Set(LISTED_GROUPS.flatMap((group) => review.mergeBlocks.remedies[group] ?? []));
  const sendBack = remedies.has("request_changes");
  // The talk opens on the send-back report, made only where the talk is offered.
  const report =
    sendBack && correction !== null ? decisionComment("request_changes", review, "", t, i18n.language) : "";
  return (
    <div className="flex flex-wrap items-center gap-2">
      {sendBack && offered.includes("request_changes") && allows(review, "request_changes") ? (
        <AppButton
          size="xs"
          onClick={() => {
            onOpenDecision("request_changes");
          }}
        >
          {t("reviews.decisions.actions.request_changes")}
        </AppButton>
      ) : null}
      {remedies.has("rerun_conflict_check") ? (
        <CheckVersionButton review={review} onChanged={onChanged} quiet={true} />
      ) : null}
      {correction !== null && report !== "" ? (
        <AppButton
          size="xs"
          onClick={() => {
            correction.correct(report);
          }}
        >
          {t("threads.talk.open")}
        </AppButton>
      ) : null}
    </div>
  );
}

/**
 * DV-3: terms the project's document view names that this version would no longer have in that role, so the merge
 * refuses them; shown here before anyone presses Merge (16 Dec: an import removed a class the view named, and the
 * refusal came only at the click). Where renaming and leaving out removed terms covers them all, one button makes that
 * update of the view in this change set (#283): its new head is checked again as every write's is.
 */
function DocumentViewBlocks({ review, onChanged }: { review: Review; onChanged: () => void }) {
  const { t } = useTranslation();
  const names = useReviewTermNames(review);
  const action = useSubmission();
  const blocks = review.mergeBlocks.documentView;
  if (blocks.length === 0) return null;
  const renamed = new Map(
    (review.conflictCheck?.findings ?? []).flatMap((finding) =>
      finding.term !== null && finding.renamedTo !== null ? [[finding.term, finding.renamedTo] as const] : [],
    ),
  );
  const update = allows(review, "edit") ? review.mergeBlocks.documentViewUpdate : null;
  const apply = () => {
    if (update === null) return;
    action.submit(async () => {
      await commitItemEdits(review.changeSet.changeSetId, review.head, [
        { operation: "replace", item_id: update.itemId, based_on: update.basedOn, content: update.content },
      ]);
      onChanged();
    });
  };
  return (
    <div className="space-y-1">
      <h3 className="font-semibold">{t("reviews.mergeBlocks.documentView")}</h3>
      <DocumentViewTerms blocks={blocks} names={names} renamed={renamed} />
      {update === null ? (
        <p className="app-text-muted text-xs">{t("reviews.mergeBlocks.documentViewFix")}</p>
      ) : (
        <>
          <AppButton size="xs" disabled={action.state.status === "submitting"} onClick={apply}>
            {t("reviews.mergeBlocks.documentViewUpdate")}
          </AppButton>
          <p className="app-text-muted text-xs">{t("reviews.mergeBlocks.documentViewUpdateExplained")}</p>
        </>
      )}
      {action.state.status === "failed" ? <ErrorNotice error={action.state.error} compact={true} /> : null}
    </div>
  );
}

/**
 * ADR-0044: items the change keeps up to date that would land out of date, each with its fix,
 * and the actions those fixes name: the rebuild on the caller's PC, or the update from main.
 */
function MaintainedBlocks({ review, onChanged }: { review: Review; onChanged: () => void }) {
  const { t } = useTranslation();
  const action = useSubmission();
  const blocks: MergeBlocks = review.mergeBlocks;
  const rebuild = blocks.maintainedRebuild;
  if (blocks.maintainedItems.length === 0 && blocks.maintainedCycle.length === 0) return null;
  const fixes = new Set(blocks.maintainedItems.map((block) => block.fix));
  const changeSetId = review.changeSet.changeSetId;
  const busy = action.state.status === "submitting";
  return (
    <div className="space-y-2">
      <h3 className="font-semibold">{t("reviews.mergeBlocks.maintained")}</h3>
      <ul className="list-disc pl-5">
        {blocks.maintainedItems.map((block) => (
          <li key={block.itemId}>
            {t(`reviews.mergeBlocks.maintainedFix.${block.fix}`, {
              name: block.name ?? block.itemId,
              problem: block.problem ?? "",
            })}
          </li>
        ))}
      </ul>
      {blocks.maintainedCycle.length > 0 ? (
        <p>{t("reviews.mergeBlocks.maintainedCycle", { count: blocks.maintainedCycle.length })}</p>
      ) : null}
      {rebuild?.state === "running" || rebuild?.state === "waiting_for_host" ? (
        <p>{t(`reviews.mergeBlocks.rebuildState.${rebuild.state}`)}</p>
      ) : null}
      {rebuild?.state === "failed" ? (
        rebuild.problem === null ? (
          <p>{t("reviews.mergeBlocks.rebuildState.failed")}</p>
        ) : (
          <ErrorNotice
            error={recordedProblemError(rebuild.problem)}
            compact={true}
            title={t("reviews.mergeBlocks.rebuildState.failed")}
          />
        )
      ) : null}
      <div className="flex flex-wrap items-center gap-2">
        {fixes.has("rebuild") ? (
          <AppButton
            size="xs"
            disabled={busy}
            onClick={() => {
              action.submit(async () => {
                await rebuildOnMyPc(changeSetId);
                onChanged();
              });
            }}
          >
            {t("reviews.mergeBlocks.rebuildHere")}
          </AppButton>
        ) : null}
        {fixes.has("update_from_main") ? (
          <AppButton
            size="xs"
            disabled={busy}
            onClick={() => {
              action.submit(async () => {
                await updateFromMain(changeSetId, review.head);
                onChanged();
              });
            }}
          >
            {t("reviews.mergeBlocks.updateFromMain")}
          </AppButton>
        ) : null}
        {rebuild?.threadId == null ? null : (
          <WorkspaceLink route={appPaths.thread(rebuild.threadId)} className="app-link underline">
            {t("reviews.mergeBlocks.openRebuild")}
          </WorkspaceLink>
        )}
      </div>
      {action.state.status === "failed" ? <ErrorNotice error={action.state.error} compact={true} /> : null}
    </div>
  );
}
