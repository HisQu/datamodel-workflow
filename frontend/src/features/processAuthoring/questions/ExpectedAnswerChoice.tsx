import { useId } from "react";
import { useTranslation } from "react-i18next";
import type { ExpectedResult } from "../../../api/content/questionContent";
import FieldGroup from "../../../ui/forms/FieldGroup";
import OptionLabel from "../../../ui/forms/OptionLabel";
import { ExpectedAnswer } from "../../items";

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

/** What the query must give for the question's check to pass. The exact results a question has are shown and can be
 * kept; they are not edited here. Without a query there is nothing to expect of it. */
export default function ExpectedAnswerChoice({ stored, value, hasQuery, onChange }: ExpectedAnswerChoiceProps) {
  const { t } = useTranslation();
  const name = useId();
  const exact = stored?.kind === "solutions" ? stored : null;
  const answers = exact === null ? ANSWERS : [...ANSWERS, { text: "authoring.question.keepExact", result: exact }];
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
      {exact === null ? null : <ExpectedAnswer expected={exact} />}
    </FieldGroup>
  );
}
