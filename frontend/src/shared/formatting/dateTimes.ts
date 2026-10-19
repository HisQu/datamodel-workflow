/**
 * Dates and times from the server (ISO 8601, UTC) in the user's language and time zone.
 * A text that is not a date is shown as it came, so nothing is hidden.
 */
export function formatDateTime(isoText: string, language: string | undefined): string {
  const time = Date.parse(isoText);
  if (Number.isNaN(time)) {
    return isoText;
  }
  return new Intl.DateTimeFormat(language, { dateStyle: "medium", timeStyle: "short" }).format(time);
}
