# Abnahme-Walk des MVP: drei Durchgänge von Hand

Johannes hat entschieden (Q-141, 1. Nov.), dass drei Durchgänge den MVP abnehmen, einer je
Abnahmekriterium vom 20. Oktober ([seine Worte](../sources/johannes-intent-2026-10-20.md#L24)).
Lotta oder Patrick gehen sie von Hand in der Web-App durch.
Die automatischen Fassungen derselben Durchgänge liegen in
`scripts/sandbox_runner/walks/acceptance/` und `server/tests/e2e/acceptance_script.py`.

**Wo:** wird noch festgelegt. Johannes entscheidet zwischen dem Live-Server mit einem
Wegwerf-Projekt und einer gehaltenen Sandbox.

## Was Sie brauchen

- **Zwei Konten im Projekt.** Ein Konto mit Verwaltungsrechten (im vorbereiteten Projekt
  „Ada Fictional") und ein Konto als Beitragende/r („Konrad Quellenfeld"). Die Zugangsdaten
  bekommen Sie von der Person, die den Walk einrichtet. Nutzen Sie zwei Browserfenster, eines
  davon privat, damit beide Konten zugleich angemeldet sind.
- **Ein Projekt mit fiktiven Daten.** Das Projekt „Fictional demo" enthält den
  v1-Arbeitsablauf als Prozesse, das fiktive Register „Fictional register of Valdoria" und
  diese vorbereiteten Durchläufe:
  - „Build the annotation guideline"
  - „Model Ortwin's entry, first try"
  - „Model Ortwin's entry"

  Darin hat ein Platzhalter den Teil des Agenten schon erledigt; Sie erledigen den Teil der
  Menschen. „Extract Ortwin's entry" gehört nicht zu diesem Walk.
- **Für A und C mit echtem Agenten:** einen Connector auf Ihrem PC, gekoppelt mit dem
  Verwaltungskonto, und das LLM, das Johannes nennt. Ohne ihn lassen Sie die Abschnitte „Mit
  echtem Agenten" aus; alles andere geht ohne.
- **Zeit (Schätzung):** etwa eine Stunde für A bis C. Mit echtem Agenten etwa 30 Minuten
  mehr, weil jeder Agentenschritt einige Minuten braucht.

Die Schritte nennen die Beschriftungen der deutschen Oberfläche. Namen von Workflows,
Schritten, Durchläufen und Daten sind fiktive Inhalte auf Englisch und erscheinen so, wie
sie hier stehen.

**So kommen Sie zu einem Bereich:** Klicken Sie oben in der Tab-Leiste auf „+". Im neuen Tab
wählen Sie „Durchläufe", „Workflows" oder „Datenmodell". „Durchläufe" erreichen Sie auch
über die Schaltfläche oben links.

## So melden Sie, was Sie finden

- Eine Zeile je Befund: **Durchgang, Schritt, was passiert ist, Screenshot.** Beispiel:
  `B · B2 · „Diese Version übernehmen" lässt sich klicken · b2.png`
- Ein Befund ist alles, was vom „Sie sollten sehen" abweicht: ein fehlender Knopf, ein Knopf
  ohne Wirkung, eine Fehlermeldung, ein Schritt, der länger als die genannte Zeit braucht.
  Auch ein Text, den Sie nicht verstehen, oder ein umständlicher Weg ist ein Befund.
- Geht ein Schritt nicht, umgehen Sie ihn nicht stillschweigend. Notieren Sie ihn, dann
  versuchen Sie den nächsten.
- Screenshots zeigen nur das Browserfenster der App: keine anderen Fenster, keine
  Benachrichtigungen, nichts Persönliches. Die Konten und Daten sind fiktiv.
- Schicken Sie die Liste an Johannes.

## Gut zu wissen: kein Befund

- In den vorbereiteten Durchläufen läuft kein Agent. Oben steht dann „Keiner Ihrer Connectors
  ist online." mit „Diesen PC verbinden". Das ist erwartet.
- Der nächste Schritt eines Forks wartet auf seinen Host. Ohne laufenden Connector läuft im
  Fork nichts weiter.
- Wer die Host-Rolle übernimmt, braucht einen gekoppelten PC. Ohne ihn erscheint „Kein
  Connector gekoppelt". In Durchgang A ist das das erwartete Ende dieses Schritts.

## Durchgang A: Der v1-Arbeitsablauf als Prozesse

Kriterium (Johannes, 20. Okt.): „modelling the whole dev workflow from the old v1"

Sie arbeiten mit dem Verwaltungskonto, ab A10 auch mit dem zweiten Konto.

**A1.** Melden Sie sich an. Klicken Sie oben links auf das Projektmenü („Projekt") und wählen
Sie unter „Projekt wählen" oder „Wechseln zu" das Projekt „Fictional demo".
Sie sollten sehen: „Fictional demo" oben in der Leiste.

**A2.** Öffnen Sie „Workflows".
Sie sollten sehen: unter anderem „Modelling mode: annotate and model", „Build the annotation
guideline" und „Improve this process".
Befund: einer davon fehlt, oder die Liste ist leer.

**A3.** Öffnen Sie „Modelling mode: annotate and model".
Sie sollten sehen: die Schritte „Annotate the entry for modelling", „Review the
annotations", „Propose the model change" und „Run the checks". Dazu „Talk to the process
assistant", markiert mit „Optional, auf Anfrage".
Befund: ein Schritt fehlt, oder die Reihenfolge ist anders.

**A4.** Klicken Sie „Alle Eingaben aufklappen".
Sie sollten sehen: die Vorbereitung „Prepare the entry" mit dem Schritt „Expand
abbreviations". Er ist ein Werkzeug, das ohne LLM läuft.

**A5.** Klicken Sie „Einstellungen von Propose the model change zeigen". Klicken Sie dort
unter „Skills" auf „ontology-lookup".
Sie sollten sehen: die Seite des Skills „ontology-lookup", seine Anleitung als lesbaren Text.
Befund: kein Skill, oder die Seite öffnet sich nicht.

**A6.** Öffnen Sie in „Durchläufe" den Durchlauf „Build the annotation guideline".
Sie sollten sehen: den Schritt „Render the annotation guideline" mit „Hat einen
Änderungssatz vorgeschlagen." und dem Link „Prüfung öffnen". Er lief ohne Prompt und ohne
LLM.

**A7.** Klicken Sie „Prüfung öffnen".
Sie sollten sehen: die vorgeschlagene Annotationsrichtlinie, „Wartet auf Prüfung" und die
Knöpfe „Zurücksenden", „Freigeben" und „Diese Version übernehmen".

**A8.** Klicken Sie „Diese Version übernehmen". Schreiben Sie in „Warum diese Version
übernehmen?": „Die Richtlinie passt." Klicken Sie im Dialog noch einmal „Diese Version
übernehmen".
Sie sollten sehen: „Dieser Änderungssatz ist übernommen: …".
Befund: eine Fehlermeldung, oder der Änderungssatz bleibt offen.

**A9.** Öffnen Sie „Workflows", dann „Build the annotation guideline". Klicken Sie „Diesen
Workflow ausführen…" und im Formular „Starten".
Sie sollten sehen: einen neuen Durchlauf mit dem Schritt „Render the annotation guideline".
Ohne laufenden Connector wartet er; das ist erwartet.
Befund: „Starten" bleibt ohne Wirkung, oder eine Fehlermeldung erscheint.

**A10.** Öffnen Sie wieder den vorbereiteten Durchlauf „Build the annotation guideline".
Klicken Sie „Übergeben …". Wählen Sie unter „An" „Konrad Quellenfeld", dann „Host-Rolle
übergeben", dann „Anbieten".
Sie sollten sehen: „Angebot gesendet". Schließen Sie den Dialog mit Esc.

**A11.** Öffnen Sie den Durchlauf „Model Ortwin's entry, first try". Klicken Sie „Übergeben
…". Wählen Sie unter „An" „Konrad Quellenfeld", dann „Fork bei #… anbieten", dann
„Anbieten".
Sie sollten sehen: „Fork angeboten".

**A12.** Wechseln Sie ins zweite Fenster und melden Sie sich als Konrad Quellenfeld an.
Wählen Sie das Projekt „Fictional demo" und öffnen Sie „Durchläufe".
Sie sollten sehen: unter „Angebote für Sie" das Angebot von Ada Fictional für die Host-Rolle
in „Build the annotation guideline".
Befund: kein Angebot.

**A13.** Öffnen Sie diesen Durchlauf.
Sie sollten sehen: „Ada Fictional bietet Ihnen die Host-Rolle an" mit „Übernehmen" und
„Ablehnen".
Klicken Sie „Übernehmen".
Sie sollten sehen: „Kein Connector gekoppelt" mit „Connector koppeln". Koppeln Sie nichts:
Konrad hat keinen PC, das ist hier das erwartete Ende.

**A14.** Öffnen Sie als Konrad den Durchlauf „Model Ortwin's entry, first try". Finden Sie
ihn nicht in der Liste, öffnen Sie ihn über seine Adresse aus dem ersten Fenster und notieren
Sie das.
Sie sollten sehen: „Fork bei #… an Konrad Quellenfeld angeboten." mit „Hier forken".

**A15.** Klicken Sie „Hier forken".
Sie sollten sehen: einen neuen Durchlauf, den Konrad hostet, mit „Geforkt durch Sie aus" und
einem Verweis auf den ursprünglichen Durchlauf.
Befund: kein neuer Durchlauf, oder er gehört nicht Konrad.

### Mit echtem Agenten

Diese Fassung ist noch nie gelaufen. Jede Abweichung ist ein Befund. Sie arbeiten mit dem
Verwaltungskonto; Ihr Connector ist online.

**AR1.** Öffnen Sie „Workflows", dann „Build the annotation guideline". Klicken Sie „Diesen
Workflow ausführen…", dann „Starten".
Sie sollten sehen: Innerhalb von zwei Minuten läuft der Schritt auf Ihrem PC, ohne LLM, und
schlägt eine Richtlinie vor („Prüfung öffnen").

**AR2.** Öffnen Sie „Workflows", dann „Modelling mode: annotate and model". Klicken Sie
„Diesen Workflow ausführen…". Wählen Sie den Eintrag „V12/0002". Klicken Sie beim LLM
„Wählen", suchen Sie unter „LLMs suchen" das LLM, das Johannes nennt, und wählen Sie es.
Klicken Sie „Starten".
Sie sollten sehen: „Expand abbreviations" läuft, dann annotiert der Agent den Eintrag.
Innerhalb von vier Minuten fragt „Review the annotations" Sie („Fragt eine beteiligte
Person:").

**AR2a.** Während der Agent schreibt, scrollen Sie ganz nach unten und bleiben dort.
Sie sollten sehen: Die Ansicht folgt jeder neuen Ausgabe. Scrollen Sie dann ein kleines Stück
nach oben, etwa drei Zeilen, und warten Sie eine halbe Minute.
Sie sollten sehen: Die Ansicht bleibt stehen, auch während weiter Text kommt; unten erscheint
„Neue Einträge ↓“. Ein Klick darauf führt ganz nach unten, und die Ansicht folgt wieder.
Befund: Die Ansicht springt nach unten, obwohl Sie hochgescrollt hatten (#204). Schlägt ein
Schritt fehl, steht seine Erklärung im Blick, wenn Sie unten waren; sonst führt „Was schiefging“
zu ihr (#209 4.2).

**AR3.** Prüfen Sie die Annotationen und klicken Sie „Bestätigen".
Sie sollten sehen: Innerhalb von fünf Minuten schlägt der Agent eine Änderung am Datenmodell
vor, und „Run the checks" zeigt sein Ergebnis mit „Prüfung öffnen".
Befund: ein Schritt schlägt fehl, oder der Agent liefert nichts.

## Durchgang B: SHACL- und Konsistenzprüfung

Kriterium (Johannes, 20. Okt.): „the shacl and consistency layers"

Sie arbeiten mit dem Verwaltungskonto.

**B1.** Öffnen Sie in „Durchläufe" den Durchlauf „Model Ortwin's entry, first try".
Sie sollten sehen: Der Schritt „Run the checks" zeigt „Fehlgeschlagen" für „Konsistenz" und
für „Shapes". Die Konsistenzprüfung meldet einen Widerspruch: Ortwin ist zugleich Person und
Institution, und beide Klassen schließen sich aus. Die Shapes-Prüfung meldet, dass eine
Pfründe zu genau einer Diözese gehört.

**B2.** Klicken Sie beim Schritt „Propose the model change" auf „Prüfung öffnen".
Sie sollten sehen:
- den Änderungssatz „Model Ortwin's provision";
- oben rot „Diese Version kann nicht übernommen werden", darunter „Widersprüchliche
  Prüfungen:" und „Neue Shapes-Verletzungen und Testdaten, die die Änderung bricht:" mit
  „sonstwo-petri";
- „Diese Version übernehmen" ausgegraut;
- unter „Prüfungen dieser Version" Konsistenz und Shapes „Fehlgeschlagen", die vier
  Kompetenzfragen „Bestanden".

Befund: „Diese Version übernehmen" lässt sich klicken, oder die rote Meldung fehlt.

**B3.** Klicken Sie in der „Gliederung" unter „Klassen" auf „Parish church" (markiert „neu").
Sie sollten sehen: was die Änderung dem Datenmodell hinzufügt. Die Klasse „Parish church" ist
neu, eine Unterklasse von „Benefice", mit der Bezeichnung „Parish church".
Befund: keine Änderung zu sehen, oder mehr als diese neue Klasse.

**B4.** Öffnen Sie den Durchlauf „Model Ortwin's entry". Klicken Sie beim Schritt „Propose
the model change" auf „Prüfung öffnen".
Sie sollten sehen: denselben Titel „Model Ortwin's provision", aber keine rote Meldung.
Unter „Prüfungen dieser Version" ist alles „Bestanden". Im Durchlauf selbst zeigt „Run the
checks" noch das Ergebnis der ersten Fassung; die Prüfung zeigt die korrigierte. Das ist
erwartet.
Befund: eine Prüfung schlägt fehl, oder „Diese Version übernehmen" ist ausgegraut.

**B5.** Klicken Sie „Diese Version übernehmen". Schreiben Sie in „Warum diese Version
übernehmen?": „Jetzt sauber: Ortwin ist eine Person, die Kirche hat ihre Diözese." Klicken
Sie im Dialog noch einmal „Diese Version übernehmen".
Sie sollten sehen: „Dieser Änderungssatz ist übernommen: …".

**B6.** Öffnen Sie „Datenmodell".
Sie sollten sehen: „Prüfungen: alle bestanden".
Geben Sie in das Suchfeld „Bezeichnung oder IRI" „Parish church" ein.
Sie sollten sehen: die neue Klasse „Parish church".
Befund: die Prüfungen schlagen fehl, oder die Klasse fehlt.

## Durchgang C: Den Prozess im Gespräch ändern

Kriterium (Johannes, 20. Okt.): „being able to talk with your llm about it and make it itself
data to be changeable"

Sie arbeiten mit dem Verwaltungskonto.

**C1.** Öffnen Sie in „Durchläufe" den Durchlauf „Model Ortwin's entry".
Sie sollten sehen:
- Ihre Nachricht „The annotate step should also mark offices; change the process.";
- die Antwort des Agenten „The annotate step marks people, places and benefices, not
  offices yet.";
- danach den Schritt „Talk to the process assistant" mit „Hat einen Änderungssatz
  vorgeschlagen." und die Zeile „Proposed the prompt, step and Workflow edits."

**C2.** Klicken Sie beim letzten Ergebnis von „Talk to the process assistant" auf „Prüfung
öffnen".
Sie sollten sehen: den Änderungssatz „Mark offices when annotating". Er ändert den Prompt
des Annotationsschritts, den Schritt „Annotate the entry for modelling" und den Workflow
„Modelling mode: annotate and model".
Befund: eines der drei fehlt.

**C3.** Klicken Sie „Diese Version übernehmen". Schreiben Sie in „Warum diese Version
übernehmen?": „Ämter lohnen sich zu markieren." Klicken Sie im Dialog noch einmal „Diese
Version übernehmen".
Sie sollten sehen: „Dieser Änderungssatz ist übernommen: …".

**C4.** Öffnen Sie „Workflows", dann „Modelling mode: annotate and model". Klicken Sie
„Einstellungen von Annotate the entry for modelling zeigen", dann „Prompt öffnen".
Sie sollten sehen: Der Prompt endet mit „Also mark every office a person holds, such as
canon or notary."
Befund: der alte Prompt ohne diesen Satz.

**C5.** Öffnen Sie wieder den Durchlauf „Model Ortwin's entry" und klicken Sie oben
„Forken". Kreuzen Sie im Bereich „Diesen Durchlauf forken" „Den Fork mit der neuesten
Inhaltsversion und der neuesten Version dieses Workflows ausführen" an.
Sie sollten sehen: unter „Was der Fork behält" bei „Expand abbreviations" „behält sein
Ergebnis", bei „Annotate the entry for modelling" „läuft ab hier", bei den folgenden
Schritten „läuft danach".
Befund: „Annotate the entry for modelling" behält sein Ergebnis.

**C6.** Klicken Sie „Forken".
Sie sollten sehen: einen neuen Durchlauf mit „Geforkt durch Sie aus". Sein nächster Schritt
wartet auf den Host; das ist erwartet.

**C7.** Öffnen Sie wieder „Model Ortwin's entry" und klicken Sie „Als Workflow speichern".
Schreiben Sie in „Name des Workflows": „Model an entry, with offices". Klicken Sie „Workflow
vorschlagen".
Sie sollten sehen: eine Prüfung mit „Gespeichert aus Durchlauf", die auf Prüfung wartet.
Befund: eine Fehlermeldung, oder kein Vorschlag.

### Mit echtem Agenten

Diese Fassung ist noch nie gelaufen. Jede Abweichung ist ein Befund. Sie arbeiten mit dem
Verwaltungskonto; Ihr Connector ist online. Sie setzen den Durchlauf aus AR2 fort,
„Modelling mode: annotate and model · V12/0002".

**CR1.** Schreiben Sie ins Nachrichtenfeld: „Welche Schritte dieses Workflows markieren den
Eintrag, und welchen Prompt nutzen sie?" Klicken Sie „Senden".
Sie sollten sehen: Innerhalb von zwei Minuten antwortet der Agent.
Notieren Sie, ob die Antwort zum Workflow passt. Antworten in einem Durchlauf lesen die
Prozesselemente derzeit nicht; ob sie es sollen, ist noch offen.

**CR2.** Schreiben Sie ins Nachrichtenfeld: „Der Annotationsschritt soll auch Ämter
markieren; ändere den Prozess." Wählen Sie unter „Aktueller Schritt" „Talk to the process
assistant" und klicken Sie „Ausführen".
Sie sollten sehen: Innerhalb von fünf Minuten schlägt der Assistent einen Änderungssatz vor
(„Prüfung öffnen"), dessen Titel Ämter nennt.

**CR3.** Öffnen Sie die Prüfung. Prüfen Sie, dass sie den Prompt des Annotationsschritts
ändert, und übernehmen Sie sie wie in C3.

**CR4.** Forken Sie den Durchlauf wie in C5 und C6. Klicken Sie im Fork „Ausführen".
Sie sollten sehen: Innerhalb von vier Minuten annotiert der Agent den Eintrag neu und
markiert dabei auch Ämter.
Befund: keine Ämter markiert, oder der Schritt läuft mit dem alten Prompt.
