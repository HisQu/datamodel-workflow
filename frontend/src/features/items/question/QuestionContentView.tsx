import type { ReactNode } from "react";
import { useTranslation } from "react-i18next";
import type { ExpectedResult, QuestionContent } from "../../../api/content/questionContent";
import { formatCalendarDate } from "../../../shared/formatting/dateTimes";
import ChangeRow from "../../../ui/content/ChangeRow";
import SourceDiff from "../../../ui/content/source/SourceDiff";
import SourceView from "../../../ui/content/source/SourceView";
import Chip from "../../../ui/feedback/Chip";
import { expectedCell } from "./expectedCells";
import TestExampleName from "./TestExampleName";

type Side = "before" | "after";

interface QuestionContentViewProps {
  /** The question before and after a change; one side alone is a question as it stands, with nothing marked. */
  readonly before: QuestionContent | null;
  readonly after: QuestionContent | null;
  /** Where the test example each side is asked over is read, to name it: in which project, at which version. */
  readonly projectId: string | null;
  readonly commits: Readonly<Record<Side, string | null>>;
}

/**
 * A competency question as people read it (content.md D-10): what an answer looks like, the query, what must come back
 * for its check to pass, its tags and where it came from. Of a changed question, what stayed stands once and what
 * changed as it was and as it is (IM-DATA-MODEL: "reads as the definition, before and after"). What it holds none of is
 * left out. The caller names the question; its words show here only where they changed.
 */
export default function QuestionContentView({ before, after, projectId, commits }: QuestionContentViewProps) {
  const { t, i18n } = useTranslation();
  const compared = before !== null && after !== null;
  const shown = after ?? before;
  if (shown === null) return null;
  const part = <T,>(label: string, read: (question: QuestionContent) => T | null, show: Show<T>) => (
    <Part
      label={t(label)}
      before={compared ? read(before) : null}
      after={read(shown)}
      alone={after === null ? "before" : "after"}
      changed={compared && JSON.stringify(read(before)) !== JSON.stringify(read(after))}
      show={show}
    />
  );
  const code = (query: string) => (
    <SourceView label={t("authoring.question.query")} language="plaintext" value={query} />
  );
  return (
    <dl className="space-y-3 text-sm">
      {compared && before.question !== after.question
        ? part("reviews.fold.question", (question) => question.question, { once: plain, both: lines })
        : null}
      {part("authoring.question.exampleAnswer", (question) => question.example_answer, { once: plain, both: lines })}
      {part("authoring.question.query", (question) => question.sparql, { once: code, both: lines })}
      {/* No choice of a question about the process schemas, whose checks always reason (checks.md, F72). */}
      {part("authoring.question.reasoning", (question) => (question.graph === "process" ? null : question.inference), {
        once: (inference) => t(`authoring.question.inference.${inference}`),
      })}
      {part("authoring.question.askedOf", (question) => question.graph, {
        once: (graph) => t(`authoring.question.graph.${graph}`),
      })}
      {part("authoring.question.testExample", (question) => question.test_data, {
        once: (itemId, side) =>
          projectId === null ? (
            t("authoring.question.someTestExample")
          ) : (
            <TestExampleName projectId={projectId} itemId={itemId} commit={commits[side]} />
          ),
      })}
      {part("authoring.question.expected", (question) => question.expected_result, {
        once: (expected) => <ExpectedAnswer expected={expected} />,
      })}
      {part("authoring.question.tags", (question) => some(question.tags.map((tag) => ({ key: tag, text: tag }))), {
        once: chips,
        both: entries,
      })}
      {part(
        "authoring.question.folded",
        (question) => some(question.folded.map((folded) => ({ key: folded.item_id, text: folded.question }))),
        { once: bullets, both: entries },
      )}
      {/* Its source and day; that system's own ID and columns stay in the stored file (P-F). */}
      {part("authoring.question.origin", (question) => shownOrigin(question.provenance), {
        once: (source) => {
          // The day as the export names it, in no time zone.
          const [year = 0, month = null, day = null] = source.export_date.split("-").map(Number);
          return t("authoring.question.importedFrom", {
            source: source.source_system,
            date: formatCalendarDate(year, month, day, i18n.resolvedLanguage),
          });
        },
      })}
    </dl>
  );
}

