import { useContext, useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { missingForResolution, resultOfStatement, type ModellingIssue } from "../../../api/content/workItemsApi";
import { useProjects } from "../../../projects/projectContext";
import { parseResultKey } from "../../../shared/references/threadReferences";
import { WorkspaceLink } from "../../../shell/workspace";
import Field from "../../../ui/forms/Field";
import FieldGroup from "../../../ui/forms/FieldGroup";
import TextArea from "../../../ui/forms/TextArea";
import { FORM_COMPACT_CONTROL_CLASS } from "../../../ui/styles/formStyles";
import { ItemNameContext, ItemReferenceName } from "../../items";
import { proposalPath } from "../../knowledgeData";
import { ContentVersionName } from "../../versions";

/**
 * A modelling issue's fields (J-XD1 A): the problem, where it was seen, the questions it bears on
 * and, once resolved, why and with what evidence. Without `onChange` it is the issue's view; the
 * server decides from `resolution` whether the issue is open. `resolvable`: the resolution is
 * edited only on an issue already merged, not when it is first reported.
 */
export default function IssueFields({
  issue,
  onChange,
  resolvable = false,
}: {
  issue: ModellingIssue;
  onChange?: (issue: ModellingIssue) => void;
  resolvable?: boolean;
}) {
  const { t } = useTranslation();
  const resolution = issue.resolution ?? { reason: "", evidence: [] };
  const missing = missingForResolution(issue);
  // The lines as typed, so an empty line can be started; the issue keeps the references.
  const [evidenceText, setEvidenceText] = useState(resolution.evidence.join("\n"));
  const resolve = (reason: string, evidence: readonly string[]) => {
    const { resolution: _previous, ...open } = issue;
    onChange?.(reason === "" && evidence.length === 0 ? open : { ...issue, resolution: { reason, evidence } });
  };
  return (
    <div className="space-y-3 text-sm">
      {onChange === undefined ? (
        <p className="whitespace-pre-wrap">{issue.problem}</p>
      ) : (
        <Field label={t("authoring.artifact.issue.problem")}>
          {(control) => (
            <TextArea
              {...control}
              className={FORM_COMPACT_CONTROL_CLASS}
              rows={3}
              value={issue.problem}
              onChange={(event) => {
                onChange({ ...issue, problem: event.target.value });
              }}
            />
          )}
        </Field>
      )}
      {issue.occurrences.length === 0 ? null : (
        <div>
          <h4 className="app-label">
            {t("authoring.artifact.issue.occurrences", { count: issue.occurrences.length })}
          </h4>
          <ul className="list-disc space-y-1 pl-5">
            {issue.occurrences.map((occurrence) => (
              <li key={occurrence.statement}>
                {occurrence.quote === undefined ? null : <q>{occurrence.quote}</q>}{" "}
                <ReferenceName reference={occurrence.statement} />
              </li>
            ))}
          </ul>
        </div>
      )}
      {issue.cqs.length === 0 ? null : (
        <div>
          <h4 className="app-label">{t("authoring.artifact.issue.questions")}</h4>
          <ul className="list-disc pl-5">
            {issue.cqs.map((question) => (
              <li key={question}>
                <ItemReferenceName reference={question} />
              </li>
            ))}
          </ul>
        </div>
      )}
      {onChange === undefined ? (
        issue.resolution === undefined ? null : (
          <div>
            <h4 className="app-label">{t("authoring.artifact.issue.resolution")}</h4>
            <p className="whitespace-pre-wrap">{issue.resolution.reason}</p>
            <ul className="list-disc pl-5">
              {issue.resolution.evidence.map((evidence) => (
                <li key={evidence}>
                  <ReferenceName reference={evidence} />
                </li>
              ))}
            </ul>
          </div>
        )
      ) : !resolvable ? null : (
        // min-w-0: a fieldset is as wide as its content by default, which pushed it under the panels beside the form.
        <FieldGroup legend={t("authoring.artifact.issue.resolution")} className="min-w-0 space-y-2">
          <Field
            label={t("authoring.artifact.issue.reason")}
            errors={missing.reason ? t("authoring.artifact.issue.reasonMissing") : undefined}
          >
            {(control) => (
              <TextArea
                {...control}
                className={FORM_COMPACT_CONTROL_CLASS}
                rows={2}
                value={resolution.reason}
                onChange={(event) => {
                  resolve(event.target.value, resolution.evidence);
                }}
              />
            )}
          </Field>
          <Field
            label={t("authoring.artifact.issue.evidence")}
            hint={t("authoring.artifact.issue.evidenceHint")}
            errors={missing.evidence ? t("authoring.artifact.issue.evidenceMissing") : undefined}
          >
            {(control) => (
              <TextArea
                {...control}
                className={`${FORM_COMPACT_CONTROL_CLASS} font-mono`}
                rows={2}
                value={evidenceText}
                onChange={(event) => {
                  setEvidenceText(event.target.value);
                  resolve(
                    resolution.reason,
                    event.target.value
                      .split("\n")
                      .map((line) => line.trim())
                      .filter((line) => line !== ""),
                  );
                }}
              />
            )}
          </Field>
        </FieldGroup>
      )}
    </div>
  );
}

/**
 * A reference an issue cites, readable and at its exact version: a statement or result opens its result's page (its
 * revision kept), an item version this project knows by its name, a content version this project lists by its version
 * name. Anything else, such as another project's version, stays its plain reference: it opens nowhere here.
 */
function ReferenceName({ reference }: { reference: string }) {
  const { t } = useTranslation();
  const names = useContext(ItemNameContext);
  const projectId = useProjects().selectedProjectId;
  const result = resultOfStatement(reference);
  const isResult = parseResultKey(result) !== null;
  const [itemName, setItemName] = useState<string | null | undefined>(undefined);
  useEffect(() => {
    let current = true;
    if (names !== null && !isResult)
      void names.nameOf(reference).then((name) => {
        if (current) setItemName(name);
      });
    return () => {
      current = false;
    };
  }, [names, reference, isResult]);
  if (isResult)
    return (
      <WorkspaceLink route={proposalPath(result)} className="app-link">
        {t("authoring.artifact.issue.inItsRun")}
      </WorkspaceLink>
    );
  if (names === null || typeof itemName === "string")
    return (
      <ItemReferenceName reference={reference} {...(typeof itemName === "string" ? { knownName: itemName } : {})} />
    );
  const plain = <span className="font-mono text-xs break-all">{reference}</span>;
  return itemName === null && projectId !== null ? (
    <ContentVersionName projectId={projectId} reference={reference} unlisted={plain} />
  ) : (
    plain
  );
}
