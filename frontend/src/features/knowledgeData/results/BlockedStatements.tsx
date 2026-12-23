import { useTranslation } from "react-i18next";
import { isJsonObject } from "../../../api/http/jsonDecoding";
import type { Extraction, InstanceStatement } from "../../../api/knowledgeData/knowledgeDataDecoders";
import type { UiError } from "../../../errors/uiError";
import AppButton from "../../../ui/buttons/AppButton";
import { useStatementCorrection } from "../../chatReferences";

interface BlockedStatement {
  /** The statement's words in the text, as the person finds it on the page; `null` for a problem with no statement. */
  readonly words: string | null;
  /** The checker's reason: the rule it breaks and why, in the checker's words. */
  readonly reason: string;
}

/**
 * The statements an `acceptance_blocked_by_checks` refusal names (`details.problems`,
 * `acceptance_checks.py`): each problem's result and its statement there, counting from 0, with
 * the checker's reason. A statement shows by its words in the text, since the page numbers
 * statements in reading order, not as stored; a problem about no statement shows its reason only.
 */
function blockedStatements(error: UiError, results: readonly Extraction[]): BlockedStatement[] {
  if (error.kind !== "problem" || error.problem.code !== "acceptance_blocked_by_checks") return [];
  const problems: unknown = error.problem.details["problems"];
  return (Array.isArray(problems) ? problems : []).flatMap((problem: unknown): BlockedStatement[] => {
    if (!isJsonObject(problem) || typeof problem["reason"] !== "string") return [];
    const { extraction, index } = problem;
    // The server's statement numbers count from 1 in the stored order (`bodies.py`).
    const statement =
      typeof index !== "number"
        ? undefined
        : results
            .find((result) => result.source === extraction)
            ?.instanceStatements.find((candidate) => candidate.number === index + 1);
    return [{ words: statement === undefined ? null : wordsOf(statement), reason: problem["reason"] }];
  });
}

/** What the text says for the statement, else its note, else its triples. */
function wordsOf(statement: InstanceStatement): string {
  const quotes = statement.evidence.map((evidence) => evidence.quote).filter((quote) => quote !== "");
  return quotes.length > 0 ? quotes.join(" … ") : statement.note !== "" ? statement.note : statement.triples.join(" ");
}

/**
 * Under the refusal of an acceptance its checks block: which statement fails which rule, and why (REV-05); in a Run
 * whose step offers a talk, Talk opens it with that list, so the agent corrects them (#336).
 */
export default function BlockedStatements({ error, results }: { error: UiError; results: readonly Extraction[] }) {
  const { t } = useTranslation();
  const correction = useStatementCorrection();
  const blocked = blockedStatements(error, results);
  if (blocked.length === 0) return null;
  const listed = blocked.map(
    (statement) => `- ${statement.words === null ? "" : `"${statement.words}" — `}${statement.reason}`,
  );
  return (
    <>
      <ul aria-label={t("data.curation.blockedStatements")} className="list-disc space-y-1 pl-5 text-xs">
        {blocked.map((statement, position) => (
          // The checker may give the same reason for several statements.
          <li key={`${String(position)}:${statement.reason}`} className="break-words">
            {statement.words === null ? null : (
              <>
                <q className="font-semibold">{statement.words}</q>
                {" — "}
              </>
            )}
            {statement.reason}
          </li>
        ))}
      </ul>
      {correction === null ? null : (
        <AppButton
          size="xs"
          onClick={() => {
            correction.correct(listed.join("\n"));
          }}
        >
          {t("threads.talk.open")}
        </AppButton>
      )}
    </>
  );
}
