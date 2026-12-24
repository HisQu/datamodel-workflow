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
  const [variable, row] = [t("authoring.question.exact.variable"), t("authoring.question.exact.row")];
  const add = (name: string, next: exact.ExactResult) => (
    <AppButton
      variant="secondary"
      size="xs"
      onClick={() => {
        onChange(next);
      }}
    >
      {t("authoring.labelList.addValue", { name })}
    </AppButton>
  );
  const remove = (name: string, position: number, next: exact.ExactResult) => (
    <AppButton
      variant="ghost"
      size="xs"
      aria-label={t("authoring.labelList.removeValue", { name, position })}
      onClick={() => {
        onChange(next);
      }}
    >
      {t("authoring.labelList.remove")}
    </AppButton>
  );
  return (
    <div className="space-y-2">
      <p className={`${FORM_HELP_TEXT_CLASS} [overflow-wrap:anywhere]`}>{t("authoring.question.exact.hint")}</p>
      <div className="overflow-x-auto">
        <table className="w-full text-xs">
          <thead>
            <tr className="text-left align-top">
              {result.variables.map((name, column) => (
                <th key={column} scope="col" className="min-w-40 space-y-1 px-1 py-1 font-normal">
                  <input
                    className={CELL_CLASS}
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
                        aria-label={`${row} ${index + 1}, ${result.variables[column] || variable}`}
                        placeholder={t("authoring.question.exact.noValue")}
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
