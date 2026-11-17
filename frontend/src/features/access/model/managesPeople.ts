import type { AccessList } from "../../../api/access/accessModel";

/**
 * Whether the viewer manages this scope's people, as the server decides it: its list names what
 * they may give. Their join links are listed and revoked by this alone (the server's
 * `manage_members`), on the Access page and on any group's page; making a link into a group
 * also needs that group to be one they may invite into (Sol, 17 Nov).
 */
export function managesPeople(list: AccessList): boolean {
  return list.givable.size > 0;
}
