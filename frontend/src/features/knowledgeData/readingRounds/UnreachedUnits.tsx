import type { TFunction } from "i18next";
import { useLayoutEffect, useRef, useState, type ReactNode } from "react";
import { useTranslation } from "react-i18next";
import { wordsOf, type ServedRegestView } from "../../../vendor/regest-view";
import Section from "../../../ui/forms/Section";
import { placeOf, type UnitPlace } from "./unitProgress";

/**
 * Every unit D counts on a round document has a control the reader reaches (C-B29): the regest view draws them on its
 * cards (a closed fold is one click away); a unit it draws on none, as one in a fold the level leaves out, stands
 * here, with the same control (`judge`, given the unit's words). One control per unit at a time: the card's, once the
 * view draws it, reads the saved verdict as it mounts. D owns what counts, the view where it draws; this list is what
 * the page owes the reader, at every level.
 */
export default function UnreachedUnits({
  body,
  places,
  judge,
}: {
  body: ServedRegestView;
  places: readonly UnitPlace[];
  judge: (place: UnitPlace, words: string) => ReactNode;
}) {
  const { t } = useTranslation();
  const own = useRef<HTMLDivElement>(null);
  const [reached, setReached] = useState<ReadonlySet<string> | null>(null);
  useLayoutEffect(() => {
    const page = own.current?.closest("section");
    if (page == null) return undefined;
    // The controls the view drew on the page, outside this list.
    const read = () => {
      const found = [...page.querySelectorAll<HTMLElement>("[data-reading-unit]")]
        .filter((control) => own.current?.contains(control) !== true)
        .map((control) => control.dataset["readingUnit"] ?? "");
      setReached((now) =>
        now !== null && now.size === new Set(found).size && found.every((key) => now.has(key)) ? now : new Set(found),
      );
    };
    read();
    const observer = new MutationObserver(read);
    observer.observe(page, { childList: true, subtree: true });
    return () => {
      observer.disconnect();
    };
  }, []);
  const missing = reached === null ? [] : places.filter((place) => !reached.has(placeOf(place.number, place.part)));
  return (
    <div ref={own}>
      {missing.length === 0 ? null : (
        <Section title={t("data.readingRounds.notOnCard")}>
          <ul className="space-y-3">
            {missing.map((place) => (
              <li key={placeOf(place.number, place.part)}>{judge(place, wordsFor(body, place, t))}</li>
            ))}
          </ul>
        </Section>
      )}
    </div>
  );
}

/** The unit in its own words: its mention's name, or the words its statement rests on, else what that is about. */
function wordsFor(body: ServedRegestView, { number, part }: UnitPlace, t: TFunction): string {
  const nameOf = (iri: string) => {
    const individual = body.individuals.find((each) => each.key === iri);
    return individual?.name ?? individual?.words ?? t("sources.document.regest.unnamed");
  };
  if (part !== null) return nameOf(part);
  const statement = body.results.flatMap((result) => result.statements).find((each) => each.number === number);
  const words =
    statement === undefined
      ? []
      : wordsOf(statement)
          .sort((a, b) => a.start - b.start)
          .map((span) => span.quote);
  return words.length > 0 ? words.join(" … ") : (statement?.subjects ?? []).map(nameOf).join(", ");
}
