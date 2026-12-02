import { useTranslation } from "react-i18next";
import type { CheckResult, QuestionAnswer } from "../../../api/content/reviewDecoders";
import Chip from "../../../ui/feedback/Chip";
import { severityCounts, statusText, statusTone } from "./checkRollup";
import CheckFindingView from "./CheckFindingView";
import { checkKindText } from "./checkKinds";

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
 * info, #236; only a violation fails a check), with how many are shown, listed and found;
 * above them, how many of the questions were checked. The one rendering of a check run, in
 * the review, in the Thread, on the Data model page and in a dataset version's release checks.
 */
export default function CheckResultList({ results }: { results: readonly CheckResult[] }) {
  const { t } = useTranslation();
  // The questions a query checked: a consolidation's row relates a question to the model's, and checks nothing.
  const questions = results.filter((result) => result.kind === QUESTION_KIND && result.consolidation === null);
  const notChecked = questions.filter((result) => result.status === "not_checked").length;
  // Questions asked over a Run's extraction, without their expected answers: answered or not, never checked (K-9).
  const answered = (answer: QuestionAnswer) => questions.filter((result) => result.answer === answer).length;
  const asked = questions.some((result) => result.answer !== null);
  return (
    <div className="space-y-1 text-sm">
      {questions.length > 0 ? (
        <p className="app-text-muted text-xs">
          {asked
            ? t("reviews.checks.questionAnswers", { count: questions.length, answered: answered("answered"), unanswered: answered("unanswered"), notRunnable: answered("not_runnable") })
            : t("reviews.checks.questionCoverage", { count: questions.length, checked: questions.length - notChecked, notChecked })}
        </p>
      ) : null}
      <ul className="space-y-1">
        {results.map((result) => {
          // Several focus nodes can break the same rule: the list groups equal findings, a warning apart from a violation.
          const findings = [...new Map(result.findings.map((finding) => [`${finding.severity ?? ""}:${finding.message}`, finding])).entries()];
          const shown = Math.min(findings.length, SHOWN_FINDINGS);
          const counts = severityCounts([result]);
          const title = shownTitle(result);
          return (
          // A readiness example and its evidence share the example's ID; kind and ID name one row.
          <li key={`${result.kind}:${result.checkId}`} className="flex flex-wrap items-start gap-2">
            <Chip tone={statusTone(result.status, counts)}>{result.answer !== null ? t(`reviews.checks.answer.${result.answer}`) : statusText(result.status, counts, t)}</Chip>
            {/* At least 14rem beside the chip, else below it: a status with its severities squeezed the text at 360 px. */}
            <span className="min-w-0 flex-1 basis-56">
              <span className="app-text-muted text-xs">{checkKindText(result.kind, t)}</span>{" "}
              {title !== null ? <span className="font-medium">{title}</span> : null}
              {title !== null ? <span className="app-text-muted block text-xs">{result.summary}</span> : result.summary}
              {result.ruleSet !== null ? (
                <span className="app-text-muted block text-xs">
                  {t("reviews.checks.ruleSet", { name: result.ruleSet.name, count: result.ruleSet.rules.length })}
                  {/* The rules' codes are for whoever reads the reasoner, under the technical details (round 6, P1). */}
                  <details>
                    <summary className="cursor-pointer">{t("reviews.curation.technical")}</summary>
                    {result.ruleSet.rules.join(", ")}
                  </details>
                </span>
              ) : null}
              {findings.length > 0 ? (
                <ul className="app-text-muted list-disc pl-5 text-xs">
                  {findings.slice(0, SHOWN_FINDINGS).map(([key, finding]) => (
                    <li key={key}><CheckFindingView finding={{ message: finding.message }} severity={finding.severity} /></li>
                  ))}
                </ul>
              ) : null}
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
