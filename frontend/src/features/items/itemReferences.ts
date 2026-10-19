const VERSION_REF = /^([0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})@([0-9a-f]{7,64})$/;

/** Whether `text` is an exact item version `<item id>@<version>`. */
export function isVersionReference(text: string): boolean {
  return VERSION_REF.test(text);
}

/** The first characters of a version, as the mockups show it (`@6685aa`). */
export function shortVersion(reference: string): string {
  const version = VERSION_REF.exec(reference)?.[2] ?? reference;
  return version.slice(0, 6);
}
