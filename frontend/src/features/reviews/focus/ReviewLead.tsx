import { useLayoutEffect, useRef, useState } from "react";
import { useTranslation } from "react-i18next";

import type { MarkVerdict } from "../../../api/content/curationApi";
import type { Review } from "../../../api/content/reviewDecoders";
import AppButton from "../../../ui/buttons/AppButton";
import ListCard from "../../../ui/layout/ListCard";
import { bulkMarkableRows } from "../bulk/bulkSelection";
import { useReviewTermNames } from "../conflicts/conflictTermNames";
import type { PlainTerm } from "../diff/plainTriples";
import type { OutlineRow } from "../outline/reviewOutline";
import ConflictLevelBadge from "../page/ConflictLevelBadge";
import { reviewLead } from "./leadFacts";
import MergedNow from "./MergedNow";
import { plainTermText, termFieldChanges, type FieldChange } from "./termFieldChanges";

/**
 * What a review opens on (Johannes, 14 Dec 14:20 to 14:26: "somethign that people can read and grasp quickly where
 * to look"): the proposer's own words, then the facts DMW states from the diff, the checks and the merge rule, with
 * where to look; then every changed term, before and after, one column per language, with its decision, and one
 * decision for all. What uses the terms and the checks follow it, folded unless they need the person (`FocusPane`).
 */
