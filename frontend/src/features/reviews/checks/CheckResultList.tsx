import { useState } from "react";
import { useTranslation } from "react-i18next";
import type { CheckResult, QuestionAnswer, ResultFinding } from "../../../api/content/reviewDecoders";
import AppButton from "../../../ui/buttons/AppButton";
import Chip from "../../../ui/feedback/Chip";
import { severityCounts, statusCounts, statusText, statusTone } from "./checkRollup";
import CheckFindingView, { type CheckedTerms } from "./CheckFindingView";
import { shownFindings, type CheckSplit } from "./checkFindings";
import { checkKindText } from "./checkKinds";
import { wordedCheckSummary } from "./checkSummary";

/** At most this many findings are listed per check; the review's diff shows where they are. */
const SHOWN_FINDINGS = 5;

const QUESTION_KIND = "competency_question";

/** A question asked over an example for the version's readiness (ADR-0045): titled as the question, counted in no question line. */
const READINESS_QUESTION_KIND = "question";

/** The stable ID a question's text starts with ("PCQ-9: ", "CQ-12a: "): it names the question in documents, never on the screen (P-F). */
const QUESTION_ID = /^[A-Z]+-\d+[a-z]?:\s+/u;

/** A result's title as people read it: a question by its sentence alone. */
function shownTitle(result: CheckResult): string | null {
  const question = result.kind === QUESTION_KIND || result.kind === READINESS_QUESTION_KIND;
  return result.title !== null && question ? result.title.replace(QUESTION_ID, "") : result.title;
}

/**
 * The results of one check run (FR-MODEL-2 to 5): each check's status, kind, what it checked
 * (a question's text, a shapes item's or test data's name, H-01), its summary, the exact rule
 * set of a reasoning check, and first findings, each with its severity (violation, warning or
 * info, #236; only a violation fails a check) and the node it concerns, with how many are shown,
 * listed and found; above them, how many of the questions were checked. The one rendering of a
 * check run, in the review, in the Thread, on the Data model page and in a dataset version's
 * release checks. In the review, `split` holds B's comparison with the base: a compared check
 * lists what the change brought and folds, counted, what was already there; `terms` links each
 * term to the Data model at the checked version.
 */
