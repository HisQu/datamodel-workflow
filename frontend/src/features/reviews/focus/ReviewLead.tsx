import { useState } from "react";
import { useTranslation } from "react-i18next";

import type { MarkVerdict } from "../../../api/content/curationApi";
import type { Review } from "../../../api/content/reviewDecoders";
import { itemKindText } from "../../../api/content/processTermWords";
import AppButton from "../../../ui/buttons/AppButton";
import Chip from "../../../ui/feedback/Chip";
import ListCard from "../../../ui/layout/ListCard";
import { bulkMarkableRows, openAmong } from "../bulk/bulkSelection";
import { useReviewTermNames } from "../conflicts/conflictTermNames";
import type { PlainTerm } from "../diff/plainTriples";
import type { OutlineRow } from "../outline/reviewOutline";
import ConflictLevelBadge from "../page/ConflictLevelBadge";
import DefinitionDiff from "../page/DefinitionDiff";
import { allows } from "../state/decisionRules";
import { reviewLead } from "./leadFacts";
import { plainTermText, termFieldChanges, type FieldChange } from "./termFieldChanges";

interface ReviewLeadProps {
  review: Review;
  rows: readonly OutlineRow[];
  /** The change set takes marks at this head and the viewer curates some of its units. */
  canMark: boolean;
  onMarkUnit: (key: string, verdict: MarkVerdict | "cleared") => void;
  onMarkAll: (keys: readonly string[]) => void;
  onOpenUnit: (key: string) => void;
}

/**
 * What a review changes, below its decision bar (`ReviewSummary` leads above it), so it opens on what is reviewed: the
 * changed terms, then the changed items that are none. What uses the terms and the checks follow it, folded unless they
 * need the person (`FocusPane`).
 */
export default function ReviewLead(props: ReviewLeadProps) {
  const lead = reviewLead(props.review, props.rows);
  return (
    <>
      <ChangedTerms {...props} lead={lead} />
      <ChangedItems items={props.review.items} rows={lead.items} onOpenUnit={props.onOpenUnit} />
    </>
  );
}

/** Every changed term: before and after, one column per language, with its decision, and one decision for all. */
function ChangedTerms({
  review,
  lead,
  canMark,
  onMarkUnit,
  onMarkAll,
  onOpenUnit,
}: ReviewLeadProps & { lead: ReturnType<typeof reviewLead> }) {
  const { t } = useTranslation();
  const names = useReviewTermNames(review);
  // Marks are optional: no merge reads them (decisionRules.ts). They show where they do something: when asked for, with a
  // mark of yours at this head, or where an approval is due and would warn about unmarked terms (14 Dec image check, R1:
  // "what does each element on this page cotnribute to my focus and actionability?!").
  const [asked, setAsked] = useState(false);
  const due = review.openDecisions.nextStep === "approvals" && allows(review, "approve");
  const marking = canMark && (asked || due || lead.terms.some((row) => row.myMark !== null));
  const markable = marking ? bulkMarkableRows(lead.terms, review) : [];
  // Units with something open are marked with the rest after one confirmation that names their count (CU-9, 16 Dec).
  const open = openAmong(markable);
  const [confirming, setConfirming] = useState(false);
  const markAll = () => {
    setConfirming(false);
    onMarkAll(markable.map((row) => row.key));
  };
  const curated = new Set(review.summary.callerCurates.map((item) => item.itemId));
  if (lead.terms.length === 0) return null;
  const markAllLabel = t("reviews.lead.markAll", { count: markable.length });
  return (
    <ListCard
      title={t("reviews.lead.terms")}
      actions={
        canMark && !marking ? (
          <AppButton
            size="xs"
            variant="ghost"
            onClick={() => {
              setAsked(true);
            }}
          >
            {t("reviews.lead.markOneByOne")}
          </AppButton>
        ) : markable.length > 1 && !confirming ? (
          <AppButton
            size="xs"
            onClick={() => {
              if (open.length > 0) setConfirming(true);
              else markAll();
            }}
          >
            {markAllLabel}
          </AppButton>
        ) : null
      }
    >
      {/* Said once, where the marks are: no one needs them (CU-5; 16 Dec, about 200 units marked one by one). */}
      {marking ? <p className="app-text-muted px-4 pb-2 text-xs">{t("reviews.lead.marksOptional")}</p> : null}
      {confirming ? (
        <div className="flex flex-wrap items-center gap-2 px-4 pb-2 text-sm" role="group">
          <p className="basis-full">
            {t("reviews.lead.markAllConfirm", { open: open.length, total: markable.length })}
          </p>
          <AppButton size="xs" onClick={markAll}>
            {markAllLabel}
          </AppButton>
          <AppButton
            size="xs"
            variant="ghost"
            onClick={() => {
              setConfirming(false);
            }}
          >
            {t("common.cancel")}
          </AppButton>
        </div>
      ) : null}
      <ul className="app-divide-y">
        {lead.terms.map((row) => (
          <TermRow
            key={row.key}
            row={row}
            fields={termFieldChanges(row.unit, names).fields}
            meaningChanged={lead.meaningChanged.includes(row)}
            canMark={marking && row.unit.items.some((item) => curated.has(item.itemId))}
            onMark={(verdict) => {
              onMarkUnit(row.key, verdict);
            }}
            onOpen={() => {
              onOpenUnit(row.key);
            }}
          />
        ))}
      </ul>
    </ListCard>
  );
}

