import { useCallback, useState } from "react";
import { useTranslation } from "react-i18next";
import {
  CHANGE_SET_TITLE_MAX_LENGTH,
  fitChangeSetTitle,
  listChangeSets,
  readChangeSet,
} from "../../api/content/changeSetsApi";
import type { ChangeSetSummary } from "../../api/content/reviewDecoders";
import { isAllowed } from "../../api/access/decisions";
import { toUiError } from "../../errors/uiError";
import { servedProjectDecision, useProjects } from "../../projects/projectContext";
import { useSession } from "../../session/sessionContext";
import { useLoad } from "../../shared/loading/useLoad";
import { FORM_COMPACT_CONTROL_CLASS, FORM_SELECT_CLASS } from "../../ui/styles/formStyles";
import type { ChangeSetChoice } from "./changeSetChoice";
import { readableChangeSetTitle } from "./changeSetTitle";
import FieldGroup from "../../ui/forms/FieldGroup";
import OptionLabel from "../../ui/forms/OptionLabel";
import BlockedState from "../../ui/feedback/BlockedState";
import LoadStatus from "../../ui/feedback/LoadStatus";

/**
 * Change sets that still take commits: open, or sent back. The user's own come first; a
 * curator with `propose_change` may also commit to someone else's, as the server allows
 * (v1's reviewer edits; curation-ui.md, curator edits). The lists end at the server's page: the
 * one an address chose (`given`) is read by itself where they do not hold it.
 */
async function editableChangeSets(
  projectId: string,
  userId: string | null,
  includeOthers: boolean,
  given: string | null,
  signal: AbortSignal,
): Promise<{ readonly own: readonly ChangeSetSummary[]; readonly others: readonly ChangeSetSummary[] }> {
  const [open, sentBack] = await Promise.all([
    listChangeSets(projectId, "open", signal),
    listChangeSets(projectId, "sent_back", signal),
  ]);
  const all = [...open, ...sentBack];
  if (given !== null && !all.some(({ changeSetId }) => changeSetId === given)) {
    const read = await readChangeSet(given, signal).catch((caught: unknown) => {
      const error = toUiError(caught);
      if (error.kind === "problem" && [403, 404].includes(error.problem.status)) return null;
      throw caught;
    });
    if (read?.projectId === projectId && (read.state === "open" || read.state === "sent_back")) all.push(read);
  }
  return {
    own: all.filter((changeSet) => changeSet.openedBy === userId),
    others: includeOthers ? all.filter((changeSet) => changeSet.openedBy !== userId) : [],
  };
}

interface ChangeSetPickerProps {
  projectId: string;
  choice: ChangeSetChoice;
  onChange: (choice: ChangeSetChoice) => void;
  /** The title a new change set gets unless the user changes it. */
  defaultTitle: string;
  /** While a save is being sent: what it answers belongs to the choice it was sent with. */
  disabled?: boolean;
}

/** Where a proposal goes: a new change set, the user's open one, or (for a curator)
 * someone else's open one. Opening one and committing to one both need `propose_change`
 * (`change_sets.py`): where the project refuses it, the picker says why in their place (GS-8). */
export default function ChangeSetPicker({ projectId, choice, onChange, defaultTitle, disabled }: ChangeSetPickerProps) {
  const { t } = useTranslation();
  const { session } = useSession();
  const projects = useProjects();
  const proposing = servedProjectDecision(projects, projectId, "propose_change");
  const mayPropose = proposing !== null && isAllowed(proposing);
  const userId = session.status === "signedIn" ? session.session.account.userId : null;
  const chosen = choice.kind === "existing" ? choice.changeSetId : null;
  const [given, setGiven] = useState(chosen);
  const load = useCallback(
    (signal: AbortSignal) => editableChangeSets(projectId, userId, mayPropose, given, signal),
    [projectId, userId, mayPropose, given],
  );
  const { state, reload } = useLoad(load);
  const own = state.status === "loaded" ? state.value.own : [];
  const others = state.status === "loaded" ? state.value.others : [];
  const available = [...own, ...others];
  // One opened since the lists were read, as by a save that failed after it: they are read again, with it.
  const unread = state.status === "loaded" && chosen !== null && !available.some((set) => set.changeSetId === chosen);
  if (unread && chosen !== given) setGiven(chosen);

  if (proposing !== null && !mayPropose) return <BlockedState decision={proposing} />;
  return (
    <FieldGroup legend={t("ontologyViewer.proposals.target")} disabled={disabled} className="space-y-2">
      <OptionLabel>
        <input
          type="radio"
          checked={choice.kind === "new"}
          onChange={() => {
            onChange({ kind: "new", title: defaultTitle });
          }}
        />
        {t("ontologyViewer.proposals.newChangeSet")}
      </OptionLabel>
      {choice.kind === "new" ? (
        <input
          className={FORM_COMPACT_CONTROL_CLASS}
          aria-label={t("ontologyViewer.proposals.title")}
          // A form's own title may name an item by a whole question: it shows as it is sent.
          value={fitChangeSetTitle(choice.title)}
          maxLength={CHANGE_SET_TITLE_MAX_LENGTH}
          onChange={(event) => {
            onChange({ kind: "new", title: event.target.value });
          }}
        />
      ) : null}
      <OptionLabel>
        <input
          type="radio"
          checked={choice.kind === "existing"}
          disabled={available.length === 0}
          onChange={() => {
            const first = available[0];
            if (first !== undefined) {
              onChange({ kind: "existing", changeSetId: first.changeSetId });
            }
          }}
        />
        {t("ontologyViewer.proposals.existingChangeSet")}
      </OptionLabel>
      <LoadStatus state={state} loadingLabel={t("common.loading")} onRetry={reload} compact />
      {state.status === "loaded" && available.length === 0 ? (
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
          {/* Chosen by an address or a save, and not open here: named so, never shown as the first one. */}
          {state.status === "loaded" && !available.some(({ changeSetId }) => changeSetId === choice.changeSetId) ? (
            <option value={choice.changeSetId}>{t("ontologyViewer.proposals.closedChangeSet")}</option>
          ) : null}
          <optgroup label={t("ontologyViewer.proposals.ownChangeSets")}>
            {own.map((changeSet) => (
              <option key={changeSet.changeSetId} value={changeSet.changeSetId}>
                {readableChangeSetTitle(changeSet.title)} ({t(`reviews.states.${changeSet.state}`)})
              </option>
            ))}
          </optgroup>
          {others.length > 0 ? (
            <optgroup label={t("ontologyViewer.proposals.othersChangeSets")}>
              {others.map((changeSet) => (
                <option key={changeSet.changeSetId} value={changeSet.changeSetId}>
                  {readableChangeSetTitle(changeSet.title)} ({t(`reviews.states.${changeSet.state}`)})
                </option>
              ))}
            </optgroup>
          ) : null}
        </select>
      ) : null}
    </FieldGroup>
  );
}
