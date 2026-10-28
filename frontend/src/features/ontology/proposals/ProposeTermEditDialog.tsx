import { useState } from "react";
import { useTranslation } from "react-i18next";
import type { TermDetails } from "../../../api/content/ontologyApi";
import ErrorNotice from "../../../errors/ErrorNotice";
import StatusMessage from "../../../ui/feedback/StatusMessage";
import { useSubmission } from "../../../shared/state/useSubmission";
import AppButton from "../../../ui/buttons/AppButton";
import ModalShell from "../../../ui/overlays/ModalShell";
import { FORM_COMPACT_CONTROL_CLASS } from "../../../ui/styles/formStyles";
import { orderedLabels } from "../viewer/ontologyModel";
import { compactIri } from "../viewer/types";
import ChangeSetPicker from "../../changeSets/ChangeSetPicker";
import type { ChangeSetChoice } from "../../changeSets/changeSetChoice";
import { readDraft, replacedStatement, type TermEditDraft, type TermEditRequest } from "./termEditDraft";
import { patchOfTermEdit } from "./termPatches";
import { proposeTermEdit } from "./termProposals";
import Field from "../../../ui/forms/Field";
import SourceDiff from "../../../ui/content/source/SourceDiff";

interface ProposeTermEditDialogProps {
  projectId: string;
  details: TermDetails;
  request: TermEditRequest;
  knownIris: readonly string[];
  /** The project's own modules, the only ones an edit may go into. */
  ownModules: ReadonlySet<string>;
  onClose: () => void;
  onProposed: (changeSetId: string) => void;
}

/** Propose one simple edit of a term as a triple patch in a change set, for review. */
export default function ProposeTermEditDialog({ projectId, details, request, knownIris, ownModules, onClose, onProposed }: ProposeTermEditDialogProps) {
  const { t, i18n } = useTranslation();
  const termName = orderedLabels(details.term.labels, i18n.language)[0]?.value ?? compactIri(details.term.iri);
  const replaced = replacedStatement(request);
  const [draft, setDraft] = useState<TermEditDraft>({
    text: replaced?.text ?? "",
    language: replaced?.language ?? i18n.language.split("-")[0] ?? "en",
    iri: null,
  });
  const [choice, setChoice] = useState<ChangeSetChoice>({ kind: "new", title: t(`ontologyViewer.proposals.titles.${request.kind}`, { name: termName }) });
  const submission = useSubmission();
  const [unchanged, setUnchanged] = useState(false);
  const { edit, problem, subclassIri } = readDraft(request, draft, details.term.iri, new Set(knownIris));
  const patch = problem === null ? patchOfTermEdit(details.term.iri, edit) : null;
  const languageFixed = replaced !== null;

  const submit = () => {
    submission.submit(async () => {
      const outcome = await proposeTermEdit(projectId, details, edit, choice, ownModules);
      setUnchanged(outcome.kind === "nothingToChange");
      if (outcome.kind === "proposed") onProposed(outcome.changeSetId);
    });
  };

  return (
    <ModalShell
      title={t(`ontologyViewer.proposals.titles.${request.kind}`, { name: termName })}
      subtitle={t("ontologyViewer.proposals.subtitle")}
      onClose={onClose}
      closeDisabled={submission.state.status === "submitting"}
      size="xl"
      footer={
        <div className="flex justify-end gap-2">
          <AppButton variant="secondary" size="sm" onClick={onClose}>
            {t("common.cancel")}
          </AppButton>
          <AppButton
            variant="primary"
            size="sm"
            disabled={problem !== null || submission.state.status === "submitting" || (choice.kind === "new" && choice.title.trim() === "")}
            onClick={submit}
          >
            {t("ontologyViewer.proposals.propose")}
          </AppButton>
        </div>
      }
    >
      <div className="space-y-4">
        <Field label={t(request.kind === "editDefinition" ? "ontologyViewer.proposals.definitionText" : "ontologyViewer.proposals.labelText")}>
          {(control) =>
            request.kind === "editDefinition" ? (
              <textarea
                {...control}
                className={FORM_COMPACT_CONTROL_CLASS}
                rows={4}
                value={draft.text}
                onChange={(event) => {
                  setDraft({ ...draft, text: event.target.value });
                }}
              />
            ) : (
              <input
                {...control}
                className={FORM_COMPACT_CONTROL_CLASS}
                value={draft.text}
                onChange={(event) => {
                  setDraft({ ...draft, text: event.target.value });
                }}
              />
            )
          }
        </Field>
        <Field label={t("ontologyViewer.proposals.language")} hint={t(languageFixed ? "ontologyViewer.proposals.languageKept" : "ontologyViewer.proposals.languageHint")}>
          {(control) => (
            <input
              {...control}
              className={`${FORM_COMPACT_CONTROL_CLASS} max-w-[8rem]`}
              value={draft.language}
              disabled={languageFixed}
              onChange={(event) => {
                setDraft({ ...draft, language: event.target.value });
              }}
            />
          )}
        </Field>
        {request.kind === "addSubclass" ? (
          <Field label={t("ontologyViewer.proposals.newIri")}>
            {(control) => (
              <input
                {...control}
                className={`${FORM_COMPACT_CONTROL_CLASS} font-mono`}
                value={subclassIri}
                onChange={(event) => {
                  setDraft({ ...draft, iri: event.target.value });
                }}
              />
            )}
          </Field>
        ) : null}
        {problem !== null && draft.text.trim() !== "" ? <p className="app-error-text text-sm">{t(`ontologyViewer.proposals.problems.${problem}`)}</p> : null}
        <ChangeSetPicker projectId={projectId} choice={choice} onChange={setChoice} defaultTitle={t(`ontologyViewer.proposals.titles.${request.kind}`, { name: termName })} />
        {patch !== null ? (
          <div className="space-y-1">
            <h3 className="app-subsection-title text-sm">{t("ontologyViewer.proposals.preview")}</h3>
            <SourceDiff label={t("ontologyViewer.proposals.preview")} language="turtle" original={patch.removeTurtle} modified={patch.addTurtle} />
          </div>
        ) : null}
        {submission.state.status === "failed" ? <ErrorNotice error={submission.state.error} /> : null}
        {unchanged && submission.state.status === "succeeded" ? <StatusMessage tone="info">{t("ontologyViewer.proposals.nothingToChange")}</StatusMessage> : null}
      </div>
    </ModalShell>
  );
}
