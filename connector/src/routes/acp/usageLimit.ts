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
 * (`USAGE_LIMIT_ERROR_PREFIXES`), so the window is read from those words, as a last resort. Neither
 * adapter gives the reset as data, so it is read from each one's fixed format (`resetNamed`).
 * `pcZone` is this PC's time zone, the one Codex, a child of this connector, writes its times in.
 */
export function usageLimitOf(data: unknown, message: string, now: Date, pcZone: string = Intl.DateTimeFormat().resolvedOptions().timeZone): UsageLimitFacts | null {
  const limit = windowNamed(message) ?? typedLimit(data) ?? limitWorded(message);
  return limit === null ? null : { limit, resetsAt: resetNamed(message, now, pcZone) };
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

/** A reset as an adapter words it: a time, a date if not today, a year if given, and the zone its clocks show. */
interface NamedReset { readonly monthName: string | undefined; readonly day: string | undefined; readonly year: string | undefined; readonly hour: string; readonly minute: string | undefined; readonly half: string; readonly zone: string }

/**
 * The reset an adapter names, as an instant: Claude Code's "resets Dec 1, 4pm (Europe/Berlin)" or "resets 4:30pm
 * (Europe/Berlin)", or Codex's "try again at Dec 1st, 2026 4:00 PM" or "try again at 4:00 PM" (codex-rs
 * `format_retry_timestamp`, in the PC's local zone). It is the next such moment from `now`; words that name no zone, or a
 * date or time that zone's clocks never show, name no instant, so none is given.
 */
function resetNamed(message: string, now: Date, pcZone: string): string | null {
  const claude = /\bresets (?:(?<monthName>[A-Z][a-z]{2}) (?<day>\d{1,2}), )?(?<hour>\d{1,2})(?::(?<minute>\d{2}))?\s*(?<half>am|pm) \((?<zone>[A-Za-z_]+(?:\/[A-Za-z0-9_+-]+)*)\)/.exec(message)?.groups;
  const codex = /\btry again at (?:(?<monthName>[A-Z][a-z]{2}) (?<day>\d{1,2})(?:st|nd|rd|th), (?<year>\d{4}) )?(?<hour>\d{1,2}):(?<minute>\d{2}) (?<half>AM|PM)\b/.exec(message)?.groups;
  const named = claude === undefined ? (codex === undefined ? null : namedReset(codex, pcZone)) : namedReset(claude, claude["zone"]);
  return named === null ? null : nextInstant(named, now);
}

function namedReset(groups: Readonly<Record<string, string | undefined>>, zone: string | undefined): NamedReset | null {
  const { monthName, day, year, hour, minute, half } = groups;
  return hour === undefined || half === undefined || zone === undefined ? null : { monthName, day, year, hour, minute, half, zone };
}

function nextInstant(named: NamedReset, now: Date): string | null {
  const hour = (Number(named.hour) % 12) + (named.half.toLowerCase() === "pm" ? 12 : 0);
  const minute = Number(named.minute ?? "0");
  const today = wallClock(now, named.zone);
  if (today === null) return null;
  const month = named.monthName === undefined ? today.month : months.indexOf(named.monthName.toLowerCase());
  if (month < 0) return null;
  // A date and time already past names the next one: tomorrow's for a time alone, next year's for a date without one.
  const aheads = named.monthName === undefined ? [{ years: 0, days: 0 }, { years: 0, days: 1 }] : named.year === undefined ? [{ years: 0, days: 0 }, { years: 1, days: 0 }] : [{ years: 0, days: 0 }];
  for (const ahead of aheads) {
    const date = new Date(Date.UTC(named.year === undefined ? today.year + ahead.years : Number(named.year), month, (named.day === undefined ? today.day : Number(named.day)) + ahead.days));
    // A date the calendar lacks, such as 30 Feb, names no day.
    if (named.day !== undefined && date.getUTCDate() !== Number(named.day)) return null;
    const instants = zonedInstants(named.zone, { year: date.getUTCFullYear(), month: date.getUTCMonth(), day: date.getUTCDate(), hour, minute });
    // A time the zone's clocks skip names no instant.
    if (instants.length === 0) return null;
    const upcoming = instants.find((instant) => instant > now.getTime() - 60_000);
    if (upcoming !== undefined) return new Date(upcoming).toISOString();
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

/**
 * Every instant, earliest first, at which a zone's clocks show the given date and time: none in the hour skipped when
 * daylight saving starts, two in the hour repeated when it ends. The zone's offsets a day either side are its candidates.
 */
function zonedInstants(zone: string, shown: WallClock): number[] {
  const asUtc = Date.UTC(shown.year, shown.month, shown.day, shown.hour, shown.minute);
  const offsets = new Set([-86_400_000, 86_400_000].map((step) => {
    const clock = wallClock(new Date(asUtc + step), zone);
    return clock === null ? null : Date.UTC(clock.year, clock.month, clock.day, clock.hour, clock.minute) - (asUtc + step);
  }));
  return [...offsets]
    .filter((offset): offset is number => offset !== null)
    .map((offset) => asUtc - offset)
    .filter((instant) => sameClock(wallClock(new Date(instant), zone), shown))
    .sort((first, second) => first - second);
}

function sameClock(clock: WallClock | null, shown: WallClock): boolean {
  return clock !== null && clock.year === shown.year && clock.month === shown.month && clock.day === shown.day && clock.hour === shown.hour && clock.minute === shown.minute;
}
