"""The reading-round rehearsal's label lists: the workshop's error types and completeness classes.

Fictional project content for the rehearsal world (`reading_round_world`): the RG historian's
classes as listed on 14 Dec, each with one fictional example from that world's texts. Each entry
is the key, the name, the description and the example.
"""

from __future__ import annotations

from typing import Final

ERROR_TYPES: Final = (
    (
        "m1",
        "M1 span",
        "The run marked too many or too few words.",
        '"the parish church of Sonstwo, vacant" marked as the church\'s name.',
    ),
    (
        "m2",
        "M2 mention mode",
        "The run took a name for a back-reference or the reverse,"
        " or a kind for a particular entity.",
        '"a parish church" taken for the parish church of Sonstwo.',
    ),
    (
        "m3",
        "M3 antecedent",
        "The run resolved a back-reference to the wrong earlier mention.",
        "\"his death\" taken as Ortwin Fabelmann's, not Konrad Beispiel's.",
    ),
    (
        "m4",
        "M4 no entity",
        "The run marked words that name no entity.",
        '"vacant" marked as an entity.',
    ),
    (
        "e1",
        "E1 kind",
        "The run gave the entity the wrong kind.",
        "Sonstwo made a person, not a place.",
    ),
    (
        "e2",
        "E2 merged",
        "The run made one entity of two.",
        "Ortwin Fabelmann and Konrad Beispiel made one person.",
    ),
    (
        "e3",
        "E3 split",
        "The run made two entities of one.",
        "The parish church of Sonstwo in entries 1 and 2 made two churches.",
    ),
    (
        "e4",
        "E4 attribute",
        "The run attached place, diocese, patron saint or office to the wrong entity.",
        "The diocese of Nirgendwo given to Konrad Beispiel, not to Ortwin Fabelmann.",
    ),
    (
        "c1",
        "C1 type",
        "The run chose the wrong act or state.",
        "A petition stated where the text gives a payment.",
    ),
    (
        "c2",
        "C2 participant",
        "The run put the wrong person or institution into the claim.",
        "Konrad Beispiel stated as the petitioner.",
    ),
    (
        "c3",
        "C3 role",
        "Right person, wrong role.",
        "Ortwin Fabelmann stated as the one paid, not the payer.",
    ),
    (
        "c4",
        "C4 object",
        "The wrong benefice or thing.",
        "The monastery of Irgendwo stated as the church Ortwin asks for.",
    ),
    (
        "c5",
        "C5 value",
        "Wrong amount, currency, vacancy reason, date or other value.",
        "20 florins where the text says 30.",
    ),
    (
        "c6",
        "C6 structure",
        "Acts flattened, or a clause attached to the wrong act.",
        '"granted" stated as a second petition, not as the answer to the first.',
    ),
    (
        "c7",
        "C7 not in the text",
        "The run states what the text does not say, however plausible.",
        "The petition stated as granted by the bishop; the text names no one who granted it.",
    ),
    (
        "c8",
        "C8 duplicate",
        "The same act or state stated twice.",
        "Ortwin's petition for Sonstwo stated twice.",
    ),
    (
        "x0",
        "X0 other",
        "None of the classes fits.",
        "The statement written in German, though the project records its statements in English.",
    ),
)
"""The workshop's error types, as the RG historian listed them (14 Dec), in a fictional project's
label list. A description reads "The run ..." where the historian's text starts with a verb, and
is the historian's text as written otherwise, except that X0 leaves out "(comment required)",
which the round's own rule says on screen. Each has one fictional example from this world."""
SLOT_TYPES: Final = (
    (
        "o1",
        "O1 entity",
        "Missing is a person, benefice, institution or place the text names.",
        "The diocese of Nirgendwo is named, but no statement has it.",
    ),
    (
        "o2",
        "O2 claim",
        "Missing is an act or state the text states.",
        "No statement says the petition was granted.",
    ),
    (
        "o3",
        "O3 participant or object",
        "Missing is a person or benefice in a claim that exists.",
        "The payment has no payer.",
    ),
    (
        "o4",
        "O4 value",
        "Missing is amount, date, vacancy reason, or the editors' question mark.",
        "The payment has no amount, though the text gives 30 florins.",
    ),
    (
        "o5",
        "O5 link",
        "Missing is the relation between two acts or states that exist.",
        "The payment is not linked to the grant it pays the annates for.",
    ),
)
"""The workshop's completeness classes, as the RG historian listed them (14 Dec), with the rule
"The validator reads the text and records each omission once, anchored to the words that state
it." """
