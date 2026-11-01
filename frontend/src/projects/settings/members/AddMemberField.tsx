import { useCallback, useId, useMemo, useState, type SubmitEvent } from "react";
import { useTranslation } from "react-i18next";
import { suggestGroupMembers } from "../../../api/access/accessApi";
import type { AccountSuggestion } from "../../../api/access/accessModel";
import type { Group } from "../../../api/groupsApi";
import { invite, type IssuedInvitation } from "../../../api/invitationsApi";
import { PROJECT_ROLE_CHOICES, type ProjectRole } from "../../../api/projectsApi";
import ErrorNotice from "../../../errors/ErrorNotice";
import PersonSuggestField from "../../../features/access/members/PersonSuggestField";
import type { LoadHandle } from "../../../shared/loading/useLoad";
import { useSubmission } from "../../../shared/state/useSubmission";
import AppButton from "../../../ui/buttons/AppButton";
import LoadStatus from "../../../ui/feedback/LoadStatus";
import Field from "../../../ui/forms/Field";
import { FORM_CARD_TIGHT_CLASS, FORM_HELP_TEXT_CLASS, FORM_SELECT_CLASS } from "../../../ui/styles/formStyles";
import GroupChoiceField from "../groups/GroupChoiceField";
import InvitationLink from "./InvitationLink";

interface AddMemberFieldProps {
  projectId: string;
  /** The groups the viewer may put people into here, with their names, first on top. */
  groups: readonly { readonly groupId: string; readonly name: string }[];
  /** Preselected among `groups`. */
  defaultGroupId: string;
  /** Puts the chosen account into the group; the change applies at once, with Undo. */
  onAddToGroup: (groupId: string, person: AccountSuggestion) => void;
  /** The project's role for new members (ST-1), preselected for an invitation. */
  initialRole: ProjectRole;
  /** The groups an invitation from here may name, as the server says (F133). */
  offeredGroups: LoadHandle<readonly Group[]>;
}

/**
 * Adds someone to the project in one field (F15), as GitHub, GitLab, Linear and Notion do.
 * Typing a name, or a whole email, suggests accounts not in the chosen group yet; choosing one
 * puts it into that group. Only when the lookup finds no account does the field invite the
 * typed email, as before (an invitation still names a role until it names groups, GS-7), and
 * the acceptance link shows once for the inviter to send on (DMW sends no mail yet).
 */
export default function AddMemberField({ projectId, groups, defaultGroupId, onAddToGroup, initialRole, offeredGroups }: AddMemberFieldProps) {
  const { t } = useTranslation();
  const fieldId = useId();
  const [chosen, setChosen] = useState<AccountSuggestion | null>(null);
  const [typed, setTyped] = useState({ text: "", nothingMatches: false });
  const [resets, setResets] = useState(0);
  const [groupId, setGroupId] = useState(defaultGroupId);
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
  const [invitationGroups, setInvitationGroups] = useState<readonly string[]>([]);
  const offer = offeredGroups.state;
  const chosenGroups = offer.status === "loaded" ? invitationGroups.filter((id) => offer.value.some((group) => group.groupId === id)) : invitationGroups;
  const target = groups.some((group) => group.groupId === groupId) ? groupId : (groups[0]?.groupId ?? "");
  // The chosen group's managers' suggestions: accounts not in it yet (F15).
  const suggest = useMemo(() => (query: string, signal: AbortSignal) => suggestGroupMembers(target, query, signal), [target]);
  const onTyped = useCallback((text: string, nothingMatches: boolean) => {
    setTyped((previous) => (previous.text === text && previous.nothingMatches === nothingMatches ? previous : { text, nothingMatches }));
    setChosen((previous) => (previous !== null && previous.displayName !== text ? null : previous));
  }, []);
  const mayInvite = chosen === null && typed.nothingMatches && offer.status === "loaded";

  const handleSubmit = (event: SubmitEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (chosen !== null && target !== "") {
      onAddToGroup(target, chosen);
      setChosen(null);
      setResets(resets + 1);
      return;
    }
    if (!mayInvite) return;
    submit(async () => {
      setIssued(await invite({ email: typed.text, accountRole: "member", membership: { projectId, role }, groups: chosenGroups }));
      setInvitationGroups([]);
      setChosen(null);
      setResets(resets + 1);
    });
  };

  return (
    <form onSubmit={handleSubmit} className={FORM_CARD_TIGHT_CLASS}>
      <div className="flex flex-wrap items-end gap-2">
        <Field id={`${fieldId}-group`} label={t("access.group")}>
          {(control) => (
            <select {...control} className={FORM_SELECT_CLASS} value={target} onChange={(event) => { setGroupId(event.target.value); }}>
              {groups.map((group) => <option key={group.groupId} value={group.groupId}>{group.name}</option>)}
            </select>
          )}
        </Field>
        <PersonSuggestField key={resets} label={t("projects.members.add.field")} suggest={suggest} describedBy={`${fieldId}-help`}
          onChoose={setChosen} onTyped={onTyped} />
        {typed.nothingMatches && chosen === null ? (
          <Field id={`${fieldId}-role`} label={t("projects.members.role")}>
            {(control) => (
              <select {...control} className={FORM_SELECT_CLASS} value={role} onChange={(event) => { setRole(event.target.value as ProjectRole); }}>
                {PROJECT_ROLE_CHOICES.map((choice) => (
                  <option key={choice} value={choice}>{t(`permissionHistory.roles.${choice}`)}</option>
                ))}
              </select>
            )}
          </Field>
        ) : null}
        <AppButton type="submit" variant={typed.nothingMatches ? "secondary" : "primary"} size="sm"
          disabled={state.status === "submitting" || (chosen === null ? !mayInvite : target === "")}>
          {state.status === "submitting" ? t("login.pleaseWait") : t(typed.nothingMatches && chosen === null ? "projects.members.add.invite" : "projects.members.add.submit")}
        </AppButton>
      </div>
      <p id={`${fieldId}-help`} className={FORM_HELP_TEXT_CLASS} aria-live="polite">
        {chosen === null ? t("projects.members.add.help") : t("projects.members.add.chosen", { name: chosen.displayName, emailHint: chosen.emailHint })}
      </p>
      {typed.nothingMatches ? <LoadStatus state={offer} loadingLabel={t("common.loading")} onRetry={offeredGroups.reload} compact={true} /> : null}
      {typed.nothingMatches && offer.status === "loaded" && offer.value.length > 0 ? (
        <GroupChoiceField legend={t("projects.invitation.groups")} none="" groupIds={chosenGroups} groups={offer.value} onChange={setInvitationGroups} />
      ) : null}
      {state.status === "failed" ? <ErrorNotice error={state.error} /> : null}
      {issued !== null ? <InvitationLink issued={issued} /> : null}
    </form>
  );
}
