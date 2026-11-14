// Which first-party wheels a connector build fails to carry (docs/connector-release.md RE-2). The
// library's tools pin each package of scripts/tool_wheels.toml (server/tests/setup/test_pins.py); a
// build that carries no wheel of one in its pinned version stops, so no release reaches a tester
// whose tools then can't be set up (#206). `withoutGitWheels`: a build that is not released to
// testers (the packaged install test) may lack the Git packages' wheels, never this repository's.
import { parse as parseToml } from "smol-toml";

const normalized = (name) => name.toLowerCase().replaceAll(/[-_.]+/g, "-");

/** `name==version` of each manifest package `carriedFileNames` holds no wheel of. */
export function missingToolWheels(manifestText, carriedFileNames, { withoutGitWheels }) {
  const carried = new Set(
    carriedFileNames.map((file) => /^([^-]+)-([^-]+)-.*\.whl$/.exec(file)).filter((match) => match !== null).map(([, name, version]) => `${normalized(name)}==${version}`),
  );
  return (parseToml(manifestText).packages ?? [])
    .filter((pinned) => !(withoutGitWheels && pinned.git !== undefined))
    .filter((pinned) => !carried.has(`${normalized(pinned.name)}==${pinned.version}`))
    .map((pinned) => `${pinned.name}==${pinned.version}`);
}
