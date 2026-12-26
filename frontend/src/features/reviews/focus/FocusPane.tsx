import { useId, useEffect, useState, type ReactNode, type RefObject } from "react";
import { useTranslation } from "react-i18next";
import type { CandidateListing, MarkVerdict } from "../../../api/content/curationApi";
import type { Discussion } from "../../../api/content/discussionsApi";
import type { Review } from "../../../api/content/reviewDecoders";
import AppButton from "../../../ui/buttons/AppButton";
import { FORM_COMPACT_CONTROL_CLASS } from "../../../ui/styles/formStyles";
import TermAlignmentsPanel from "../alignment/TermAlignmentsPanel";
import BulkDecisions from "../bulk/BulkDecisions";
import CheckReportChip from "../checks/CheckReportChip";
import CheckResultList from "../checks/CheckResultList";
import { useReviewChecks } from "../checks/reviewChecks";
import ConflictsPanel from "../conflicts/ConflictsPanel";
import { conflictRows } from "../conflicts/conflictRows";
import ConflictRowView from "../conflicts/ConflictRowView";
import type { OutlineRow } from "../outline/reviewOutline";
import ChecksPanel from "../page/ChecksPanel";
import DecisionHistory from "../page/DecisionHistory";
import TermDiscussionsPanel from "../page/TermDiscussionsPanel";
import ExpandableSection from "../../../ui/layout/ExpandableSection";
import ItemUnit from "./ItemUnit";
import ReviewLead from "./ReviewLead";
import TermUnit from "./TermUnit";
import TurtleEditor from "./TurtleEditor";
import { useReviewTermNames } from "../conflicts/conflictTermNames";
import TextArea from "../../../ui/forms/TextArea";
import { unmarkedBecause } from "../state/callerPart";
import type { DefinitionChange } from "../../../api/content/classDefinitionDecoders";

/**
 * The unit in focus (curation-ui.md CU-1, CU-3), and the action bar every unit has: OK
 * (`o`), Needs change (`x`, with a note that becomes a comment), Comment (`c`), Next
 * unresolved (`n`). The conversation unit is the overview: it lists the changed terms
 * (`ReviewLead`, under the page's `ReviewSummary`), then the decision history, term alignments, and the conflicts and checks,
 * each folded unless it needs the person, so nothing of the M5 page is lost.
 */
