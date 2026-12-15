import type { RegistrationStatus } from "../../api/accountsApi";

/** Whether the sign-in pages offer creating an account now: the installation takes sign-ups,
 * and neither its account limit nor a server low on disk closes them. */
export function registrationOpen(status: RegistrationStatus): boolean {
  return status.selfRegistration !== "off" && status.closedBecause === null;
}
