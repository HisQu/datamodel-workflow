import { useEffect, useState } from "react";
import { Link } from "react-router";
import { appPaths } from "../../shared/routing/appPaths";
import { useItemNames } from "./itemNameContext";
import type { ItemNameCache } from "./itemNameCache";
import { shortVersion } from "./itemReferences";

/**
 * A pinned item version as people read it: the item's name and its short version
 * (authoring-ui.md AU-8: "pinned references shown by item name and short version"),
 * linking to the item page. Names are read once per reference and kept for the session;
 * one that cannot be read shows the reference itself, or `fallback` where one is given.
 * Without `showVersion` only the name shows; the full reference stays in the tooltip.
 */

export default function ItemReferenceName({
  reference,
  link = true,
  showVersion = true,
  fallback,
}: {
  reference: string;
  link?: boolean;
  showVersion?: boolean;
  fallback?: string;
}) {
  const cache = useItemNames();
  const [resolved, setResolved] = useState<{ cache: ItemNameCache; reference: string; name: string | null } | null>(null);
  const name = resolved?.cache === cache && resolved.reference === reference ? resolved.name : null;
  useEffect(() => {
    let current = true;
    void cache.nameOf(reference).then((found) => {
      if (current) {
        setResolved({ cache, reference, name: found });
      }
    });
    return () => {
      current = false;
    };
  }, [cache, reference]);
  const text = (
    <>
      {name ?? fallback ?? <span className="font-mono">{reference.split("@")[0]?.slice(0, 8)}…</span>}
      {showVersion ? <span className="app-text-muted font-mono"> @{shortVersion(reference)}</span> : null}
    </>
  );
  return link ? (
    <Link to={appPaths.item(reference)} className="app-link underline" title={reference}>
      {text}
    </Link>
  ) : (
    <span title={reference}>{text}</span>
  );
}
