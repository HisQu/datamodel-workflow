/** Git object IDs are shown shortened, as Git does; the full ID stays in links and tooltips. */
const DISPLAYED_OBJECT_ID_LENGTH = 7;
const GIT_OBJECT_ID_PATTERN = /^[0-9a-f]{40}([0-9a-f]{24})?$/;

export function formatVersionForDisplay(version: string): string {
  return GIT_OBJECT_ID_PATTERN.test(version) ? version.slice(0, DISPLAYED_OBJECT_ID_LENGTH) : version;
}