export default function ReviewLead({
  review,
  rows,
  headed,
  canMark,
  onMarkUnit,
  onMarkAll,
  onOpenUnit,
}: {
  review: Review;
  rows: readonly OutlineRow[];
  /** The page's header names the change set; in a Run's step, folded under its details, the lead names it. */
  headed: boolean;
  /** The change set takes marks at this head and the viewer curates some of its units. */
  canMark: boolean;
  onMarkUnit: (key: string, verdict: MarkVerdict | "cleared") => void;
  onMarkAll: (keys: readonly string[]) => void;
  onOpenUnit: (key: string) => void;
}) {
  const { t } = useTranslation();
  const names = useReviewTermNames(review);
  const [more, setMore] = useState(false);
  // "Show more" only where the description is cut: a button that reveals nothing gives the person nothing (14 Dec).
  const description = useRef<HTMLParagraphElement>(null);
  const [cut, setCut] = useState(false);
  useLayoutEffect(() => {
    const element = description.current;
    if (element === null || more) return;
    const measure = () => { setCut(element.scrollHeight > element.clientHeight + 1); };
    measure();
    const observer = typeof ResizeObserver === "undefined" ? null : new ResizeObserver(measure);
    observer?.observe(element);
    return () => { observer?.disconnect(); };
  }, [review.changeSet.description, more]);
  const lead = reviewLead(review, rows);
  const changeSet = review.changeSet;
  const markable = canMark ? bulkMarkableRows(lead.terms, review) : [];
  const curated = new Set(review.summary.callerCurates.map((item) => item.itemId));
  const usersToLook = new Set((review.conflictCheck?.findings ?? []).filter((finding) => finding.item !== null && finding.level !== "info").map((finding) => finding.item?.itemId)).size;
  const wording = lead.terms.length - lead.meaningChanged.length;
  const kind =
    lead.meaningChanged.length === 0
      ? lead.terms.length === 0 ? null : t("reviews.lead.wordingOnly", { count: lead.terms.length })
      : [t("reviews.lead.meaning", { count: lead.meaningChanged.length, names: lead.meaningChanged.map((row) => row.name).join(", ") }), wording === 0 ? null : t("reviews.lead.alsoWording", { count: wording })].filter((fact) => fact !== null).join(" ");
  const checks = lead.checks === null ? null : lead.checks.failed.length === 0 ? t("reviews.lead.checksPassed", { count: lead.checks.total }) : t("reviews.lead.checksFailed", { failed: lead.checks.failed.length, count: lead.checks.total });
  // The warnings the checks list beside "passed", so the lead says what the checks' own chip says (14 Dec image check, N1).
  const warnings = lead.checks === null || lead.checks.warnings === 0 ? null : t("reviews.lead.checkWarnings", { count: lead.checks.warnings });
  const users = lead.terms.length === 0 ? null : usersToLook === 0 ? t("reviews.lead.usersFine") : t("reviews.lead.usersToLook", { count: usersToLook });
  const merge = lead.merge === "alone" ? t("reviews.lead.mergeAlone") : lead.merge === "needs_another" ? t("reviews.lead.mergeNeedsAnother") : lead.merge === "blocked" ? t("reviews.lead.mergeBlocked") : null;
  const facts = [kind, checks, warnings, users, merge].filter((fact) => fact !== null);
  return (
    <div className="space-y-4">
      <section className="space-y-2" aria-label={t("reviews.lead.label")}>
        {headed ? null : <h3 className="app-title text-base font-semibold [overflow-wrap:anywhere]">{changeSet.title}</h3>}
        {changeSet.description === "" ? null : (
          <div className="text-sm">
            <p ref={description} className={more ? "whitespace-pre-line [overflow-wrap:anywhere]" : "line-clamp-3 whitespace-pre-line [overflow-wrap:anywhere]"}>{changeSet.description}</p>
            {more || cut ? (
              <AppButton size="xs" variant="ghost" aria-expanded={more} onClick={() => { setMore(!more); }}>
                {more ? t("reviews.lead.less") : t("reviews.lead.more")}
              </AppButton>
            ) : null}
          </div>
        )}
        {facts.length === 0 ? null : <p className="text-sm">{facts.join(" ")}</p>}
        <MergedNow review={review} />
        {/* The changed terms follow at once, so only places elsewhere get a link (14 Dec image check, N2). */}
        {lead.attention.length > 0 ? (
          <p className="text-sm">
            {t("reviews.lead.lookFirst")}{" "}
            {lead.attention.map((row, index) => (
              <span key={row.key}>
                {index === 0 ? null : ", "}
                <button type="button" className="app-link underline" onClick={() => { onOpenUnit(row.key); }}>{row.name}</button>
              </span>
            ))}
          </p>
        ) : null}
      </section>
      {lead.terms.length === 0 ? null : (
        <div>
          <ListCard
            title={t("reviews.lead.terms")}
            actions={markable.length > 1 ? <AppButton size="xs" onClick={() => { onMarkAll(markable.map((row) => row.key)); }}>{t("reviews.lead.markAll", { count: markable.length })}</AppButton> : null}
          >
            <ul className="app-divide-y">
              {lead.terms.map((row) => (
                <TermRow
                  key={row.key}
                  row={row}
                  fields={termFieldChanges(row.unit, names).fields}
                  meaningChanged={lead.meaningChanged.includes(row)}
                  canMark={canMark && row.unit.items.some((item) => curated.has(item.itemId))}
                  onMark={(verdict) => { onMarkUnit(row.key, verdict); }}
                  onOpen={() => { onOpenUnit(row.key); }}
                />
              ))}
            </ul>
          </ListCard>
        </div>
      )}
    </div>
  );
}

/** One changed term: its name, its level only where its meaning changed, and each field before and after per language. */
function TermRow({ row, fields, meaningChanged, canMark, onMark, onOpen }: { row: OutlineRow; fields: readonly FieldChange[]; meaningChanged: boolean; canMark: boolean; onMark: (verdict: MarkVerdict | "cleared") => void; onOpen: () => void }) {
  const { t } = useTranslation();
  const languages = [...new Set(fields.flatMap((field) => [...field.before, ...field.after].map(languageOf)))].sort(byLanguage);
  return (
    <li className="space-y-1 px-4 py-2 text-sm">
      <div className="flex flex-wrap items-center gap-2">
        <button type="button" className="app-link font-medium underline [overflow-wrap:anywhere]" onClick={onOpen}>{row.name}</button>
        {meaningChanged && row.level !== null ? <ConflictLevelBadge level={row.level} /> : null}
        {canMark ? (
          <span className="ml-auto flex flex-wrap gap-1">
            <AppButton size="xs" variant={row.myMark === "ok" ? "primary" : "secondary"} onClick={() => { onMark(row.myMark === "ok" ? "cleared" : "ok"); }}>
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
                    {before.length > 0 ? <del className="app-text-muted">{before.map(valueText).join(", ")}</del> : null}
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
