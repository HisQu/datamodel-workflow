/** A count or size as the reader's language writes it ("12,000" or "12.000"). */
export function formatNumber(value: number, language: string | undefined): string {
  return new Intl.NumberFormat(language).format(value);
}