export default function CheckResultList({
  results,
  split,
  terms = null,
}: {
  results: readonly CheckResult[];
  split?: ReadonlyMap<string, CheckSplit>;
  terms?: CheckedTerms | null;
}) {
  const { t } = useTranslation();
  // The checks whose every listed finding the person opened: "5 shown · 7 listed" without a way to the other two gave
  // nothing (14 Dec image check).
  const [opened, setOpened] = useState<ReadonlySet<string>>(new Set());
  const listed = (findings: readonly ResultFinding[], limit = SHOWN_FINDINGS) =>
    findings.length === 0 ? null : (
      <ul className="app-text-muted list-disc pl-5 text-xs">
        {findings.slice(0, limit).map((finding, index) => (
          <li key={index}>
            <CheckFindingView finding={finding} severity={finding.severity} terms={terms} />
          </li>
        ))}
      </ul>
    );
  // The questions a query checked: a consolidation's row relates a question to the model's, and checks nothing.
  const questions = results.filter((result) => result.kind === QUESTION_KIND && result.consolidation === null);
  const notChecked = statusCounts(questions).not_checked;
  // Questions asked over a Run's extraction, without their expected answers: answered or not, never checked (K-9).
  const answered = (answer: QuestionAnswer) => questions.filter((result) => result.answer === answer).length;
  const asked = questions.some((result) => result.answer !== null);
  return (
    <div className="space-y-1 text-sm">
      {questions.length > 0 ? (
        <p className="app-text-muted text-xs">
          {asked
            ? t("reviews.checks.questionAnswers", {
                count: questions.length,
                answered: answered("answered"),
                unanswered: answered("unanswered"),
                notRunnable: answered("not_runnable"),
              })
            : t("reviews.checks.questionCoverage", {
                count: questions.length,
                checked: questions.length - notChecked,
                notChecked,
              })}
        </p>
      ) : null}
      <ul className="space-y-1">
        {results.map((result) => {
          // B's split only where it placed every listed finding: a listed one it could not place (a cut list) is
          // never hidden or claimed; the check then reads as the plain list (Sol r1).
          const placed = split?.get(result.checkId);
          const placedCount =
            placed === undefined ? 0 : placed.introduced.length + placed.preExisting.length + placed.upstream.length;
          const compared = placed !== undefined && placedCount === result.findings.length ? placed : undefined;
          const brought = shownFindings(compared?.introduced.map((entry) => entry.finding) ?? []);
          const already = shownFindings(compared?.preExisting.map((entry) => entry.finding) ?? []);
          const theirs = shownFindings(compared?.upstream.map((entry) => entry.finding) ?? []);
          const lines = shownFindings(result.findings);
          // A compared check lists all B listed, new and already there; the rest are only counted.
          const open = opened.has(result.checkId);
          const shown =
            compared !== undefined
              ? brought.length + already.length + theirs.length
              : open
                ? lines.length
                : Math.min(lines.length, SHOWN_FINDINGS);
          const counts = severityCounts([result]);
          const title = shownTitle(result);
          const summary = wordedCheckSummary(result, t);
          // The engine's own sentence may say more than its worded line (the warnings left to the data model): it shows
          // on hover, as a finding's raw message does (CheckFindingView). What stopped a check is needed to act on it
          // (P-B), so a stopped check's sentence sits under the technical details, as the rules' codes do for whoever
          // reads the reasoner (round 6, P1): one fold for both.
          const engineWords = summary !== result.summary && result.summary !== "" ? result.summary : undefined;
          const unsaid = result.status === "cannot_run" || summary === null ? engineWords : undefined;
          const technical = [unsaid, result.ruleSet?.rules.join(", ")].filter((part) => part !== undefined);
          return (
            // A readiness example and its evidence share the example's ID; kind and ID name one row.
            <li key={`${result.kind}:${result.checkId}`} className="flex flex-wrap items-start gap-2">
              <Chip tone={statusTone(result.status, counts)}>
                {result.answer !== null
                  ? t(`reviews.checks.answer.${result.answer}`)
                  : statusText(result.status, counts, t)}
              </Chip>
              {/* At least 14rem beside the chip, else below it: a status with its severities squeezed the text at 360 px. */}
              <span className="min-w-0 flex-1 basis-56">
                <span className="app-text-muted text-xs">{checkKindText(result.kind, t)}</span>{" "}
                {title !== null ? <span className="font-medium">{title}</span> : null}
                <span
                  title={summary === null ? undefined : engineWords}
                  className={title !== null ? "app-text-muted block text-xs" : undefined}
                >
                  {summary}
                </span>
                {result.ruleSet !== null ? (
                  <span className="app-text-muted block text-xs">
                    {t("reviews.checks.ruleSet", { name: result.ruleSet.name, count: result.ruleSet.rules.length })}
                  </span>
                ) : null}
                {technical.length > 0 ? (
                  <details className="app-text-muted text-xs">
                    <summary className="cursor-pointer">{t("reviews.curation.technical")}</summary>
                    {technical.map((part) => (
                      <p key={part}>{part}</p>
                    ))}
                  </details>
                ) : null}
                {compared !== undefined ? (
                  <>
                    {listed(brought, Infinity)}
                    {brought.length === 0 && placedCount === result.findingCount ? (
                      <span className="app-text-muted block text-xs">{t("reviews.checks.nothingNew")}</span>
                    ) : null}
                    {/* Already at the base: folded and counted apart, never read as this change's (3 Dec 12:05). */}
                    {already.length > 0 ? (
                      <details className="app-text-muted text-xs">
                        <summary className="cursor-pointer">
                          {t("reviews.checks.alreadyThere", { count: compared.preExisting.length })}
                        </summary>
                        {listed(already, Infinity)}
                      </details>
                    ) : null}
                    {/* A vocabulary this change pins brings its own faults: its owner's, folded apart, never blocking. */}
                    {theirs.length > 0 ? (
                      <details className="app-text-muted text-xs">
                        <summary className="cursor-pointer">
                          {t("reviews.checks.upstreamOwners", { count: compared.upstream.length })}
                        </summary>
                        {listed(theirs, Infinity)}
                      </details>
                    ) : null}
                  </>
                ) : (
                  <>
                    {listed(lines, open ? Infinity : SHOWN_FINDINGS)}
                    {lines.length > SHOWN_FINDINGS ? (
                      <AppButton
                        size="xs"
                        variant="ghost"
                        aria-expanded={open}
                        onClick={() => {
                          setOpened((before) => {
                            const after = new Set(before);
                            if (open) after.delete(result.checkId);
                            else after.add(result.checkId);
                            return after;
                          });
                        }}
                      >
                        {open
                          ? t("reviews.checks.showFewerFindings")
                          : t("reviews.checks.showAllFindings", { count: lines.length })}
                      </AppButton>
                    ) : null}
                  </>
                )}
                {result.findingCount > shown ? (
                  <span className="app-text-muted block text-xs">
                    {t("reviews.checks.findingCounts", {
                      shown,
                      listed: result.findings.length,
                      total: result.findingCount,
                    })}
                  </span>
                ) : null}
              </span>
            </li>
          );
        })}
      </ul>
    </div>
  );
}
