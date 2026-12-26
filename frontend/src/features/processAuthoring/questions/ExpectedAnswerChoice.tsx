import { useId, useState } from "react";
import { useTranslation } from "react-i18next";
import type { ExpectedResult } from "../../../api/content/questionContent";
import FieldGroup from "../../../ui/forms/FieldGroup";
import OptionLabel from "../../../ui/forms/OptionLabel";
import { NEW_EXACT_RESULT, type ExactResult } from "./exactResult";
import ExactResultTable from "./ExactResultTable";

const ANSWERS: readonly { readonly text: string; readonly result: ExpectedResult | null }[] = [
  { text: "authoring.question.notChecked", result: null },
  { text: "authoring.step.human.yes", result: { kind: "boolean", value: true } },
  { text: "authoring.step.human.no", result: { kind: "boolean", value: false } },
  { text: "authoring.question.answers.atLeastOne", result: { kind: "at_least_one_solution" } },
];

interface ExpectedAnswerChoiceProps {
  readonly stored: ExpectedResult | null;
  readonly value: ExpectedResult | null;
  readonly hasQuery: boolean;
  readonly onChange: (result: ExpectedResult | null) => void;
}

/** What the query must give for the question's check to pass. The exact result is as it was last edited when another
 * answer was chosen in between. Without a query there is nothing to expect of it. */
export default function ExpectedAnswerChoice({ stored, value, hasQuery, onChange }: ExpectedAnswerChoiceProps) {
  const { t } = useTranslation();
  const name = useId();
  const [exact, setExact] = useState<ExactResult>(stored?.kind === "solutions" ? stored : NEW_EXACT_RESULT);
  const answers = [...ANSWERS, { text: "authoring.question.exact.choice", result: exact }];
  return (
    <FieldGroup
      legend={t("authoring.question.expected")}
      disabled={!hasQuery}
      hint={hasQuery ? undefined : t("authoring.question.needsQuery")}
    >
      {answers.map(({ text, result }) => (
        <OptionLabel key={text}>
          <input
            type="radio"
            name={name}
            checked={JSON.stringify(result) === JSON.stringify(value)}
            onChange={() => {
              onChange(result);
            }}
          />
          <span>{t(text)}</span>
        </OptionLabel>
      ))}
      {value?.kind === "solutions" ? (
        <ExactResultTable
          result={value}
          onChange={(result) => {
            setExact(result);
            onChange(result);
          }}
        />
      ) : null}
    </FieldGroup>
  );
}
