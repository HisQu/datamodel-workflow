// "@password" in a walk's fill types the segment person's own password (#338: a walk that changes it). A password is
// a credential even on a disposable stack: walkOutput.ts hides it in every text the driver writes.

export const OWN_PASSWORD = "@password";

/** What a fill types: the person's own password for "@password", else the value as the walk wrote it. */
export function typedValue(value: string, password: string | undefined): string {
  if (value !== OWN_PASSWORD) return value;
  if (password === undefined) throw new Error(`"${OWN_PASSWORD}" types the password of the segment's person`);
  return password;
}