/** The changed items that are no terms: what each is, whether it is new, its name, which opens it, and its defaults. */
function ChangedItems({
  items,
  rows,
  onOpenUnit,
}: {
  items: Review["items"];
  rows: readonly OutlineRow[];
  onOpenUnit: (key: string) => void;
}) {
  const { t } = useTranslation();
  if (rows.length === 0) return null;
  return (
    <ListCard title={t("reviews.lead.items")}>
      <ul className="app-divide-y">
        {rows.map((row) => (
          <li key={row.key} className="flex flex-wrap items-center gap-2 px-4 py-2 text-sm">
            <Chip>{itemKindText(row.unit.items[0]?.kind ?? "", t)}</Chip>
            {row.unit.change === null ? null : <Chip>{t(`reviews.curation.changes.${row.unit.change}`)}</Chip>}
            <button
              type="button"
              className="app-link min-w-0 text-left font-medium underline [overflow-wrap:anywhere]"
              onClick={() => {
                onOpenUnit(row.key);
              }}
            >
              {row.name}
            </button>
            {items
              .filter(
                (item) => item.kind === "workflow" && row.unit.items.some((shown) => shown.itemId === item.itemId),
              )
              .map((item) => (
                <div key={item.itemId} className="basis-full empty:hidden">
                  <DefinitionDiff item={item} defaultsOnly />
                </div>
              ))}
          </li>
        ))}
      </ul>
    </ListCard>
  );
}

/** One changed term: its name, its level only where its meaning changed, and each field before and after per language. */
function TermRow({
  row,
  fields,
  meaningChanged,
  canMark,
  onMark,
  onOpen,
}: {
  row: OutlineRow;
  fields: readonly FieldChange[];
  meaningChanged: boolean;
  canMark: boolean;
  onMark: (verdict: MarkVerdict | "cleared") => void;
  onOpen: () => void;
}) {
  const { t } = useTranslation();
  const languages = [...new Set(fields.flatMap((field) => [...field.before, ...field.after].map(languageOf)))].sort(
    byLanguage,
  );
  return (
    <li className="space-y-1 px-4 py-2 text-sm">
      <div className="flex flex-wrap items-center gap-2">
        <button type="button" className="app-link font-medium underline [overflow-wrap:anywhere]" onClick={onOpen}>
          {row.name}
        </button>
        {meaningChanged && row.level !== null ? <ConflictLevelBadge level={row.level} /> : null}
        {canMark ? (
          <span className="ml-auto flex flex-wrap gap-1">
            <AppButton
              size="xs"
              variant={row.myMark === "ok" ? "primary" : "secondary"}
              onClick={() => {
                onMark(row.myMark === "ok" ? "cleared" : "ok");
              }}
            >
              {row.myMark === "ok" ? t("reviews.curation.marks.clearOk") : t("reviews.curation.marks.ok")}
            </AppButton>
            {/* A needed change is written where the term is open, with its note and its Turtle (CU-3). */}
            <AppButton size="xs" variant={row.myMark === "needs_change" ? "primary" : "ghost"} onClick={onOpen}>
              {t("reviews.curation.marks.needsChange")}
            </AppButton>
          </span>
        ) : null}
      </div>
      <div className="grid gap-2 pane-md:grid-cols-2">
        {languages.map((language) => (
          <dl key={language ?? ""} className="space-y-1">
            {fields.map((field) => {
              const before = field.before.filter((term) => languageOf(term) === language);
              const after = field.after.filter((term) => languageOf(term) === language);
              return before.length === 0 && after.length === 0 ? null : (
                <div key={field.predicate}>
                  <dt className="app-text-muted text-xs" title={field.predicate}>
                    {field.predicateKey === null ? field.predicateName : t(`reviews.predicates.${field.predicateKey}`)}
                    {language === null ? null : ` · ${language}`}
                  </dt>
                  <dd className="[overflow-wrap:anywhere]">
                    {before.length > 0 ? (
                      <del className="app-text-muted">{before.map(valueText).join(", ")}</del>
                    ) : null}
                    {before.length > 0 && after.length > 0 ? " → " : null}
                    {after.length > 0 ? <ins className="no-underline">{after.map(valueText).join(", ")}</ins> : null}
                  </dd>
                </div>
              );
            })}
          </dl>
        ))}
      </div>
    </li>
  );
}

function languageOf(term: PlainTerm): string | null {
  return term.kind === "text" ? term.language : null;
}

/** A value without the language its column already names. */
function valueText(term: PlainTerm): string {
  return term.kind === "text" ? term.text : plainTermText(term);
}

/** English first, then the others alphabetically, values without a language last. */
function byLanguage(left: string | null, right: string | null): number {
  const rank = (language: string | null) => (language === null ? 2 : language === "en" ? 0 : 1);
  return rank(left) - rank(right) || (left ?? "").localeCompare(right ?? "");
}
