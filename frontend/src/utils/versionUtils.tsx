export const calculateNextVersion = (current: string, type: 'major' | 'minor' | 'patch'): string => {
  const versionMatch = current.match(/v?(\d+)\.(\d+)\.(\d+)/);
  if (!versionMatch) return '1.0.0';
  
  let [, major, minor, patch] = versionMatch.map(Number);
  
  switch (type) {
    case 'major':
      return `${major + 1}.0.0`;
    case 'minor':
      return `${major}.${minor + 1}.0`;
    case 'patch':
      return `${major}.${minor}.${patch + 1}`;
    default:
      return current.replace(/^v/, ''); // Remove 'v' prefix if present
  }
};

export const formatVersionWithPrefix = (version: string): string => {
  return version.startsWith('v') ? version : `v${version}`;
};

export const formatVersionWithoutPrefix = (version: string): string => {
  return version.replace(/^v/, '');
};