export default function FocusPane({
  row,
  rows,
  review,
  candidates,
  definitions,
  discussion,
  othersHere,
  canEdit,
  canMark,
  canMarkInBulk,
  technical,
  editing,
  noteInput,
  noteRequests,
  onMark,
  onMarkUnit,
  onMarkAll,
  onOpenUnit,
  onComment,
  onFocusItem,
  onEditDone,
  onChanged,
}: {
  row: OutlineRow;
  rows: readonly OutlineRow[];
  review: Review;
  candidates: CandidateListing | null;
  /** By term IRI: the changed classes whose definition differs, before and after. */
  definitions: Readonly<Record<string, DefinitionChange>>;
  discussion: Discussion | null;
  /** The others who look at this unit now (CU-10 presence). */
  othersHere: readonly string[];
  canEdit: boolean;
  canMark: boolean;
  /** The viewer curates units of this open change set (CU-9). */
  canMarkInBulk: boolean;
  technical: boolean;
  /** The item whose Turtle is being edited, if any. */
  editing: string | null;
  noteInput: RefObject<HTMLTextAreaElement | null>;
  /** Grows each time `x` is pressed: open the note. */
  noteRequests: number;
  onMark: (verdict: MarkVerdict | "cleared", note: string) => void;
  /** A mark on another unit than the one in focus, from the overview's list. */
  onMarkUnit: (key: string, verdict: MarkVerdict | "cleared") => void;
  onMarkAll: (keys: readonly string[]) => void;
  onOpenUnit: (key: string) => void;
  onComment: () => void;
  onFocusItem: (itemId: string) => void;
  onEditDone: () => void;
  onChanged: () => void;
}) {
  const { t } = useTranslation();
  const headingId = useId();
  const termNames = useReviewTermNames(review);
  const reviewChecks = useReviewChecks(review);
  const [note, setNote] = useState<string | null>(null);
  // `x` asks for the note; open it once per request (state adjusted while rendering).
  const [answeredRequests, setAnsweredRequests] = useState(noteRequests);
  if (answeredRequests !== noteRequests) {
    setAnsweredRequests(noteRequests);
    setNote("");
  }
  useEffect(() => {
    if (note === "") {
      noteInput.current?.focus();
    }
  }, [note, noteInput]);
  const unit = row.unit;
  const id = unit.key.slice(unit.key.indexOf(":") + 1);
  const editedItem = editing === null ? undefined : review.items.find((item) => item.itemId === editing);
  return (
    <section className="space-y-4" aria-labelledby={headingId}>
      {/* The overview's own title is the change set's (`ReviewSummary`); a heading "Review overview" told nothing (14 Dec). */}
      <header className={unit.kind === "conversation" ? "sr-only" : "space-y-0.5"}>
        <p className="app-text-muted text-xs uppercase tracking-wide">
          {t(`reviews.curation.outline.groups.${row.group}`)}
        </p>
        <h3 id={headingId} className="app-title text-lg font-semibold">
          {unit.kind === "conversation" ? t("reviews.curation.outline.conversation") : row.name}
        </h3>
        {othersHere.length > 0 ? (
          <p className="app-status-text-warning text-xs">
            {t("reviews.collaboration.presence.isHere", { names: othersHere.join(", ") })}
          </p>
        ) : null}
      </header>
      {editedItem !== undefined ? (
        <TurtleEditor
          key={editedItem.itemId}
          review={review}
          item={editedItem}
          onClose={onEditDone}
          onChanged={onChanged}
        />
      ) : null}
      {unit.kind === "conversation" ? (
        <div className="space-y-4">
          <ReviewLead
            review={review}
            rows={rows}
            canMark={canMarkInBulk}
            onMarkUnit={onMarkUnit}
            onMarkAll={onMarkAll}
            onOpenUnit={onOpenUnit}
          />
          <DecisionHistory review={review} candidates={candidates} />
          <BulkDecisions review={review} candidates={candidates} canEdit={canEdit} onChanged={onChanged} />
          <TermDiscussionsPanel review={review} discussion={discussion} onChanged={onChanged} />
          <TermAlignmentsPanel key={review.head} changeSetId={review.changeSet.changeSetId} />
          {conflictsShown(review) ? (
            <Fold title={t("reviews.conflicts.title")} open={conflictsNeedMe(review)}>
              <ConflictsPanel review={review} onFocusItem={onFocusItem} onChanged={onChanged} inFold={true} />
            </Fold>
          ) : null}
          <Fold
            title={t("reviews.checks.title")}
            open={checksNeedMe(review)}
            chip={review.checks === null ? null : <CheckReportChip report={{ ...review.checks, summary: null }} />}
          >
            <ChecksPanel review={review} inFold={true} />
          </Fold>
        </div>
      ) : null}
      {unit.kind === "term" ? (
        <TermUnit
          unit={unit}
          group={row.group}
          name={row.name}
          review={review}
          candidates={candidates}
          definition={unit.term === null ? undefined : definitions[unit.term]}
          canEdit={canEdit}
          technical={technical}
          onFocusItem={onFocusItem}
          onChanged={onChanged}
        />
      ) : null}
      {unit.kind === "item"
        ? (() => {
            const item = review.items.find((entry) => entry.itemId === id);
            return item === undefined ? null : <ItemUnit item={item} review={review} edits={{ canEdit, onChanged }} />;
          })()
        : null}
      {unit.kind === "affected" ? (
        <div className="space-y-2">
          <p className="text-sm">{t("reviews.curation.affectedExplained")}</p>
          <ul className="space-y-1">
            {conflictRows((review.conflictCheck?.findings ?? []).filter((finding) => finding.item?.itemId === id)).map(
              (entry, index) => (
                <ConflictRowView
                  key={String(index)}
                  row={entry}
                  labels={termNames}
                  changedItemIds={new Set(review.items.map((item) => item.itemId))}
                  onFocusItem={onFocusItem}
                />
              ),
            )}
          </ul>
        </div>
      ) : null}
      {unit.kind === "check" ? (
        <CheckResultList
          results={[...(review.checks?.results ?? []), ...(review.checks?.processResults ?? [])].filter(
            (result) => result.checkId === id,
          )}
          split={reviewChecks.split}
          terms={reviewChecks.terms}
        />
      ) : null}
      {/* The overview's decisions are its term rows and "Mark all", and its discussion is the context column's: a bar of
          its own would only repeat them (14 Dec, "what does each element on this page cotnribute"). */}
      {unit.kind === "conversation" ? null : (
        <footer className="app-card sticky bottom-0 space-y-2 p-2" aria-label={t("reviews.curation.actionBar")}>
          <div className="flex flex-wrap items-center gap-2">
            {canMark ? (
              <>
                <AppButton
                  size="sm"
                  variant={row.myMark === "ok" ? "primary" : "secondary"}
                  aria-keyshortcuts="o"
                  onClick={() => {
                    onMark(row.myMark === "ok" ? "cleared" : "ok", "");
                  }}
                >
                  {row.myMark === "ok" ? t("reviews.curation.marks.clearOk") : t("reviews.curation.marks.ok")}
                </AppButton>
                <AppButton
                  size="sm"
                  variant={row.myMark === "needs_change" ? "primary" : "secondary"}
                  aria-keyshortcuts="x"
                  onClick={() => {
                    setNote(note === null ? "" : null);
                  }}
                >
                  {t("reviews.curation.marks.needsChange")}
                </AppButton>
              </>
            ) : (
              (() => {
                const because = unmarkedBecause(
                  review,
                  (row.unit.items.length === 0 ? review.items : row.unit.items).map((item) => item.itemId),
                );
                return because === null ? null : (
                  <span className="app-text-muted text-xs">
                    {t(
                      because === "own_change" ? "reviews.curation.marks.ownChange" : "reviews.curation.marks.notYours",
                    )}
                  </span>
                );
              })()
            )}
            <AppButton size="sm" variant="ghost" aria-keyshortcuts="c" onClick={onComment}>
              {t("reviews.curation.comment")}
            </AppButton>
          </div>
          {note !== null ? (
            <form
              className="flex flex-wrap gap-2"
              onSubmit={(event) => {
                event.preventDefault();
                onMark("needs_change", note.trim());
                setNote(null);
              }}
            >
              <TextArea
                ref={noteInput}
                className={`${FORM_COMPACT_CONTROL_CLASS} basis-full`}
                rows={1}
                singleLine
                aria-label={t("reviews.curation.marks.note")}
                placeholder={t("reviews.curation.marks.note")}
                value={note}
                maxLength={2000}
                onChange={(event) => {
                  setNote(event.target.value);
                }}
              />
              {/* What was written waits, kept, while the unit can't be marked. */}
              <AppButton size="sm" type="submit" disabled={!canMark || note.trim() === ""}>
                {t("reviews.curation.marks.sendNote")}
              </AppButton>
            </form>
          ) : null}
        </footer>
      )}
    </section>
  );
}

