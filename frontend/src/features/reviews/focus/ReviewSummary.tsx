import { useLayoutEffect, useRef, useState } from "react";
import { useTranslation } from "react-i18next";

import type { Review } from "../../../api/content/reviewDecoders";
import AppButton from "../../../ui/buttons/AppButton";
import type { OutlineRow } from "../outline/reviewOutline";
import { reviewLead } from "./leadFacts";
import MergedNow from "./MergedNow";

/**
 * What a review opens on, above its decision bar (Johannes, 14 Dec 14:20 to 14:26: "somethign that people can read and
 * grasp quickly where to look"): the proposer's own words, then the facts DMW states from the diff, the checks and the
 * merge rule, with where to look. The changed terms follow the bar (`ReviewLead`).
 */
export default function ReviewSummary({
  review,
  rows,
  headed,
  onOpenUnit,
}: {
  review: Review;
  rows: readonly OutlineRow[];
  /** The page's header names the change set; in a Run's step, whose details are folded below, the summary names it. */
  headed: boolean;
  onOpenUnit: (key: string) => void;
}) {
  const { t } = useTranslation();
  const [more, setMore] = useState(false);
  // "Show more" only where the description is cut: a button that reveals nothing gives the person nothing (14 Dec).
  const description = useRef<HTMLParagraphElement>(null);
  const [cut, setCut] = useState(false);
  useLayoutEffect(() => {
    const element = description.current;
    if (element === null || more) return;
    const measure = () => {
      setCut(element.scrollHeight > element.clientHeight + 1);
    };
    measure();
    const observer = typeof ResizeObserver === "undefined" ? null : new ResizeObserver(measure);
    observer?.observe(element);
    return () => {
      observer?.disconnect();
    };
  }, [review.changeSet.description, more]);
  const lead = reviewLead(review, rows);
  const changeSet = review.changeSet;
  const usersToLook = new Set(
    (review.conflictCheck?.findings ?? [])
      .filter((finding) => finding.item !== null && finding.level !== "info")
      .map((finding) => finding.item?.itemId),
  ).size;
  const wording = lead.terms.length - lead.meaningChanged.length;
  const kind =
    lead.meaningChanged.length === 0
      ? lead.terms.length === 0
        ? null
        : t("reviews.lead.wordingOnly", { count: lead.terms.length })
      : [
          t("reviews.lead.meaning", {
            count: lead.meaningChanged.length,
            names: lead.meaningChanged.map((row) => row.name).join(", "),
          }),
          wording === 0 ? null : t("reviews.lead.alsoWording", { count: wording }),
        ]
          .filter((fact) => fact !== null)
          .join(" ");
  // None of these passed or failed; each is counted in a sentence of its own.
  const unsettled = lead.checks === null ? 0 : lead.checks.couldNotRun + lead.checks.notChecked;
  const checks =
    lead.checks === null
      ? null
      : lead.checks.failed.length > 0
        ? t("reviews.lead.checksFailed", { failed: lead.checks.failed.length, count: lead.checks.total })
        : unsettled === 0
          ? t("reviews.lead.checksPassed", { count: lead.checks.total })
          : t("reviews.lead.checksPassedOf", {
              passed: lead.checks.total - unsettled,
              count: lead.checks.total,
            });
  const couldNotRun =
    lead.checks === null || lead.checks.couldNotRun === 0
      ? null
      : t("reviews.lead.checksCouldNotRun", { count: lead.checks.couldNotRun });
  const notChecked =
    lead.checks === null || lead.checks.notChecked === 0
      ? null
      : t("reviews.lead.checksNotChecked", { count: lead.checks.notChecked });
  // The warnings the checks list beside "passed", so the lead says what the checks' own chip says (14 Dec image check, N1).
  const warnings =
    lead.checks === null || lead.checks.warnings === 0
      ? null
      : t("reviews.lead.checkWarnings", { count: lead.checks.warnings });
  const users =
    lead.terms.length === 0
      ? null
      : usersToLook === 0
        ? t("reviews.lead.usersFine")
        : t("reviews.lead.usersToLook", { count: usersToLook });
  const merge =
    lead.merge === "alone"
      ? t("reviews.lead.mergeAlone")
      : lead.merge === "needs_another"
        ? t("reviews.lead.mergeNeedsAnother")
        : lead.merge === "blocked"
          ? t("reviews.lead.mergeBlocked")
          : null;
  const facts = [kind, checks, warnings, couldNotRun, notChecked, users, merge].filter((fact) => fact !== null);
  return (
    <section className="space-y-2" aria-label={t("reviews.lead.label")}>
      {headed ? null : (
        <h3 className="app-title text-base font-semibold [overflow-wrap:anywhere]">{changeSet.title}</h3>
      )}
      {changeSet.description === "" ? null : (
        <div className="text-sm">
          <p
            ref={description}
            className={
              more
                ? "whitespace-pre-line [overflow-wrap:anywhere]"
                : "line-clamp-3 whitespace-pre-line [overflow-wrap:anywhere]"
            }
          >
            {changeSet.description}
          </p>
          {more || cut ? (
            <AppButton
              size="xs"
              variant="ghost"
              aria-expanded={more}
              onClick={() => {
                setMore(!more);
              }}
            >
              {more ? t("reviews.lead.less") : t("reviews.lead.more")}
            </AppButton>
          ) : null}
        </div>
      )}
      {facts.length === 0 ? null : <p className="text-sm">{facts.join(" ")}</p>}
      <MergedNow review={review} />
      {/* The changed terms follow the decision bar, so only places elsewhere get a link (14 Dec image check, N2). */}
      {lead.attention.length > 0 ? (
        <p className="text-sm">
          {t("reviews.lead.lookFirst")}{" "}
          {lead.attention.map((row, index) => (
            <span key={row.key}>
              {index === 0 ? null : ", "}
              <button
                type="button"
                className="app-link underline"
                onClick={() => {
                  onOpenUnit(row.key);
                }}
              >
                {row.name}
              </button>
            </span>
          ))}
        </p>
      ) : null}
    </section>
  );
}