/** How one thing a question holds reads: as it stands, and where it changed, both sides together; without `both` each
 * side in a row of its own. */
interface Show<T> {
  readonly once: (value: T, side: Side) => ReactNode;
  readonly both?: (before: T | null, after: T | null, label: string) => ReactNode;
}

function Part<T>({
  label,
  before,
  after,
  alone,
  changed,
  show: { once, both },
}: {
  readonly label: string;
  readonly before: T | null;
  readonly after: T | null;
  /** Whose value `after` is where nothing is compared: a removed question's is the one before. */
  readonly alone: Side;
  readonly changed: boolean;
  readonly show: Show<T>;
}) {
  if (before === null && after === null) return null;
  return (
    <div>
      <dt className="app-subsection-title text-sm">{label}</dt>
      <dd className="[overflow-wrap:anywhere]">
        {!changed ? (
          after === null ? null : (
            once(after, alone)
          )
        ) : both !== undefined ? (
          both(before, after, label)
        ) : (
          <ul className="space-y-0.5">
            {before === null ? null : <ChangeRow kind="removed">{once(before, "before")}</ChangeRow>}
            {after === null ? null : <ChangeRow kind="added">{once(after, "after")}</ChangeRow>}
          </ul>
        )}
      </dd>
    </div>
  );
}

/** One of a list: told from the others by its key, since two may read the same. */
interface Entry {
  readonly key: string;
  readonly text: string;
}

const shownOrigin = (origin: QuestionContent["provenance"]) =>
  origin === null ? null : { source_system: origin.source_system, export_date: origin.export_date };
const some = (entries: readonly Entry[]) => (entries.length === 0 ? null : entries);
const plain = (text: string) => <p className="whitespace-pre-wrap">{text}</p>;
const lines = (before: string | null, after: string | null, label: string) => (
  <SourceDiff label={label} language="plaintext" original={before ?? ""} modified={after ?? ""} />
);
const chips = (tags: readonly Entry[]) => (
  <span className="flex flex-wrap gap-2">
    {tags.map((tag) => (
      <Chip key={tag.key}>{tag.text}</Chip>
    ))}
  </span>
);
const bullets = (questions: readonly Entry[]) => (
  <ul className="list-disc pl-5">
    {questions.map((question) => (
      <li key={question.key}>{question.text}</li>
    ))}
  </ul>
);
/** A changed list: each entry new, gone or as it was. */
const entries = (before: readonly Entry[] | null, after: readonly Entry[] | null) => {
  const was = new Set(before?.map((entry) => entry.key));
  const is = new Set(after?.map((entry) => entry.key));
  return (
    <ul className="space-y-0.5">
      {[...(before ?? []).filter((entry) => !is.has(entry.key)), ...(after ?? [])].map((entry) => (
        <ChangeRow key={entry.key} kind={!is.has(entry.key) ? "removed" : was.has(entry.key) ? "unchanged" : "added"}>
          {entry.text}
        </ChangeRow>
      ))}
    </ul>
  );
};

/** What the query must give for the question's check to pass. */
export function ExpectedAnswer({ expected }: { readonly expected: ExpectedResult }) {
  const { t } = useTranslation();
  if (expected.kind === "boolean") return t(`authoring.step.human.${expected.value ? "yes" : "no"}`);
  if (expected.kind === "at_least_one_solution") return t("authoring.question.answers.atLeastOne");
  return (
    <>
      {/* Inline, so that a change's sign stands on this line (`ChangeRow`). */}
      <span>
        {expected.rows.length === 0
          ? t("authoring.question.answers.none")
          : t("authoring.question.answers.exactly", { count: expected.rows.length })}
      </span>
      <div className="overflow-x-auto">
        <table className="app-table text-sm">
          <thead>
            <tr className="app-table-head-row text-left text-xs">
              {expected.variables.map((variable) => (
                <th key={variable} scope="col" className="app-table-head px-2 py-1 [overflow-wrap:normal]">
                  {variable}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {expected.rows.map((row, index) => (
              <tr key={index} className="app-table-row align-top">
                {row.map((stored, column) => {
                  const cell = expectedCell(stored);
                  return (
                    <td key={column} className="app-table-cell px-2 py-1" title={cell?.whole}>
                      {cell?.text ?? "—"}
                    </td>
                  );
                })}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </>
  );
}
