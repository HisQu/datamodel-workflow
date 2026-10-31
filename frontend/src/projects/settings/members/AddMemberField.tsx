import { useEffect, useId, useState, type KeyboardEvent, type SubmitEvent } from "react";
import { useTranslation } from "react-i18next";
import type { Group } from "../../../api/groupsApi";
import { invite, type IssuedInvitation } from "../../../api/invitationsApi";
import { addProjectMember, PROJECT_ROLE_CHOICES, suggestMembers, type AccountSuggestion, type ProjectRole } from "../../../api/projectsApi";
import ErrorNotice from "../../../errors/ErrorNotice";
import { loadAfterTypingPause, type PausedLoadState } from "../../../shared/loading/afterTypingPause";
import type { LoadHandle } from "../../../shared/loading/useLoad";
import { useSubmission } from "../../../shared/state/useSubmission";
import AppButton from "../../../ui/buttons/AppButton";
import LoadStatus from "../../../ui/feedback/LoadStatus";
import Field from "../../../ui/forms/Field";
import SuggestionList from "../../../ui/forms/SuggestionList";
import { nextSuggestionIndex, suggestionOptionId } from "../../../ui/forms/suggestionNavigation";
import { FORM_CARD_TIGHT_CLASS, FORM_CONTROL_CLASS, FORM_HELP_TEXT_CLASS, FORM_SELECT_CLASS } from "../../../ui/styles/formStyles";
import GroupChoiceField from "../groups/GroupChoiceField";
import InvitationLink from "./InvitationLink";

interface AddMemberFieldProps {
  projectId: string;
  /** The project's role for new members (ST-1), preselected. */
  initialRole: ProjectRole;
  /** The groups an invitation from here may name, as the server says (F133). */
  offeredGroups: LoadHandle<readonly Group[]>;
  onAdded: () => void;
}

interface FoundAccounts {
  readonly query: string;
  readonly state: PausedLoadState<readonly AccountSuggestion[]>;
}

/**
 * Adds someone to the project in one field (F15), as GitHub, GitLab, Linear and Notion do.
 * Typing a name, or a whole email, suggests accounts of this installation; choosing one adds
 * it. Only when the lookup finds no account does the field invite the typed email, and the
 * acceptance link shows once for the inviter to send on (DMW sends no mail yet).
 */
