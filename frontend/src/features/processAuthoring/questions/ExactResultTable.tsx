import { useState } from "react";
import { useTranslation } from "react-i18next";
import AppButton from "../../../ui/buttons/AppButton";
import EmptyState from "../../../ui/feedback/EmptyState";
import TextArea from "../../../ui/forms/TextArea";
import { FORM_COMPACT_CONTROL_CLASS, FORM_HELP_TEXT_CLASS } from "../../../ui/styles/formStyles";
import { expectedCell } from "../../items";
import * as exact from "./exactResult";

const CELL_CLASS = `${FORM_COMPACT_CONTROL_CLASS} font-mono [overflow-wrap:anywhere]`;

interface ExactResultTableProps {
  readonly result: exact.ExactResult;
  readonly onChange: (result: exact.ExactResult) => void;
}

/**
 * The exact result a query must give, row by row: a column per variable, a cell per value. A cell is typed as the
 * query's check reads it, an RDF term, and shows beneath how the question's page will name it.
 */
export default function ExactResultTable({ result, onChange }: ExactResultTableProps) {
  const { t } = useTranslation();
  const [widened, setWidened] = useState(false);
  const [variable, row] = [t("authoring.question.exact.variable"), t("authoring.question.exact.row")];
  // A variable without a name of its own yet goes by its place, so no two cells of a row are called the same.
  const called = (name: string, column: number) =>
    name.trim() === "" || result.variables.filter((other) => other.trim() === name.trim()).length > 1
      ? `${variable} ${column + 1}`
      : name;
  const button = (label: string, next: exact.ExactResult, named?: string) => (
    <AppButton
      variant={named === undefined ? "secondary" : "ghost"}
      size="xs"
      aria-label={named}
      onClick={() => {
        setWidened(next.variables.length > result.variables.length);
        onChange(next);
      }}
    >
      {label}
    </AppButton>
  );
  const add = (name: string, next: exact.ExactResult) => button(t("authoring.labelList.addValue", { name }), next);
  const remove = (name: string, position: number, next: exact.ExactResult) =>
    button(t("authoring.labelList.remove"), next, t("authoring.labelList.removeValue", { name, position }));
  return (
    <div className="space-y-2">
      <p className={`${FORM_HELP_TEXT_CLASS} [overflow-wrap:anywhere]`}>{t("authoring.question.exact.hint")}</p>
      <div className="overflow-x-auto">
        <table className="w-full text-xs">
          <caption className="sr-only">{t("authoring.question.exact.choice")}</caption>
          <thead>
            <tr className="text-left align-top">
              {result.variables.map((name, column) => (
                <th key={column} scope="col" className="min-w-40 space-y-1 px-1 py-1 font-normal">
                  <input
                    className={CELL_CLASS}
                    // A new variable may lie outside a narrow screen: its field comes into view with the focus.
                    autoFocus={widened && column === result.variables.length - 1}
                    aria-label={`${variable} ${column + 1}`}
                    placeholder={variable}
                    value={name}
                    onChange={(event) => {
                      onChange(exact.withVariable(result, column, event.target.value));
                    }}
                  />
                  {result.variables.length === 1
                    ? null
                    : remove(variable, column + 1, exact.withoutVariable(result, column))}
                </th>
              ))}
              <th>
                <span className="sr-only">{t("authoring.artifact.rowActions")}</span>
              </th>
            </tr>
          </thead>
          <tbody>
            {result.rows.map((cells, index) => (
              <tr key={index} className="align-top">
                {cells.map((cell, column) => {
                  const read = expectedCell(cell);
                  return (
                    <td key={column} className="px-1 py-0.5">
                      <TextArea
                        className={CELL_CLASS}
                        rows={1}
                        singleLine
                        aria-label={`${row} ${index + 1}, ${called(result.variables[column] ?? "", column)}`}
                        placeholder={cell === null ? t("authoring.question.exact.noValue") : undefined}
                        value={cell ?? ""}
                        onChange={(event) => {
                          onChange(exact.withCell(result, index, column, event.target.value));
                        }}
                      />
                      <p className={read?.isTerm === false ? "app-status-text-warning" : "app-text-muted"}>
                        {read?.isTerm === false ? t("authoring.question.exact.unread") : read?.text}
                      </p>
                    </td>
                  );
                })}
                <td className="px-1 py-0.5">{remove(row, index + 1, exact.withoutRow(result, index))}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {result.rows.length === 0 ? <EmptyState>{t("authoring.question.answers.none")}</EmptyState> : null}
      <div className="flex flex-wrap gap-2">
        {add(row, exact.withNewRow(result))}
        {add(variable, exact.withNewVariable(result))}
      </div>
    </div>
  );
}
