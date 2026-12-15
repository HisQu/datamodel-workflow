/** A count or size as the reader's language writes it ("12,000" or "12.000"). */
export function formatNumber(value: number, language: string | undefined): string {
  return new Intl.NumberFormat(language).format(value);
}

/** A size in bytes in the largest decimal unit it reaches ("41.2 GB", "512 kB"). */
export function formatBytes(bytes: number, language: string | undefined): string {
  const [value, unit] =
    bytes >= 1_000_000_000
      ? [bytes / 1_000_000_000, "gigabyte"]
      : bytes >= 1_000_000
        ? [bytes / 1_000_000, "megabyte"]
        : bytes >= 1000
          ? [bytes / 1000, "kilobyte"]
          : [bytes, "byte"];
  return new Intl.NumberFormat(language, { style: "unit", unit, unitDisplay: "narrow", maximumFractionDigits: 1 }).format(value);
}
