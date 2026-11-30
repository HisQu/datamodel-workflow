/**
 * Which limit of the LLM account behind an agent stopped a turn, and when it is free again, as
 * checked fields the Run can word: never the agent's words (D-4 of the connector-setup draft).
 */

/**
 * The account's limit: Claude Code's 5-hour session limit or its weekly limit (also the weekly
 * limit of one LLM, such as Opus), a provider's request rate limit, or a usage or credit limit
 * that names no window (Codex's usage limit, an account out of credit).
 */
export type UsageLimit = "five_hour" | "weekly" | "rate" | "usage";

export interface UsageLimitFacts {
  readonly limit: UsageLimit;
  /** When the limit resets, as an ISO 8601 instant; `null` where the agent names no time and zone. */
  readonly resetsAt: string | null;
}

/**
 * The limit an agent's failed prompt reports, or `null` for any other failure. Typed first: the
 * adapter's JSON-RPC error data (`codexErrorInfo` from codex-acp, `errorKind` from
 * claude-agent-acp). Claude Code's own limits (5-hour, weekly) reach the client with no data:
 * claude-agent-acp itself recognises them only by the Claude Agent SDK's fixed message prefixes
 * (`USAGE_LIMIT_ERROR_PREFIXES`), so the window and the reset time are read from those words, as
 * a last resort.
 */
export function usageLimitOf(data: unknown, message: string, now: Date): UsageLimitFacts | null {
  const limit = windowNamed(message) ?? typedLimit(data) ?? limitWorded(message);
  return limit === null ? null : { limit, resetsAt: resetNamed(message, now) };
}

const codexLimits: Readonly<Record<string, UsageLimit>> = { usageLimitExceeded: "usage", rateLimitExceeded: "rate" };
const claudeLimits: Readonly<Record<string, UsageLimit>> = { rate_limit: "rate", billing_error: "usage" };

function typedLimit(data: unknown): UsageLimit | null {
  if (data === null || typeof data !== "object") return null;
  const { codexErrorInfo, errorKind } = data as { codexErrorInfo?: unknown; errorKind?: unknown };
  if (typeof codexErrorInfo === "string" && Object.hasOwn(codexLimits, codexErrorInfo)) return codexLimits[codexErrorInfo] ?? null;
  if (typeof errorKind === "string" && Object.hasOwn(claudeLimits, errorKind)) return claudeLimits[errorKind] ?? null;
  return null;
}

/** Claude Code's "You've hit your session limit · resets …" and "… weekly limit …" (its Opus and Sonnet limits are weekly). */
function windowNamed(message: string): UsageLimit | null {
  if (/\byou've (hit|reached) your session limit\b/i.test(message)) return "five_hour";
  if (/\byou've (hit|reached) your (weekly|opus|sonnet) limit\b/i.test(message)) return "weekly";
  return null;
}

/** Other words for a limit: the rest of the SDK's prefixes, and providers' plain rate and quota messages. */
function limitWorded(message: string): UsageLimit | null {
  if (/rate limit|too many requests|\b429\b/i.test(message)) return "rate";
  if (/you've (hit|reached) your|out of (extra )?usage|usage credits|usage limit|doesn't include (extra )?usage|usage allocation|quota|insufficient credit/i.test(message)) return "usage";
  return null;
}

const months = ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"];

/**
 * Claude Code's reset time, "resets Dec 1, 4pm (Europe/Berlin)" or "resets 4:30pm (Europe/Berlin)", as an instant: the
 * next such moment from `now` in that zone. Without a zone the words name no instant, so none is given.
 */
function resetNamed(message: string, now: Date): string | null {
  const found = /\bresets (?:([A-Z][a-z]{2}) (\d{1,2}), )?(\d{1,2})(?::(\d{2}))?\s*(am|pm) \(([A-Za-z_]+(?:\/[A-Za-z0-9_+-]+)*)\)/.exec(message);
  if (found === null) return null;
  const [, monthName, dayText, hourText, minuteText, half, zone] = found;
  const hour = (Number(hourText) % 12) + (half === "pm" ? 12 : 0);
  const minute = Number(minuteText ?? "0");
  const today = wallClock(now, zone ?? "");
  if (today === null) return null;
  const month = monthName === undefined ? today.month : months.indexOf(monthName.toLowerCase());
  if (month < 0) return null;
  const day = dayText === undefined ? today.day : Number(dayText);
  // A day and time already past names the next one: tomorrow's for a time alone, next year's for a date.
  for (const ahead of [0, 1]) {
    const instant = zonedInstant(zone ?? "", monthName === undefined ? today.year : today.year + ahead, month, monthName === undefined ? day + ahead : day, hour, minute);
    if (instant !== null && instant.getTime() > now.getTime() - 60_000) return instant.toISOString();
  }
  return null;
}

interface WallClock { readonly year: number; readonly month: number; readonly day: number; readonly hour: number; readonly minute: number }

/** The date and time a zone's clocks show at an instant; `null` for a zone the runtime does not know. */
function wallClock(instant: Date, zone: string): WallClock | null {
  let parts: Intl.DateTimeFormatPart[];
  try {
    parts = new Intl.DateTimeFormat("en-US", { timeZone: zone, hourCycle: "h23", year: "numeric", month: "numeric", day: "numeric", hour: "numeric", minute: "numeric" }).formatToParts(instant);
  } catch {
    return null;
  }
  const part = (type: Intl.DateTimeFormatPartTypes) => Number(parts.find((candidate) => candidate.type === type)?.value);
  return { year: part("year"), month: part("month") - 1, day: part("day"), hour: part("hour"), minute: part("minute") };
}

/** The instant a zone's clocks show the given date and time, its offset taken at that moment (daylight saving included). */
function zonedInstant(zone: string, year: number, month: number, day: number, hour: number, minute: number): Date | null {
  const asUtc = Date.UTC(year, month, day, hour, minute);
  let instant = asUtc;
  for (let pass = 0; pass < 2; pass += 1) {
    const shown = wallClock(new Date(instant), zone);
    if (shown === null) return null;
    instant -= Date.UTC(shown.year, shown.month, shown.day, shown.hour, shown.minute) - asUtc;
  }
  return new Date(instant);
}
