/**
 * Reading a sign-in challenge out of what an agent says (plan C1-P1: "bounded output parsing for
 * documented challenge fields"). Only an `https` address without credentials in it, a one-time
 * code and the fact that the login waits for a pasted code are taken; nothing else of the output
 * is kept, shown or logged. Facts: Claude Code 2.1.300's `auth login` prints its address and
 * "Paste code here if prompted" on stdout; Codex's device code arrives as an ACP URL elicitation
 * whose message ends in the code (qualification facts F15, fleet job dmw-c1p1-native-auth-qual-20261107-a).
 */

const maximumAddressLength = 2048;
const maximumInstructionsLength = 300;

/** `text` as an address a person may open: `https`, no user or password, printable, bounded; else `null`. */
export function safeAddress(text: string): string | null {
  // eslint-disable-next-line no-control-regex -- control characters are what is refused
  if (text.length > maximumAddressLength || /[\s\u0000-\u001f\u007f]/.test(text)) return null;
  let address: URL;
  try {
    address = new URL(text);
  } catch {
    return null;
  }
  if (address.protocol !== "https:" || address.username !== "" || address.password !== "" || address.hostname === "") return null;
  return address.href;
}

/** The first safe `https` address in a line of output. */
export function addressIn(line: string): string | null {
  for (const candidate of line.match(/https:\/\/[^\s"'<>]+/g) ?? []) {
    const address = safeAddress(candidate.replace(/[.,;:)\]]+$/, ""));
    if (address !== null) return address;
  }
  return null;
}

/** Whether a line asks for a code to be pasted back, as Claude Code's "Paste code here if prompted >". */
export function asksForPastedCode(line: string): boolean {
  return /\bpaste\b/i.test(line) && /\bcode\b/i.test(line);
}

/** A one-time code a line or message names to enter at the address ("enter this code: ABCD-1234"). */
export function codeIn(text: string): string | null {
  return /\bcode\b[^:\n]{0,20}:\s*([A-Z0-9][A-Z0-9-]{3,31})\s*$/i.exec(text.trim())?.[1] ?? null;
}

/** The agent's own words, as plain text: no control characters, bounded. */
export function plainInstructions(text: string): string | null {
  // eslint-disable-next-line no-control-regex -- control characters are what is removed
  const plain = text.replace(/[\u0000-\u001f\u007f-\u009f]+/g, " ").trim();
  return plain === "" ? null : plain.slice(0, maximumInstructionsLength);
}
