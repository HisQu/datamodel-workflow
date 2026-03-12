function parseVersionSegments(raw: string): number[] | null {
  const trimmed = raw.trim();
  if (!trimmed) {
    return null;
  }

  const directMatch = trimmed.match(/^v?(\d+(?:\.\d+)*)$/i);
  const embeddedMatch = trimmed.match(/(?:^|[^0-9])v?(\d+(?:\.\d+)+)(?:[^0-9]|$)/i);
  const versionToken = (directMatch || embeddedMatch)?.[1];
  if (!versionToken) {
    return null;
  }

  const segments = versionToken
    .split(".")
    .map((segment) => Number.parseInt(segment, 10))
    .filter((segment) => Number.isFinite(segment));

  return segments.length ? segments : null;
}

export function compareVersionLikeDesc(a: string, b: string): number {
  const versionA = parseVersionSegments(a);
  const versionB = parseVersionSegments(b);

  if (versionA && versionB) {
    const maxLength = Math.max(versionA.length, versionB.length);
    for (let i = 0; i < maxLength; i += 1) {
      const left = versionA[i] ?? 0;
      const right = versionB[i] ?? 0;
      if (left > right) {
        return -1;
      }
      if (left < right) {
        return 1;
      }
    }
    return 0;
  }

  if (versionA && !versionB) {
    return -1;
  }
  if (!versionA && versionB) {
    return 1;
  }

  const normalizedA = a.trim().toLowerCase();
  const normalizedB = b.trim().toLowerCase();
  if (normalizedA === normalizedB) {
    return 0;
  }
  return normalizedA > normalizedB ? -1 : 1;
}

