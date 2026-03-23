const FULL_REGEST_ID_PATTERN = /^1\d{7}$/;
const SHORT_REGEST_ID_PATTERN = /^(\d{1,2})\s*\/\s*(\d{1,5})$/;

/**
 * Converts a full regest ID to short form.
 *
 * @param fullId - Full regest ID (e.g., "10100001", "10300057")
 * @returns Short form ID (e.g., "1/1", "3/57") or original if invalid
 */
export function formatRegestIdShort(fullId: string): string {
  // Validation: must be 8 digits starting with '1'
  if (!/^1\d{7}$/.test(fullId)) {
    return fullId;
  }

  const collection = parseInt(fullId.substring(1, 3), 10);
  const item = parseInt(fullId.substring(3, 8), 10);

  return `${collection}/${item}`;
}

/**
 * Normalizes provided regest ID input to long form (8 digits).
 *
 * Accepted:
 * - Long form: 1xxxxxxx
 * - Short form: c/n or cc/nnnnn (spaces around slash allowed)
 * @returns Normalized long form ID or null if invalid
 */
export function normalizeRegestIdInput(input: string): string | null {
  const trimmed = input.trim();
  if (!trimmed) {
    return null;
  }

  if (FULL_REGEST_ID_PATTERN.test(trimmed)) {
    return trimmed;
  }

  const match = trimmed.match(SHORT_REGEST_ID_PATTERN);
  if (!match) {
    return null;
  }

  const collection = parseInt(match[1], 10);
  const item = parseInt(match[2], 10);

  if (
    Number.isNaN(collection) ||
    Number.isNaN(item) ||
    collection < 0 ||
    collection > 99 ||
    item < 0 ||
    item > 99999
  ) {
    return null;
  }

  return `1${String(collection).padStart(2, "0")}${String(item).padStart(5, "0")}`;
}

//Formats regest ID based on display mode preference. 
export function formatRegestId(fullId: string, useShortForm: boolean): string {
  return useShortForm ? formatRegestIdShort(fullId) : fullId;
}
