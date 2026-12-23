import type { RegistrationStatus } from "../../api/accountsApi";

/** Whether the sign-in pages offer creating an account now: the installation takes sign-ups,
 * and neither its account limit nor a server low on disk closes them. */
export function registrationOpen(status: RegistrationStatus): boolean {
  return status.selfRegistration !== "off" && status.closedBecause === null;
}

/** Whether the sign-in page offers accepting an invitation: at the account limit none can be accepted. A server low on
 * disk takes them, as that was decided when the invitation was made. */
export function invitationsOpen(status: RegistrationStatus): boolean {
  return status.closedBecause !== "account_limit";
}
