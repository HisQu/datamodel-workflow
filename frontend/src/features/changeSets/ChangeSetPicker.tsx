import { useCallback } from "react";
import { useTranslation } from "react-i18next";
import { listChangeSets } from "../../api/content/changeSetsApi";
import type { ChangeSetSummary } from "../../api/content/reviewDecoders";
import ErrorNotice from "../../errors/ErrorNotice";
import { useSession } from "../../session/sessionContext";
import { useLoad } from "../../shared/loading/useLoad";
import LoadingIndicator from "../../ui/feedback/LoadingIndicator";
import { FORM_COMPACT_CONTROL_CLASS, FORM_OPTION_ROW_CLASS, FORM_SELECT_CLASS } from "../../ui/styles/formStyles";
import type { ChangeSetChoice } from "./changeSetChoice";
import { readableChangeSetTitle } from "./changeSetTitle";

/** The user's own change sets that still take commits: open, or sent back to them. */
async function ownOpenChangeSets(projectId: string, userId: string | null, signal: AbortSignal): Promise<readonly ChangeSetSummary[]> {
  const [open, sentBack] = await Promise.all([
    listChangeSets(projectId, "open", signal),
    listChangeSets(projectId, "sent_back", signal),
  ]);
  return [...open, ...sentBack].filter((changeSet) => changeSet.openedBy === userId);
}

interface ChangeSetPickerProps {
  projectId: string;
  choice: ChangeSetChoice;
  onChange: (choice: ChangeSetChoice) => void;
  /** The title a new change set gets unless the user changes it. */
  defaultTitle: string;
}

/** Where a proposal goes: a new change set, or one of the user's open ones. */
export default function ChangeSetPicker({ projectId, choice, onChange, defaultTitle }: ChangeSetPickerProps) {
  const { t } = useTranslation();
  const { session } = useSession();
  const userId = session.status === "signedIn" ? session.session.account.userId : null;
  const load = useCallback((signal: AbortSignal) => ownOpenChangeSets(projectId, userId, signal), [projectId, userId]);
  const { state, reload } = useLoad(load);
  const own = state.status === "loaded" ? state.value : [];

  return (
    <fieldset className="space-y-2">
      <legend className="app-label text-sm">{t("ontologyViewer.proposals.target")}</legend>
      <label className={FORM_OPTION_ROW_CLASS}>
        <input
          type="radio"
          checked={choice.kind === "new"}
          onChange={() => {
            onChange({ kind: "new", title: defaultTitle });
          }}
        />
        {t("ontologyViewer.proposals.newChangeSet")}
      </label>
      {choice.kind === "new" ? (
        <input
          className={FORM_COMPACT_CONTROL_CLASS}
          aria-label={t("ontologyViewer.proposals.title")}
          value={choice.title}
          maxLength={200}
          onChange={(event) => {
            onChange({ kind: "new", title: event.target.value });
          }}
        />
      ) : null}
      <label className={FORM_OPTION_ROW_CLASS}>
        <input
          type="radio"
          checked={choice.kind === "existing"}
          disabled={own.length === 0}
          onChange={() => {
            const first = own[0];
            if (first !== undefined) {
              onChange({ kind: "existing", changeSetId: first.changeSetId });
            }
          }}
        />
        {t("ontologyViewer.proposals.existingChangeSet")}
      </label>
      {state.status === "loading" ? <LoadingIndicator label={t("common.loading")} /> : null}
      {state.status === "failed" ? <ErrorNotice error={state.error} onRetry={reload} compact={true} /> : null}
      {state.status === "loaded" && own.length === 0 ? (
        <p className="app-text-muted text-xs">{t("ontologyViewer.proposals.noOpenChangeSets")}</p>
      ) : null}
      {choice.kind === "existing" ? (
        <select
          className={FORM_SELECT_CLASS}
          aria-label={t("ontologyViewer.proposals.existingChangeSet")}
          value={choice.changeSetId}
          onChange={(event) => {
            onChange({ kind: "existing", changeSetId: event.target.value });
          }}
        >
          {own.map((changeSet) => (
            <option key={changeSet.changeSetId} value={changeSet.changeSetId}>
              {readableChangeSetTitle(changeSet.title)} ({t(`reviews.states.${changeSet.state}`)})
            </option>
          ))}
        </select>
      ) : null}
    </fieldset>
  );
}
