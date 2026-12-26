/**
 * Who may do what, as groups of permissions (permissions revision 3, R3-2 to R3-5): a scope's
 * ordered list of groups, one group's screen, the people with their panel, and the changes made
 * there with their reasons. The project's Access tab and Administration › Groups host the same
 * parts over a project's list or the installation's; a host keeps the list, names its groups
 * with `groupNamer` and records each change with `useAccessChanges`.
 */
export { exclusionChange, inclusionChange, memberAdded } from "./changes/accessChanges";
export { useAccessChanges, type AccessChange, type AccessChanges } from "./changes/useAccessChanges";
export { default as GroupScreen } from "./group/GroupScreen";
export { default as NewGroupDialog } from "./group/NewGroupDialog";
export { default as InvitationLink } from "./invitations/InvitationLink";
export { default as InviteDialog } from "./invitations/InviteDialog";
export { joinedGroups } from "./invitations/joinedGroups";
export { default as OpenInvitations } from "./invitations/OpenInvitations";
export { default as StartsElsewhere } from "./invitations/StartsElsewhere";
export { useGivableGroups, useNoGroupReason } from "./invitations/useGivableGroups";
export { default as JoinLinks } from "./joinLinks/JoinLinks";
export { default as GroupList } from "./list/GroupList";
export { default as HeldPermissions } from "./list/HeldPermissions";
export { default as StarterGroups } from "./list/StarterGroups";
export { default as PersonSuggestField } from "./members/PersonSuggestField";
export { groupNamer, systemGroupName, type GroupNamer } from "./model/groupNames";
export { managesPeople } from "./model/managesPeople";
export { defaultGroupForNewMembers, newMemberGroupId } from "./model/newMembers";
export { PROJECT_PERMISSIONS_BY_CATEGORY } from "./model/permissionCatalogue";
export { default as PeopleList } from "./people/PeopleList";
export { default as PersonPanel } from "./people/PersonPanel";
export { default as AskForAccess } from "./requests/AskForAccess";
export { default as RequestsToDecide } from "./requests/RequestsToDecide";
/** Where requests the person may grant wait (PRV-180): the Runs sidebar's card and the top bar's count. */
export { default as RequestsWaitingCard } from "./requests/RequestsWaitingCard";
export { requestsWaitingCount, useRequestsWaiting } from "./requests/requestsWaiting";
// For app/WorkingAppRemedies only; W1 moves it to the app-facing entry (pages.ts).
export { default as AccessRemedy } from "./requests/AccessRemedy";
