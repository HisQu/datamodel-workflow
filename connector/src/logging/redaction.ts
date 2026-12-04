// The second line of defence (connector.md CN-13): values shaped like keys, DMW tokens or a
// URL's credentials are replaced before anything is written. The first line is never passing
// them to a log. A program's own words reach this log; an agent's failure words also reach its Run,
// redacted here and again by the server, and bounded (D-4, `describeAgentFailure`).

const redactionPatterns: readonly { readonly name: string; readonly pattern: RegExp }[] = [
  // Every family Accounts issues (`TokenPurpose`: the prefix is dmw, one letter, an underscore).
  { name: "dmw_token", pattern: /\bdmw[a-z]_[A-Za-z0-9_-]{8,}/g },
  // However short: a short token is still a credential (F2).
  { name: "bearer", pattern: /\bBearer\s+[A-Za-z0-9._~+/=-]+/gi },
  // A URL's user and password, up to the authority's last @, so a password holding one goes whole (F1).
  { name: "url_credentials", pattern: /(?<=\b[a-z][a-z0-9+.-]*:\/\/)[^\s/?#]+(?=@)/gi },
  { name: "provider_key", pattern: /\b(?:sk|pk|rk|ak)-[A-Za-z0-9_-]{12,}/g },
  { name: "anthropic_key", pattern: /\bsk-ant-[A-Za-z0-9_-]{12,}/g },
  { name: "google_key", pattern: /\bAIza[0-9A-Za-z_-]{30,}/g },
  { name: "private_key", pattern: /-----BEGIN [A-Z ]*PRIVATE KEY-----[\s\S]*?-----END [A-Z ]*PRIVATE KEY-----/g },
];

export function redactText(text: string): string {
  let redacted = text;
  for (const { name, pattern } of redactionPatterns) {
    redacted = redacted.replace(pattern, `[redacted:${name}]`);
  }
  return redacted;
}

/** Redacts every string inside a JSON-like value, keys included. */
export function redactValue(value: unknown): unknown {
  if (typeof value === "string") return redactText(value);
  if (Array.isArray(value)) return value.map(redactValue);
  if (value !== null && typeof value === "object") {
    return Object.fromEntries(
      Object.entries(value).map(([key, entry]) => [redactText(key), redactValue(entry)]),
    );
  }
  return value;
}
