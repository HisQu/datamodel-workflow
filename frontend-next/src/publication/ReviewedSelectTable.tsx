import { useId } from "react";
import { useUiTranslation } from "../i18n/useUiTranslation";
import type { RdfTerm } from "./types";
import AppButton from "../ui/AppButton";
import { FORM_CONTROL_CLASS, FORM_LABEL_CLASS, FORM_SELECT_CLASS } from "../ui/formStyles";

import { type SelectDecision } from "./reviewDecisions";
interface Props {
  questionId: string;
  suggestedVariables: string[];
  decision: SelectDecision;
  onChange: (value: SelectDecision) => void;
}

export default function ReviewedSelectTable({ questionId, suggestedVariables, decision, onChange }: Props) {
  const { t } = useUiTranslation();
  const controlId = `${useId()}-${questionId}`;
  const updateCell = (rowIndex: number, variable: string, change: Partial<RdfTerm>) => {
    const rows = decision.rows.map((row, index) => index === rowIndex ? {
      ...row, [variable]: { ...(row[variable] ?? { kind: "literal" as const, value: "" }), ...change },
    } : row);
    onChange({ ...decision, rows, revision: "" });
  };
  const addRow = () => onChange({ ...decision, mode: "rows", revision: "", rows: [...decision.rows,
    Object.fromEntries(decision.variables.map(variable => [variable, { kind: "literal", value: "" }]))] });
  const setVariables = (value: string) => {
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
      <input id={`select-vars-${controlId}`} className={FORM_CONTROL_CLASS} value={decision.variables.join(" ")}
        placeholder={suggestedVariables.join(" ") || "person place"}
        onChange={event => setVariables(event.target.value)} />
      {decision.variables.length > 0 && <div className="threads-select-rows">
        {decision.rows.map((row, rowIndex) => <fieldset key={rowIndex} className="app-panel space-y-3 p-3">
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