export default function AddMemberField({ projectId, initialRole, offeredGroups, onAdded }: AddMemberFieldProps) {
  const { t } = useTranslation();
  const fieldId = useId();
  const listId = `${fieldId}-suggestions`;
  const [text, setText] = useState("");
  const [chosen, setChosen] = useState<AccountSuggestion | null>(null);
  const [found, setFound] = useState<FoundAccounts | null>(null);
  const [listOpen, setListOpen] = useState(false);
  const [activeIndex, setActiveIndex] = useState(0);
  const [role, setRole] = useState<ProjectRole>(initialRole);
  // A changed project default preselects anew; the typed text and an issued link stay.
  const [shownDefault, setShownDefault] = useState(initialRole);
  if (shownDefault !== initialRole) {
    setShownDefault(initialRole);
    setRole(initialRole);
  }
  const [issued, setIssued] = useState<IssuedInvitation | null>(null);
  const { state, submit } = useSubmission();
  // An invitation names only groups the server offers now; while the offer reloads, the choice
  // stays as it is and nothing is sent (F133).
  const [groups, setGroups] = useState<readonly string[]>([]);
  const offer = offeredGroups.state;
  const chosenGroups = offer.status === "loaded" ? groups.filter((id) => offer.value.some((group) => group.groupId === id)) : groups;

  const query = text.trim();
  useEffect(() => {
    if (chosen !== null || query === "") return undefined;
    return loadAfterTypingPause((signal) => suggestMembers(projectId, query, signal), (loaded) => { setFound({ query, state: loaded }); });
  }, [projectId, query, chosen]);
  // Only the answer to what is typed now; an older one may still be on its way.
  const current = chosen === null && found?.query === query ? found.state : null;
  const suggestions = listOpen && current?.status === "loaded" ? current.value : [];
  const nothingMatches = current?.status === "loaded" && current.value.length === 0;
  const mayInvite = nothingMatches && offer.status === "loaded";
  const active = Math.min(activeIndex, suggestions.length - 1);

  const choose = (suggestion: AccountSuggestion) => {
    setChosen(suggestion);
    setText(suggestion.displayName);
    setListOpen(false);
  };

  const onKeyDown = (event: KeyboardEvent<HTMLInputElement>) => {
    const next = nextSuggestionIndex(event.key, active, suggestions.length);
    if (next !== null) {
      event.preventDefault();
      setActiveIndex(next);
    } else if (event.key === "Enter" && suggestions[active] !== undefined) {
      event.preventDefault();
      choose(suggestions[active]);
    } else if (event.key === "Escape" && suggestions.length > 0) {
      event.preventDefault();
      setListOpen(false);
    }
  };

  const handleSubmit = (event: SubmitEvent<HTMLFormElement>) => {
    event.preventDefault();
    submit(async () => {
      if (chosen !== null) {
        await addProjectMember(projectId, chosen.userId, role);
        onAdded();
      } else if (mayInvite) {
        setIssued(await invite({ email: query, accountRole: "member", membership: { projectId, role }, groups: chosenGroups }));
        setGroups([]);
      } else {
        return;
      }
      setText("");
      setChosen(null);
    });
  };

  return (
    <form onSubmit={handleSubmit} className={FORM_CARD_TIGHT_CLASS}>
      <h4 className="app-title text-base font-semibold">{t("projects.members.add.title")}</h4>
      <div className="flex flex-wrap items-end gap-2">
        <div className="relative min-w-60 flex-1">
          <Field id={`${fieldId}-person`} label={t("projects.members.add.field")}>
            {(control) => (
              <input
                {...control}
                type="text"
                role="combobox"
                autoComplete="off"
                aria-autocomplete="list"
                aria-expanded={suggestions.length > 0}
                aria-controls={listId}
                aria-activedescendant={suggestions.length > 0 ? suggestionOptionId(listId, active) : undefined}
                aria-describedby={`${fieldId}-help`}
                className={FORM_CONTROL_CLASS}
                value={text}
                onChange={(event) => {
                  setText(event.target.value);
                  setChosen(null);
                  setListOpen(true);
                  setActiveIndex(0);
                }}
                onKeyDown={onKeyDown}
                onFocus={() => { setListOpen(true); }}
                onBlur={() => { setListOpen(false); }}
              />
            )}
          </Field>
          {suggestions.length > 0 ? (
            <SuggestionList
              id={listId}
              label={t("projects.members.add.suggestions")}
              items={suggestions}
              activeIndex={active}
              itemKey={(suggestion) => suggestion.userId}
              renderItem={(suggestion) => (
                <>
                  <span className="font-medium">{suggestion.displayName}</span>
                  <span className="app-text-muted ml-2 text-xs">{suggestion.emailHint}</span>
                </>
              )}
              onChoose={choose}
              placement="below"
            />
          ) : null}
        </div>
        <Field id={`${fieldId}-role`} label={t("projects.members.role")}>
          {(control) => (
            <select {...control} className={FORM_SELECT_CLASS} value={role} onChange={(event) => { setRole(event.target.value as ProjectRole); }}>
              {PROJECT_ROLE_CHOICES.map((choice) => (
                <option key={choice} value={choice}>{t(`permissionHistory.roles.${choice}`)}</option>
              ))}
            </select>
          )}
        </Field>
        <AppButton type="submit" variant={nothingMatches ? "secondary" : "primary"} size="sm"
          disabled={state.status === "submitting" || (chosen === null && !mayInvite)}>
          {state.status === "submitting" ? t("login.pleaseWait") : t(nothingMatches ? "projects.members.add.invite" : "projects.members.add.submit")}
        </AppButton>
      </div>
      <p id={`${fieldId}-help`} className={FORM_HELP_TEXT_CLASS} aria-live="polite">
        {chosen === null ? t("projects.members.add.help") : t("projects.members.add.chosen", { name: chosen.displayName, emailHint: chosen.emailHint })}
      </p>
      {nothingMatches ? <LoadStatus state={offer} loadingLabel={t("common.loading")} onRetry={offeredGroups.reload} compact={true} /> : null}
      {nothingMatches && offer.status === "loaded" && offer.value.length > 0 ? (
        <GroupChoiceField legend={t("projects.invitation.groups")} none="" groupIds={chosenGroups} groups={offer.value} offered={null} onChange={setGroups} />
      ) : null}
      {current?.status === "failed" ? <ErrorNotice error={current.error} /> : null}
      {state.status === "failed" ? <ErrorNotice error={state.error} /> : null}
      {issued !== null ? <InvitationLink issued={issued} /> : null}
    </form>
  );
}
