/** A count or size as the reader's language writes it ("12,000" or "12.000"). */
export function formatNumber(value: number, language: string | undefined): string {
  return new Intl.NumberFormat(language).format(value);
}

/** Binary (IEC) units, largest first: the server's sizes are set in them ("2 GiB"). */
const BYTE_UNITS: readonly (readonly [number, string])[] = [
  [2 ** 30, "GiB"],
  [2 ** 20, "MiB"],
  [2 ** 10, "KiB"],
];

/** A size in bytes in the largest binary unit it reaches, a no-break space before the unit
 * ("2 GiB", "469,3 GiB", "512 B"), so a setting of 2 GiB reads as it was set. */
export function formatBytes(bytes: number, language: string | undefined): string {
  const [size, unit] = BYTE_UNITS.find(([unitSize]) => bytes >= unitSize) ?? [1, "B"];
  return `${new Intl.NumberFormat(language, { maximumFractionDigits: 1 }).format(bytes / size)}\u00a0${unit}`;
}
