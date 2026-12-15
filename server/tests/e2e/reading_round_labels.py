"""The reading-round rehearsal's label lists: the workshop's error types and completeness classes.

Fictional project content for the rehearsal world (`reading_round_world`): the RG historian's
classes as listed on 14 Dec, each with one fictional worked case from that world's texts. Each
entry is the key, the name, the description and the guidelines, which hold the worked case: a
reader-facing example is guidance, translated as the rest (the orchestrator, 15 Dec); `examples`
stays for text snippets the label applies to. `GERMAN` gives each label's texts in German (P-21).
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
which the round's own rule says on screen. Each has one fictional worked case from this world."""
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

GERMAN_LIST_NAMES: Final = {"Error types": "Fehlerarten", "Slot types": "Arten fehlender Angaben"}
"""The lists' names in German."""
GERMAN: Final = {
    "m1": (
        "M1 Umfang",
        "Der Lauf hat zu viele oder zu wenige Wörter markiert.",
        '„die Pfarrkirche von Sonstwo, vakant" als Name der Kirche markiert.',
    ),
    "m2": (
        "M2 Erwähnungsart",
        "Der Lauf hat einen Namen für einen Rückverweis gehalten oder"
        " umgekehrt, oder eine Art für ein bestimmtes Ding.",
        '„eine Pfarrkirche" für die Pfarrkirche von Sonstwo gehalten.',
    ),
    "m3": (
        "M3 Bezug",
        "Der Lauf hat einen Rückverweis auf die falsche frühere Erwähnung bezogen.",
        '„sein Tod" als Ortwin Fabelmanns gelesen, nicht als Konrad Beispiels.',
    ),
    "m4": (
        "M4 kein Ding",
        "Der Lauf hat Wörter markiert, die kein Ding nennen.",
        '„vakant" als Ding markiert.',
    ),
    "e1": (
        "E1 Art",
        "Der Lauf hat dem Ding die falsche Art gegeben.",
        "Sonstwo als Person statt als Ort.",
    ),
    "e2": (
        "E2 zusammengelegt",
        "Der Lauf hat aus zweien eines gemacht.",
        "Ortwin Fabelmann und Konrad Beispiel als eine Person.",
    ),
    "e3": (
        "E3 getrennt",
        "Der Lauf hat aus einem zwei gemacht.",
        "Die Pfarrkirche von Sonstwo in Eintrag 1 und 2 als zwei Kirchen.",
    ),
    "e4": (
        "E4 Merkmal",
        "Der Lauf hat Ort, Diözese, Patrozinium oder Amt dem falschen Ding zugeordnet.",
        "Die Diözese Nirgendwo Konrad Beispiel zugeordnet statt Ortwin.",
    ),
    "c1": (
        "C1 Art",
        "Der Lauf hat die falsche Handlung oder den falschen Zustand gewählt.",
        "Eine Bitte angegeben, wo der Text eine Zahlung nennt.",
    ),
    "c2": (
        "C2 Beteiligte",
        "Der Lauf hat die falsche Person oder Institution in die Aussage gesetzt.",
        "Konrad Beispiel als Bittsteller angegeben.",
    ),
    "c3": (
        "C3 Rolle",
        "Richtige Person, falsche Rolle.",
        "Ortwin Fabelmann als Empfänger statt als Zahler angegeben.",
    ),
    "c4": (
        "C4 Gegenstand",
        "Die falsche Pfründe oder Sache.",
        "Das Kloster Irgendwo als die Kirche angegeben, um die Ortwin bittet.",
    ),
    "c5": (
        "C5 Wert",
        "Falscher Betrag, Währung, Vakanzgrund, Datum oder anderer Wert.",
        "20 Gulden, wo der Text 30 sagt.",
    ),
    "c6": (
        "C6 Aufbau",
        "Handlungen eingeebnet oder eine Klausel der falschen Handlung zugeordnet.",
        '„gewährt" als zweite Bitte statt als Antwort auf die erste.',
    ),
    "c7": (
        "C7 nicht im Text",
        "Der Lauf sagt, was der Text nicht sagt, wie plausibel auch immer.",
        "Die Bitte als vom Bischof gewährt angegeben; der Text nennt niemanden.",
    ),
    "c8": (
        "C8 doppelt",
        "Dieselbe Handlung oder derselbe Zustand zweimal angegeben.",
        "Ortwins Bitte um Sonstwo zweimal angegeben.",
    ),
    "x0": (
        "X0 Sonstiges",
        "Keine der Klassen passt.",
        "Die Aussage auf Deutsch, obwohl das Projekt seine Aussagen auf Englisch festhält.",
    ),
    "o1": (
        "O1 Ding",
        "Es fehlt eine Person, Pfründe, Institution oder ein Ort, den der Text nennt.",
        "Die Diözese Nirgendwo ist genannt, aber keine Aussage hat sie.",
    ),
    "o2": (
        "O2 Aussage",
        "Es fehlt eine Handlung oder ein Zustand, den der Text nennt.",
        "Keine Aussage sagt, dass die Bitte gewährt wurde.",
    ),
    "o3": (
        "O3 Beteiligte oder Gegenstand",
        "Es fehlt eine Person oder Pfründe in einer bestehenden Aussage.",
        "Die Zahlung hat keinen Zahler.",
    ),
    "o4": (
        "O4 Wert",
        "Es fehlt Betrag, Datum, Vakanzgrund oder das Fragezeichen der Bearbeiter.",
        "Die Zahlung hat keinen Betrag, obwohl der Text 30 Gulden nennt.",
    ),
    "o5": (
        "O5 Verbindung",
        "Es fehlt die Beziehung zwischen zwei bestehenden Handlungen oder Zuständen.",
        "Die Zahlung ist nicht mit der Gewährung verbunden, deren Annaten sie zahlt.",
    ),
}
"""Each label's name, description and guidelines in German, by key: fictional rehearsal texts."""
