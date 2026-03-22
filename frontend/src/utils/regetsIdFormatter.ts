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

//Formats regest ID based on display mode preference. 
export function formatRegestId(fullId: string, useShortForm: boolean): string {
  return useShortForm ? formatRegestIdShort(fullId) : fullId;
}