/** A section of the overview folded unless it needs the person (Johannes, 14 Dec 14:22). */
function Fold({
  title,
  open,
  chip = null,
  children,
}: {
  title: string;
  open: boolean;
  chip?: ReactNode;
  children: ReactNode;
}) {
  const [expanded, setExpanded] = useState(open);
  return (
    <ExpandableSection
      title={title}
      expanded={expanded}
      onToggle={() => {
        setExpanded(!expanded);
      }}
      headerActions={chip}
      headerClassName="!p-2"
      bodyClassName="!p-3"
    >
      {children}
    </ExpandableSection>
  );
}

/** The conflict check has something to show: it has not run, or it found something. */
function conflictsShown(review: Review): boolean {
  const check = review.conflictCheck;
  return check === null || check.findings.length > 0 || check.dependents.length > 0;
}

/** A conflict or a "look at it" finding, on an item or an accepted result. */
function conflictsNeedMe(review: Review): boolean {
  const check = review.conflictCheck;
  return (
    check === null ||
    check.findings.some((finding) => finding.level !== "info") ||
    check.dependents.some((dependent) => dependent.level !== "info")
  );
}

/** Checks not run, or one failing or unable to run. */
function checksNeedMe(review: Review): boolean {
  const checks = review.checks;
  return (
    checks === null ||
    [...checks.results, ...(checks.processResults ?? [])].some(
      (result) => result.status === "fail" || result.status === "cannot_run",
    )
  );
}
