// "@password" in a walk's fill types the segment person's own password (#338: a walk that changes it). A password is
// a credential even on a disposable stack: the driver writes it into no line, dump, verdict or error message.

export const OWN_PASSWORD = "@password";

/** What a fill types: the person's own password for "@password", else the value as the walk wrote it. */
export function typedValue(value: string, password: string | undefined): string {
  if (value !== OWN_PASSWORD) return value;
  if (password === undefined) throw new Error(`"${OWN_PASSWORD}" types the password of the segment's person`);
  return password;
}

/** The error of a failed fill, with the password replaced by "@password" in its message and call log. */
export function withoutPassword(error: unknown, password: string): Error {
  const message = error instanceof Error ? error.message : String(error);
  return new Error(message.split(password).join(OWN_PASSWORD));
}
