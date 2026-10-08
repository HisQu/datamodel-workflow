import React, { useId, useState } from "react";
import { useTranslation } from "react-i18next";
import { RdfTerm } from "../../threads/types";
import AppButton from "../ui/AppButton";
import { FORM_CONTROL_CLASS, FORM_LABEL_CLASS, FORM_SELECT_CLASS } from "../ui/formStyles";

export interface SelectDecision {
  mode: "unset" | "empty" | "rows";
  revision: string;
  variables: string[];
  rows: Array<Record<string, RdfTerm>>;
}

interface Props {
  questionId: string;
  suggestedVariables: string[];
  decision: SelectDecision;
  onChange: (value: SelectDecision) => void;
}

export function validSelectDecision(decision: SelectDecision, expectedVariables: string[] = [],
  requireReview = true): boolean {
  if ((requireReview && !decision.revision.trim()) || decision.mode === "unset") return false;
  if (decision.mode === "empty") return true;
  if (new Set(decision.variables).size !== decision.variables.length) return false;
  if (expectedVariables.length && (decision.variables.length !== expectedVariables.length ||
    !decision.variables.every(variable => expectedVariables.includes(variable)))) return false;
  return decision.variables.length > 0 && decision.rows.length > 0 &&
    decision.variables.every(variable => /^[A-Za-z_][A-Za-z0-9_]*$/.test(variable)) &&
    decision.rows.every(row => decision.variables.every(variable => {
      const term = row[variable];
      return Boolean(term?.value.trim()) && Boolean(term?.kind) && !(term.datatype && term.language);
    }));
}

export default function ReviewedSelectTable({ questionId, suggestedVariables, decision, onChange }: Props) {
  const { t } = useTranslation();
  const controlId = `${useId()}-${questionId}`;
  const [variableInput, setVariableInput] = useState(decision.variables.join(" "));
  const updateCell = (rowIndex: number, variable: string, change: Partial<RdfTerm>) => {
    const rows = decision.rows.map((row, index) => index === rowIndex ? {
      ...row, [variable]: { ...(row[variable] ?? { kind: "literal" as const, value: "" }), ...change },
    } : row);
    onChange({ ...decision, rows, revision: "" });
  };
  const addRow = () => onChange({ ...decision, mode: "rows", revision: "", rows: [...decision.rows,
    Object.fromEntries(decision.variables.map(variable => [variable, { kind: "literal", value: "" }]))] });
  const setVariables = (value: string) => {
    setVariableInput(value);
    const variables = value.split(/[\s,]+/).map(part => part.replace(/^\?/, "")).filter(Boolean);
    onChange({ ...decision, variables, rows: [], revision: "" });
  };
  return <div className="threads-select-review">
    <label className={FORM_LABEL_CLASS} htmlFor={`select-mode-${controlId}`}>{t("threads.selectOutcome")}</label>
    <select id={`select-mode-${controlId}`} className={FORM_SELECT_CLASS} value={decision.mode}
      onChange={event => onChange({ ...decision, mode: event.target.value as SelectDecision["mode"], rows: [], revision: "" })}>
      <option value="unset">{t("threads.chooseOutcome")}</option>
      <option value="empty">{t("threads.reviewedEmptyRows")}</option>
      <option value="rows">{t("threads.reviewedRows")}</option>
    </select>
    {decision.mode === "rows" && <>
      <label className={FORM_LABEL_CLASS} htmlFor={`select-vars-${controlId}`}>{t("threads.selectVariables")}</label>
      <input id={`select-vars-${controlId}`} className={FORM_CONTROL_CLASS} value={variableInput}
        placeholder={suggestedVariables.join(" ") || "person place"}
        onChange={event => setVariables(event.target.value)} />
      {decision.variables.length > 0 && <div className="threads-select-rows">
        {decision.rows.map((row, rowIndex) => <fieldset key={rowIndex} className="threads-review">
          <legend>{t("threads.selectRow", { number: rowIndex + 1 })}</legend>
          {decision.variables.map(variable => <div key={variable}>
            <label className={FORM_LABEL_CLASS} htmlFor={`select-${controlId}-${rowIndex}-${variable}`}>{variable}</label>
            <select className={FORM_SELECT_CLASS} aria-label={`${variable} ${t("threads.termKind")}`}
              value={row[variable]?.kind ?? "literal"} onChange={event => updateCell(rowIndex, variable,
                { kind: event.target.value as RdfTerm["kind"] })}>
              <option value="uri">URI</option><option value="literal">{t("threads.literal")}</option>
              <option value="bnode">{t("threads.blankNode")}</option>
            </select>
            <input id={`select-${controlId}-${rowIndex}-${variable}`} className={FORM_CONTROL_CLASS}
              value={row[variable]?.value ?? ""} onChange={event => updateCell(rowIndex, variable, { value: event.target.value })} />
            {row[variable]?.kind === "literal" && <>
              <input className={FORM_CONTROL_CLASS} aria-label={`${variable} datatype`} placeholder={t("threads.optionalDatatype")}
                value={row[variable]?.datatype ?? ""} onChange={event => updateCell(rowIndex, variable,
                  { datatype: event.target.value || null })} />
              <input className={FORM_CONTROL_CLASS} aria-label={`${variable} language`} placeholder={t("threads.optionalLanguage")}
                value={row[variable]?.language ?? ""} onChange={event => updateCell(rowIndex, variable,
                  { language: event.target.value || null })} />
            </>}
          </div>)}
          <AppButton size="sm" onClick={() => onChange({ ...decision, revision: "",
            rows: decision.rows.filter((_, index) => index !== rowIndex) })}>{t("threads.removeRow")}</AppButton>
        </fieldset>)}
      </div>}
      <AppButton size="sm" onClick={addRow} disabled={!decision.variables.length}>{t("threads.addRow")}</AppButton>
    </>}
  </div>;
}
