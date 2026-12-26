import { useCallback, useId, useMemo, useState } from "react";
import { useTranslation } from "react-i18next";
import {
  INFERENCE_MODES,
  questionItem,
  type EditedQuestion,
  type QuestionContent,
} from "../../../api/content/questionContent";
import { itemKindText } from "../../../api/content/processTermWords";
import SourceView from "../../../ui/content/source/SourceView";
import Field from "../../../ui/forms/Field";
import FieldGroup from "../../../ui/forms/FieldGroup";
import OptionLabel from "../../../ui/forms/OptionLabel";
import Section from "../../../ui/forms/Section";
import TextArea from "../../../ui/forms/TextArea";
import { FORM_COMPACT_CONTROL_CLASS, FORM_SELECT_CLASS } from "../../../ui/styles/formStyles";
import type { CommitBuilder } from "../../changeSets";
import AddToChangeSet from "../draft/AddToChangeSet";
import { itemsOfKind, type AuthoringOptions } from "../draft/authoringOptions";
import DefinitionPanel from "../draft/DefinitionPanel";
import FieldProblems from "../draft/FieldProblems";
import { itemEditAt, replacingTargetOf, type ItemTarget } from "../draft/itemEdits";
import { changeSetName } from "../draft/saveWording";
import { problemAt, useDefinitionCheck } from "../draft/useDefinitionCheck";
import { useUnsavedDraft } from "../draft/useUnsavedDraft";
import { FORM_AND_PANELS_CLASS } from "../shared/authoringStyles";
import StringValues from "../shared/StringValues";
import ExpectedAnswerChoice from "./ExpectedAnswerChoice";
import { questionDraft, questionOf } from "./questionDraft";

interface QuestionFormProps {
  readonly projectId: string;
  readonly options: AuthoringOptions;
  readonly base: { readonly reference: string; readonly itemId: string; readonly content: QuestionContent };
}

/** A competency question's next version by hand (content.md D-10): its words, its query and what must come back. */
export default function QuestionForm({ projectId, options, base }: QuestionFormProps) {
  const { t } = useTranslation();
  const [draft, setDraft] = useState(() => questionDraft(base.content));
  const { stored, edited } = draft;
  const content = useMemo(() => questionItem(questionOf(draft)), [draft]);
  const [target] = useState<ItemTarget>(() => replacingTargetOf(base));
  const { connectSaver, markSaved } = useUnsavedDraft(content);
  const check = useDefinitionCheck(projectId, content, target.itemId);
  const commits = useCallback(
    (): readonly CommitBuilder[] => [async (head) => [await itemEditAt(projectId, head, target, content)]],
    [projectId, target, content],
  );
  const change = (changed: Partial<EditedQuestion>) => {
    setDraft({ stored, edited: { ...edited, ...changed } });
  };
  const reasoningName = useId();
  const example = edited.test_data;
  const examples = itemsOfKind(options, "few_shot_example");
  return (
    <div className={FORM_AND_PANELS_CLASS}>
      <div className="space-y-4">
        <Section title={itemKindText("competency_question", t)}>
          <Field label={t("reviews.fold.question")} errors={<FieldProblems check={check} path="question" />}>
            {(control) => (
              <TextArea
                {...control}
                className={FORM_COMPACT_CONTROL_CLASS}
                rows={1}
                singleLine
                maxLength={2000}
                value={edited.question}
                onChange={(event) => {
                  change({ question: event.target.value });
                }}
              />
            )}
          </Field>
          <Field
            label={t("authoring.question.exampleAnswer")}
            errors={<FieldProblems check={check} path="example_answer" />}
          >
            {(control) => (
              <TextArea
                {...control}
                className={FORM_COMPACT_CONTROL_CLASS}
                rows={2}
                maxLength={10000}
                value={edited.example_answer ?? ""}
                onChange={(event) => {
                  change({ example_answer: event.target.value });
                }}
              />
            )}
          </Field>
          <StringValues
            title={t("authoring.question.tags")}
            values={edited.tags}
            maximum={50}
            maximumLength={100}
            onChange={(tags) => {
              change({ tags });
            }}
          />
          <FieldProblems check={check} path="tags" />
        </Section>
        <Section title={t("authoring.question.query")}>
          <SourceView
            label={t("authoring.question.query")}
            language="plaintext"
            presentation="full"
            maxHeight={320}
            value={edited.sparql ?? ""}
            onChange={(sparql) => {
              change({ sparql });
            }}
          />
          <FieldProblems check={check} path="sparql" />
          {stored.graph === null ? null : (
            <p className="text-sm">
              {t("authoring.question.askedOf")}: {t(`authoring.question.graph.${stored.graph}`)}
            </p>
          )}
          {/* No choice for a question about the process schemas, whose checks always reason (checks.md, F72). */}
          {stored.graph === "process" ? null : (
            <FieldGroup legend={t("authoring.question.reasoning")}>
              {INFERENCE_MODES.map((mode) => (
                <OptionLabel key={mode}>
                  <input
                    type="radio"
                    name={reasoningName}
                    checked={edited.inference === mode}
                    onChange={() => {
                      change({ inference: mode });
                    }}
                  />
                  <span>{t(`authoring.question.inference.${mode}`)}</span>
                </OptionLabel>
              ))}
            </FieldGroup>
          )}
          <Field label={t("authoring.question.testExample")} errors={<FieldProblems check={check} path="test_data" />}>
            {(control) => (
              <select
                {...control}
                className={FORM_SELECT_CLASS}
                value={example ?? ""}
                onChange={(event) => {
                  change({ test_data: event.target.value || null });
                }}
              >
                <option value="">{t("authoring.question.noTestExample")}</option>
                {example === null || examples.some((item) => item.itemId === example) ? null : (
                  <option value={example}>{t("authoring.question.missingTestExample")}</option>
                )}
                {examples.map((item) => (
                  <option key={item.itemId} value={item.itemId}>
                    {item.name}
                  </option>
                ))}
              </select>
            )}
          </Field>
          <ExpectedAnswerChoice
            stored={stored.expected_result}
            value={content.expected_result}
            hasQuery={content.sparql !== null}
            onChange={(expected_result) => {
              change({ expected_result });
            }}
          />
          {/* The variables' names are all that can be wrong here: the table keeps the rows to them. */}
          {problemAt(check, "expected_result") ? (
            <p className="app-error-text text-xs">{t("authoring.question.exact.names")}</p>
          ) : null}
        </Section>
      </div>
      <div className="space-y-4">
        <DefinitionPanel content={content} base={questionItem(stored)} check={check} />
        <AddToChangeSet
          ref={connectSaver}
          projectId={projectId}
          defaultTitle={t("authoring.question.editTitle", { name: changeSetName(t, content.question) })}
          commits={commits}
          blockedBy={check.status !== "checked" || check.problems.length > 0 ? t("authoring.labelList.blocked") : null}
          onSaved={markSaved}
        />
      </div>
    </div>
  );
}
