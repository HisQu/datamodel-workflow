# Kompetenzfragen zum Repertorium Germanicum — Gesamtkatalog

**Version 1.0 · Stand: 13. August 2026**

---

## Zusammenfassung

Man muss **nicht** 170 Fragen lesen.

1. Jeder ist für **einen Bereich** zuständig (siehe Arbeitsplan, Abschnitt „Wer macht was").
2. Bearbeitet insbesondere die **mit ⭐ markierten Kernfragen/Prio-Fragen**. Das sind vier bis sieben pro Bereich. Die restlichen sind optional, aber ich freue mich sehr über Kommentare.
3. Pro Frage kreuzt bitte eines von vier Kästchen an. Bei „umformulieren" oder „verstehe ich nicht" schreibt eine Zeile dazu.
4. Am Ende jedes Bereichs steht ein leeres Feld: **Was fehlt?** Das ist das Wichtigste im ganzen Dokument.

**Teil II und Teil III müssen Sie nicht lesen.** Sie stehen hier nur der Vollständigkeit halber.

---

## Was dieses Dokument ist und warum es existiert

Eine Kompetenzfrage ist eine Frage, die das fertige System beantworten können muss. Sie ist damit
zugleich eine Anforderung an die Ontologie: **Wenn sich eine Kompetenzfrage nicht als Abfrage
formulieren lässt, ist die Modellierung an dieser Stelle unvollständig.** Jede bestätigte Frage wird
später in eine SPARQL-Abfrage übersetzt, die bei jeder Änderung an der Ontologie automatisch
mitläuft. Eine Frage, die keine Antwort mehr liefert, meldet sich dann von selbst.

Daraus folgt zweierlei:

- Ein **„nein, das fragt niemand"** ist genauso wertvoll wie eine neue Frage. Es bewahrt uns davor,
  Aufwand in eine Unterscheidung zu stecken, die niemand braucht.
- Fragen, die im Katalog fehlen, werden auch **nicht getestet**.

---

## Wie der Katalog aufgebaut ist

Die Fragen sind zunächst danach sortiert, **wer sie beantworten kann**:

| Teil | Inhalt | Umfang | Wer bearbeitet |
|---|---|---|---|
| **I — Forschungsfragen** | Was Historiker:innen vom RG wissen wollen | 135 | **Göttingen, Rom, Geschichte Jena** |
| **II — Modellierungsfragen** | Wie etwas ontologisch zu fassen ist (BFO, OWL) | 20 | Ontologie-Entwickler |
| **III — Systemfragen** | Nachweis, Extraktion, Identifikation, Export | 15 | Technik |

Teil I ist in **zehn thematische Bereiche** gegliedert. Innerhalb eines Bereichs stehen zuerst die
Kernfragen (⭐), dann die übrigen, jeweils nach Belegstärke sortiert.

**Jede Frage trägt eine Herkunftsangabe.** Das ist bewusst so: Eine Frage aus Schwarz 1991 oder aus
der Umfrage ist (sofern sie richtig extrahiert wurde) bereits belegt und benötigt noch höchstens eine 
Schärfung. Einige der Anforderungen habe ich aus der Historiker-Ontologie abgeleitet. **Genau diese Fragen 
brauchen Euer Urteil am dringendsten.** Sie sind in der Regel als Kernfragen markiert.

### Herkunftsangaben

| Kürzel im Katalog | Bedeutung | Bewertung nötig? |
|---|---|---|
| Schwarz 1991, Gramsch 2014, Gramsch-Stehfest 2023 / 2025 | aus publizierter Forschung, mit Seitenangabe | nein — nur schärfen |
| Umfrage (Silas / Tobias) | aus der Projektumfrage | nein — nur schärfen |
| Germania Sacra | von den Kolleg:innen der Germania Sacra | nein — nur schärfen |
| Projektnotizen / GitHub | aus internen Arbeitsnotizen | teilweise |
| **aus der Ontologie abgeleitet** | **von Daniel erschlossen** | **ja, dringend** |

Wo vorhanden, sind die Belegstelle im Aufsatz (`Textstelle`), eine Beispielantwort, die alte
Katalog-ID und die UUID aus der Fragendatenbank mitgeführt. **Bitte die UUIDs nicht entfernen** —
über sie werden Eure Rückmeldungen wieder in die Datenbank eingespielt.

---

## Das Antwortschema

Vier Kästchen, immer dieselben:

| Kästchen | Bedeutung |
|---|---|
| **ja** | Die Frage ist so richtig und relevant. Nichts weiter zu tun. |
| **nein** | Diese Frage stellt in dieser Form niemand. Bitte streichen. |
| **umformulieren** | Richtige Richtung, falsche Formulierung → bitte eine Zeile dazu. |
| **verstehe ich nicht** | Unklar formuliert oder zu technisch → bitte ankreuzen, nicht raten. |

Nach dem Pfeil (`→`) ist Platz für Ihre Anmerkung.

**„nein" und „verstehe ich nicht" sind ausdrücklich erwünscht.** Ein Katalog, in dem alles „ja"
bekommt, hat uns nichts gesagt.

Drei Hinweise:

- **Die Fragen müssen nicht eloquent sein.** Es geht nicht darum, ob ein Satz elegant
  ist, sondern ob jemand ihn stellen würde.
- **Platzhalter sind Absicht.** „Diözese XY" heißt: die Frage soll für jede Diözese funktionieren. Ich bin für Beispiele im Kommentarfeld aber dankbar.
- **Allgemeine und konkrete Form nebeneinander sind Absicht.** „Welche Namensvarianten sind für eine
  gegebene Person belegt?" (1.01) und „Unter welchen Namen wird Johannes von Lysura geführt?" (1.03)
  stehen beide im Katalog: die erste ist die Anforderung, die zweite der Testfall, an dem sich
  prüfen lässt, ob sie erfüllt ist. Bitte beide stehen lassen, sofern der Testfall taugt.
- **Gibt das RG die Antwort her?** Wenn das RG die Frage nicht beantworten kann, ist
  das ein Befund und selbst wertvoll — dann bitte „ja" ankreuzen und dazuschreiben: *„RG gibt das
  nicht her."*

---

# Arbeitsplan

Dieser Abschnitt regelt, wie in den kommenden Wochen hoffentlich ohne Rückfragen weitergearbeitet werden kann.

## Wer macht was

Bitte tragt euch selbst ein — jeder Bereich braucht **genau eine verantwortliche Person**. Zweit-
und Drittmeinungen sind willkommen, aber eine Person entscheidet und trägt zusammen.

| Bereich | Thema | Fragen (davon ⭐) | Verantwortlich |
|---|---|---|---|
| 1 | Personen: Identifikation, Namen | 15 (4) | |
| 2 | Herkunft, Lebensdaten, Dispense | 9 (0) | |
| 3 | Pfründen und Pfründenmarkt | 12 (6) | |
| 4 | Ämter, Karriere, Kurie | 9 (3) | |
| 5 | Studium und akademische Grade | 11 (5) | |
| 6 | Institutionen | 28 (19) | |
| 7 | Ablass und Privilegien | 13 (4) | |
| 8 | Netzwerke, Patronage | 16 (3) | |
| 9 | Raum und Zeit | 14 (3) | |
| 10 | Quellenkritik | 8 (1) | |

**Bereich 6 ist der größte und dringendste.** Dort stehen die aus der Ontologie abgeleiteten Fragen,
und dort wird als Nächstes modelliert. Wenn nur ein Bereich bearbeitet wird, dann dieser.

Bereich 2 hat keine Kernfragen — alle neun sind bereits durch Literatur belegt. Er kann zuletzt oder
gar nicht bearbeitet werden.

## Zeitplan

| Bis wann | Was | Wer |
|---|---|---|
| **Woche 1** | Kernfragen (⭐) im eigenen Bereich bearbeiten; „Was fehlt?" ausfüllen | alle Verantwortlichen |
| **Woche 2** | Übrige Fragen im eigenen Bereich, soweit Zeit bleibt | alle |
| **Woche 2** | Offene Entscheidungen (unten) im Umlauf klären | Ontologie-Team |
| **Woche 3** | Rückmeldungen zusammenführen, Katalog auf Version 1.1 heben | eine Person benennen |
| **Woche 3** | Gemeinsame Sitzung: nur die strittigen Punkte und die Neuzugänge | alle |

## Wie ihr eure Antworten festhaltet

Damit die Rückmeldungen zusammenführbar bleiben, bitte möglichst eine Kopie dieses Dokuments unter 
`nachname_bereichN.md` in der Cloud, direkt im Text ausgefüllt (Kästchen zu `[x]`, Anmerkung hinter den Pfeil).

## Was tun, wenn ihr nicht weiterkommt

Der Grundsatz: **nichts blockieren, alles markieren.**

| Fall | Vorgehen |
|---|---|
| Frage unklar formuliert | „verstehe ich nicht" ankreuzen und weitergehen. Nicht raten. |
| Frage betrifft einen anderen Bereich | ID notieren, im Feld „Was fehlt?" der zuständigen Person vermerken |
| Zwei Verantwortliche sind uneins | beide Positionen eintragen, nicht ausdiskutieren — das ist ein Tagesordnungspunkt |
| Ihr wisst nicht, ob das RG das hergibt | „ja" ankreuzen, dazuschreiben: *„RG gibt das evtl. nicht her"* |
| Eine Frage ist eigentlich zwei Fragen | „umformulieren" ankreuzen, beide Fragen aufschreiben |
| Ihr merkt, dass eine ganze Fragenart fehlt | ins Feld „Was fehlt?" — auch grob und stichwortartig |

**Wenn ein Bereich keine Rückmeldung bekommt**, bleiben seine Fragen im Katalog, werden aber als
*ungeprüft* markiert und beim nächsten Durchgang erneut vorgelegt. Es geht nichts verloren; es
verzögert sich nur.

---

# Offene Entscheidungen

Sieben Punkte, die im Umlauf zu klären sind. Sie betreffen die Referenzontologie selbst, nicht
einzelne Fragen. Jeder Punkt ist so gestellt, dass er mit ein bis zwei Sätzen beantwortbar ist.

**E1 — Titelkirchen und Kardinalsrang.** Die Ontologie führt 52 Titelkirchen als Individuen. Der
Rang steht dabei als freier Text in einer Bearbeitungsnotiz (`Titelkirche_Albanen` → „Titelkirche
Kardinalbischof"). Gleichzeitig existieren die Klassen *Titelkirche Kardinalbischof*, *-priester*,
*-diakon* — ohne ein einziges zugeordnetes Individuum. Die Frage „welche Titelkirchen sind
Kardinalbistümer?" ist damit derzeit nicht beantwortbar.
→ *Soll der Rang modelliert werden? Ist er über den gesamten Zeitraum stabil?*

**E2 — Abgeschlossene Listen.** 52 Titelkirchen, 28 Universitäten, 64 Diözesen sind als Individuen
geführt.
→ *Sind das jeweils vollständige Listen für den RG-Zeitraum?* Falls ja, könnte das System melden,
wenn im Text eine Universität oder Diözese auftaucht, die nicht auf der Liste steht — eine sehr
wirksame Qualitätskontrolle, aber nur bei tatsächlicher Vollständigkeit.

**E3 — Woran erkennt man die Klassen ohne Abkürzung?** Von den 48 Klassen unterhalb *Institution*
führen nur 15 eine eigene RG-Abkürzung (`stringInRG`). *Abtei*, *Domstift*, *Kollegiatstift*,
*Kanonissenstift*, *Priorat*, *Propstei*, *Stift*, *Kapelle*, *Pönitentiarie*, *Registeramt*,
*Siegelamt* und *Titelkirche* führen keine.
→ *Woran erkennen Sie diese beim Lesen — am Kontext, an der Amtsbezeichnung, an Zusatzwissen?*
Ohne diese Antwort kann das System die Unterscheidung nicht treffen und die Klassen blieben leer.

**E5 — Institution oder Gemeinschaft?** Bei *abb. etc.*, *prep. etc. mon.*, *dec. etc. eccl.*:
→ *Soll das System die Institution erfassen, die Gemeinschaft (Konvent, Kapitel), oder beides
nebeneinander?* Alle drei Personengruppen-Klassen führen eigene RG-Abkürzungen, sind also
sprachlich klar unterscheidbar — die Frage ist, ob sie es auch inhaltlich sein sollen.

**E6 — Kalandsbruderschaften, Begarden, Beginen.** *Kalandsbruderschaft* steht unter *Religiöse
Gemeinschaft*, während die Definition von *Orden* die Kalandsbruderschaften ausdrücklich davon
abgrenzt („deren Mitglieder kein Ordensgelübde ablegen und Privatbesitz haben dürfen").
→ *Ist das so gewollt?* Und kommt *fr. kalend.* häufig genug vor, dass die Klasse gebraucht wird?

**E7 — Institution und Personengruppe: dieselbe Sache?** Für die geplante Anbindung an CIDOC-CRM ist
zu entscheiden, ob eine Institution zugleich eine Personengruppe sein kann. CIDOC sieht das so vor
(E40 Legal Body ist eine Unterklasse von E74 Group); ein Ausschluss beider gegeneinander würde diese
Anbindung verbauen.
→ *Kann im RG dieselbe Entität einmal als Institution und einmal als Gemeinschaft auftreten?*
Das Beispiel: ein Kloster als Empfänger eines Ablasses gegenüber *abb. etc.* als Petent.

---

# Teil I — Forschungsfragen

*135 Fragen in zehn Bereichen. Bitte bearbeiten Sie Ihren Bereich.*

### Bereich 1 — Personen: Identifikation, Namen, Erwähnung

*15 Fragen · 2 davon Kernfragen*

**1.01 ⭐** Welche Namensvarianten sind für eine gegebene Person belegt?
  <sub>Herkunft: Gramsch 2014 · alte ID: A.2 · UUID: 94bb969f</sub>
  <sub>Beispielantwort: Für Johannes von Lysura: „Johannes Hoffmann von Lieser", „Johannes Hoveman (Hoff) de Lysura".</sub>
  <sub>Textstelle: S. 136 Abs. 1 — Diskussion der Selbstbezeichnung Lysuras nach dem Herkunftsort Lieser an der Mosel gegenüber dem in Erfurter und Leipziger Matrikeln verwendeten Bürgernamen Hoffmann; Anm. 10 nennt RG IV 2031 mit der Variante *Johannes Hoveman (Hoff) de Lysura*.</sub>

  `☐ ja  ☐ nein  ☐ umformulieren  ☐ verstehe ich nicht`  →

**1.02 ⭐** Welche unter unterschiedlichen Namen auftretenden Personen sind dieselbe Entität?
  <sub>Herkunft: Gramsch 2014 · alte ID: A.3 · UUID: 942aed7a</sub>
  <sub>Beispielantwort: Johannes Hoffmann von Lieser ≡ Johannes von Lysura; Johannes Zumrade von Frankfurt ≡ Johannes von Frankfurt (Koblenzer Offizial).</sub>
  <sub>Textstelle: S. 136 Abs. 1 — Personenidentifikation Lysura ≡ Hoffmann allein über das RG, gestützt auf übereinstimmende Studienorte (Siena) und Graduierung als *decretorum doctor*; weiter unten im selben Absatz Identifikation Zumrade von Frankfurt ≡ Johannes von Frankfurt (Koblenzer Offizial) über übereinstim…</sub>

  `☐ ja  ☐ nein  ☐ umformulieren  ☐ verstehe ich nicht`  →

**1.03** Unter welchen Namen wird Johannes von Lysura (Johannes Hoffmann von Lieser) alles geführt?
  <sub>Herkunft: Gramsch 2014 S. 170</sub>

  `☐ ja  ☐ nein  ☐ umformulieren  ☐ verstehe ich nicht`  →

**1.04** Welche Geistlichen des spätmittelalterlichen deutschen Reiches sind in den vatikanischen Briefregistern verzeichnet?
  <sub>Herkunft: Gramsch 2014 · alte ID: A.1 · UUID: 4baafc14</sub>
  <sub>Beispielantwort: Nikolaus von Kues, Johannes von Lysura, Johannes Helling, Konrad Stolle, Christoph von Uttenheim, Thomas Rode, Albrecht von Eyb u. v. a.</sub>
  <sub>Textstelle: S. 135 Abs. 3 — Nennung von Cusanus, Lysura und Albrecht von Eyb als prominente Beispiele, denen das RG biographische Details hinzufügen kann; im selben Absatz Hinweis auf den großen Anteil von Klerikern „zweiter, dritter und vierter Reihe". S. 138 Abs. 4 — Aufzählung kurialer Geistlicher (Vordis…</sub>

  `☐ ja  ☐ nein  ☐ umformulieren  ☐ verstehe ich nicht`  →

**1.05** Welche Bischöfe sind Petenten? (wer steht oben in der Petentenvita)
  <sub>Herkunft: Germania Sacra (HisQu-Wikibase) · UUID: 8fbb23d5</sub>

  `☐ ja  ☐ nein  ☐ umformulieren  ☐ verstehe ich nicht`  →

**1.06** Welche Bischöfe treten als Petenten an der Kurie auf?
  <sub>Herkunft: Germania Sacra (HisQu-Wikibase)</sub>

  `☐ ja  ☐ nein  ☐ umformulieren  ☐ verstehe ich nicht`  →

**1.07** Welche Bischöfe treten als erwähnte Personen im RG auf?
  <sub>Herkunft: Germania Sacra (HisQu-Wikibase) · UUID: 56e48db6</sub>

  `☐ ja  ☐ nein  ☐ umformulieren  ☐ verstehe ich nicht`  →

**1.08** Welche Personen werden im RG erwähnt?
  <sub>Herkunft: Germania Sacra (HisQu-Wikibase) · UUID: ef0b40ea</sub>

  `☐ ja  ☐ nein  ☐ umformulieren  ☐ verstehe ich nicht`  →

**1.09** In welchen Regesten wird das Geschlecht explizit erwähnt?
  <sub>Herkunft: Umfrage (Tobias)</sub>

  `☐ ja  ☐ nein  ☐ umformulieren  ☐ verstehe ich nicht`  →

**1.10** Kommt Person XY im RG vor?
  <sub>Herkunft: Umfrage (Tobias)</sub>

  `☐ ja  ☐ nein  ☐ umformulieren  ☐ verstehe ich nicht`  →

**1.11** Welche Regesten drehen sich um Frauen?
  <sub>Herkunft: Umfrage (Tobias)</sub>

  `☐ ja  ☐ nein  ☐ umformulieren  ☐ verstehe ich nicht`  →

**1.12** Welche jüdischen Personen supplizieren an den Papst?
  <sub>Herkunft: Umfrage (Silas)</sub>

  `☐ ja  ☐ nein  ☐ umformulieren  ☐ verstehe ich nicht`  →

**1.13** In welchen Petentenviten ist eine identifizierte Person Petent?
  <sub>Herkunft: Projektnotizen / GitHub · UUID: b32bdf98</sub>
  <sub>Beispielantwort: RG IX 00029, RG V 00036, ...</sub>

  `☐ ja  ☐ nein  ☐ umformulieren  ☐ verstehe ich nicht`  →

**1.14** Welche Textstelle im RG nennt eine Person?
  <sub>Herkunft: Projektnotizen / GitHub · UUID: 09007ec2</sub>
  <sub>Beispielantwort: RG IX 00029, Absatz 1, Satz 2, Worte 1-4</sub>

  `☐ ja  ☐ nein  ☐ umformulieren  ☐ verstehe ich nicht`  →

**1.15** Welche demografischen Gruppen von Bittstellern dominieren die Entitäten in dieser Domäne?
  <sub>Herkunft: Projektnotizen / GitHub · UUID: f03c51c2</sub>
  <sub>Beispielantwort: Zu circa 96 Prozent Männer, davon 90 Prozent Weltkleriker, und zu weniger als 10 Prozent Laien</sub>

  `☐ ja  ☐ nein  ☐ umformulieren  ☐ verstehe ich nicht`  →

> **Was fehlt in Bereich 1?** Bitte hier eintragen:
>
> 

---

### Bereich 2 — Herkunft, Lebensdaten, Dispense

*9 Fragen · 0 davon Kernfragen*

**2.01** Liste die Dispense wegen unehelicher Kinder von Klerikern unter Eugen IV. auf.
  <sub>Herkunft: Schwarz 1991 S. 252</sub>

  `☐ ja  ☐ nein  ☐ umformulieren  ☐ verstehe ich nicht`  →

**2.02** Welche Informationen zur sozialen Herkunft eines Geistlichen werden in den kurialen Quellen erfasst?
  <sub>Herkunft: Gramsch 2014 · alte ID: B.1 · UUID: a40456e5</sub>
  <sub>Beispielantwort: Ritterlich-adlige Abkunft, uneheliche Geburt, Abstammung von Priestern oder Bischöfen, bürgerlicher Stand.</sub>
  <sub>Textstelle: S. 136 Abs. 2 — Aufzählung der pfründenrechtlich relevanten Herkunftsspezifikationen in Suppliken: ritterlich-adlige Abkunft, Geburtsdefekte (uneheliche Geburt), Abstammung von Priestern oder Bischöfen.</sub>

  `☐ ja  ☐ nein  ☐ umformulieren  ☐ verstehe ich nicht`  →

**2.03** Welche Personen erhielten einen Dispens wegen Geburtsdefekt (uneheliche Geburt)?
  <sub>Herkunft: Gramsch 2014 · alte ID: B.3 · UUID: 4057f9d8</sub>
  <sub>Beispielantwort: zahlreiche, vgl. Schmugges Auswertungen.</sub>
  <sub>Textstelle: S. 136 Abs. 2 — Hinweis auf pfründenrechtliche Relevanz von Geburtsdefekten; Anm. 12 verweist auf Schmugges Auswertung von RG und Repertorium Poenitentiariae Germanicum zur Kulturgeschichte unehelicher Kinder.</sub>

  `☐ ja  ☐ nein  ☐ umformulieren  ☐ verstehe ich nicht`  →

**2.04** Welche Personen erhielten einen päpstlichen Dispens wegen unkanonischen Alters („super defectu eternitatis")?
  <sub>Herkunft: Gramsch 2014 · alte ID: B.2 · UUID: be346ad9</sub>
  <sub>Beispielantwort: Christoph von Uttenheim (impliziert in der Tauschkonstruktion mit Rudolf Roßler).</sub>
  <sub>Textstelle: S. 137 Abs. 1 — Erwähnung von Dispensen wegen unkanonischen Alters mit dem lateinischen Terminus „super defectu eternitatis". Anm. 13 schildert die Uttenheim-Episode (RG VIII 5154) mit Platzhalterpraxis bis zum Erreichen des legitimen Alters.</sub>

  `☐ ja  ☐ nein  ☐ umformulieren  ☐ verstehe ich nicht`  →

**2.05** Wie viele Dispense wegen unkanonischen Alters („super defectu etatis“) sind unter dem Pontifikat Martin V. zu verzeichnen?
  <sub>Herkunft: Gramsch 2014 S. 170f.</sub>

  `☐ ja  ☐ nein  ☐ umformulieren  ☐ verstehe ich nicht`  →

**2.06** In welchen Einträgen wird das Alter direkt erwähnt oder angedeutet?
  <sub>Herkunft: Umfrage (Tobias)</sub>

  `☐ ja  ☐ nein  ☐ umformulieren  ☐ verstehe ich nicht`  →

**2.07** Wie viele Suppliken zum Thema XY (z. B. defectus aetatis) gibt es im RG zum Zeitpunkt XY?
  <sub>Herkunft: Umfrage (Silas)</sub>

  `☐ ja  ☐ nein  ☐ umformulieren  ☐ verstehe ich nicht`  →

**2.08** Zu welchem Zeitpunkt war Albertus Stoghusen verstorben?
  <sub>Herkunft: Projektnotizen / GitHub · UUID: 3614072d</sub>

  `☐ ja  ☐ nein  ☐ umformulieren  ☐ verstehe ich nicht`  →

**2.09** Können in der Ontologie Kleriker identifiziert werden, die aufgrund fehlender Weihegrade, körperlicher Versehrtheit oder unehelicher Geburt einen päpstlichen Dispens beantragten?
  <sub>Herkunft: aus der Ontologie abgeleitet · UUID: aa40bc11</sub>
  <sub>Beispielantwort: Ja, die Register enthalten entsprechende Bittschriften (Suppliken) zur Dispensierung, etwa von Priestersöhnen oder von Männern mit physischen Defekten.</sub>

  `☐ ja  ☐ nein  ☐ umformulieren  ☐ verstehe ich nicht`  →

> **Was fehlt in Bereich 2?** Bitte hier eintragen:
>
> 

---

### Bereich 3 — Pfründen und Pfründenmarkt

*12 Fragen · 5 davon Kernfragen*

**3.01 ⭐** Welche Pfründen liegen in einer bestimmten Diözese?
  <sub>Herkunft: Gramsch 2014 · alte ID: C.3 · UUID: fe719283</sub>
  <sub>Beispielantwort: Pfarrei Herbsheim → Diözese Straßburg.</sub>
  <sub>Textstelle: S. 137 Anm. 13 — Roßler als presbyter der Straßburger Diözese; Pfarrei Herbsheim im Elsass nahe Uttenheim gelegen.</sub>

  `☐ ja  ☐ nein  ☐ umformulieren  ☐ verstehe ich nicht`  →

**3.02 ⭐** Welche Pfründentypen werden in den kurialen Briefregistern unterschieden?
  <sub>Herkunft: Gramsch 2014 · alte ID: C.1 · UUID: 3a9d5da3</sub>
  <sub>Beispielantwort: Pfarrei, Vikarie, Kanonikat, Propstei, Bistum, Dignität.</sub>
  <sub>Textstelle: S. 137 Anm. 13 — Pfarrei Herbsheim im Elsass als Streitobjekt der Tauschvereinbarung Corber/Roßler/Uttenheim. S. 139 Abs. 2 — Konrad Stolle als Vikar an St. Severi in Erfurt. S. 144 Abs. 2 — Propstei St. Marien Erfurt als Streitobjekt zwischen Bottim und Meckbach.</sub>

  `☐ ja  ☐ nein  ☐ umformulieren  ☐ verstehe ich nicht`  →

**3.03 ⭐** Welche Pfründen besaß Geistlicher XY, und in welchem Zeitraum? Ist er auch unter Ausschluss von Suppliken fassbar?
  <sub>Herkunft: Umfrage (Tobias)</sub>

  `☐ ja  ☐ nein  ☐ umformulieren  ☐ verstehe ich nicht`  →

**3.04 ⭐** Wie präsent sind preußische und livländische Pfründen auf dem Pfründenmarkt?
  <sub>Herkunft: Umfrage (Silas)</sub>

  `☐ ja  ☐ nein  ☐ umformulieren  ☐ verstehe ich nicht`  →

**3.05 ⭐** Zeichne die Entwicklung der Pfründen in der Diözese XY im Laufe der Jahrzehnte nach — Anzahl und Schätzsumme.
  <sub>Herkunft: Umfrage (Tobias)</sub>

  `☐ ja  ☐ nein  ☐ umformulieren  ☐ verstehe ich nicht`  →

**3.06** Um wie viele Pfründen stritt sich Johannes Helling und wo lagen diese geografisch?
  <sub>Herkunft: Gramsch 2014 S. 174</sub>

  `☐ ja  ☐ nein  ☐ umformulieren  ☐ verstehe ich nicht`  →

**3.07** Welche Personen sind als Antragsteller einer Annatenzahlung für eine bestimmte Pfründe verzeichnet?
  <sub>Herkunft: Gramsch 2014 · alte ID: D.9 · UUID: 9e9f7915</sub>
  <sub>Beispielantwort: Rudolf Roßler, 20 Gulden für Pfarrei Herbsheim.</sub>
  <sub>Textstelle: S. 137 Anm. 13 — Roßler zahlt 20 Gulden Annaten für die Pfarrei Herbsheim, von Gramsch verglichen mit dem Jahresgehalt eines Universitätsmagisters.</sub>

  `☐ ja  ☐ nein  ☐ umformulieren  ☐ verstehe ich nicht`  →

**3.08** Welche Personen sind in einer reifizierten *Pfründenbewerbung* als Supplikant verknüpft mit einem als verstorben angegebenen Vorbesitzer?
  <sub>Herkunft: Gramsch 2014 · alte ID: D.2 · UUID: 285d5d7f</sub>
  <sub>Beispielantwort: Hermann Ducker, Heinrich Pomert als Supplikanten für Pfründen Thomas Rodes (gest. 9. 1. 1453).</sub>
  <sub>Textstelle: S. 142–143 Anm. 35 — Albert Krummedieck supplizierte am 28. Februar 1453 in Rom um Pfründen Rodes; tags darauf folgten Hermann Ducker und Heinrich Pomert mit Suppliken um Lübecker und Verdener Pfründen Rodes (RG VI 74, 2159, 1990).</sub>

  `☐ ja  ☐ nein  ☐ umformulieren  ☐ verstehe ich nicht`  →

**3.09** Welche Personen wurden direkt aufeinanderfolgende Inhaber derselben Pfründe?
  <sub>Herkunft: Gramsch 2014 · alte ID: D.3 · UUID: 99fc0a09</sub>
  <sub>Beispielantwort: Konrad Abbenborg → Heinrich Lichtrick (bzw. Helling), Matthäus Ditmari, Nikolaus de Binschyt, Johannes Hedendorp (für die jeweils unterschiedlichen Pfründen Abbenborgs).</sub>
  <sub>Textstelle: S. 143 Anm. 36 — Abbenborg starb in Rom am 16. November 1447; noch am Todestag bzw. einen Tag später supplizierten je ein Kurialer pro Pfründe (Lichtrick/Helling: RG VI 1926; Ditmari: RG VI 4210; Binschyt: RG VI 4376; Hedendorp am 17. November: RG VI 3018), woraus Gramsch eine vorherige Absprache…</sub>

  `☐ ja  ☐ nein  ☐ umformulieren  ☐ verstehe ich nicht`  →

**3.10** Welche Pfründenwerte werden für die Kustodie am Basler Dom genannt?
  <sub>Herkunft: Schwarz 1991 S. 253</sub>

  `☐ ja  ☐ nein  ☐ umformulieren  ☐ verstehe ich nicht`  →

**3.11** In welchen Regesten wird die commenda erwähnt?
  <sub>Herkunft: Umfrage (Tobias)</sub>

  `☐ ja  ☐ nein  ☐ umformulieren  ☐ verstehe ich nicht`  →

**3.12** Welche Personen leisteten als Priester eine Annatenzahlung?
  <sub>Herkunft: Projektnotizen / GitHub · UUID: a6fc0ed9</sub>
  <sub>Beispielantwort: Hier sollten Personen zurückkommen, die tatsächlich genannt werden als Priester und als sie noch Priester waren eine Annatenzahlung machten.</sub>

  `☐ ja  ☐ nein  ☐ umformulieren  ☐ verstehe ich nicht`  →

> **Was fehlt in Bereich 3?** Bitte hier eintragen:
>
> 

---

### Bereich 4 — Ämter, Karriere, Kurie

*9 Fragen · 2 davon Kernfragen*

**4.01 ⭐** Welche kirchlichen und kurialen Ämter werden im Repertorium Germanicum genannt?
  <sub>Herkunft: Gramsch 2014 · alte ID: F.1 · UUID: 73c3a2c4</sub>
  <sub>Beispielantwort: Bischof, Propst, Dekan, Kanoniker, Pfarrer, Vikar, Offizial, Generalvikar, päpstlich delegierter Richter, Kaplan, Familiare, Kuriale, Rotaauditor, Audientiaprokurator, Zeremonienmeister, Ketzerinquisitor (*magister sa…</sub>
  <sub>Textstelle: S. 138 Abs. 4 — Rotaauditoren (Vordis, Hartung Molitoris sen.), Kanzleibedienstete (Hertnid, Massheim, A. Molitoris, Quentin, Rode). S. 139 Abs. 3 — päpstlicher Zeremonienmeister Burchardus. S. 140 Abs. 1 — Offizial, Generalvikar, päpstlich delegierter Richter; Audientiaprokurator (Durkheim). S. …</sub>

  `☐ ja  ☐ nein  ☐ umformulieren  ☐ verstehe ich nicht`  →

**4.02 ⭐** Suche alle Belege für die Karriere des Klerikers XY heraus.
  <sub>Herkunft: Umfrage (Tobias)</sub>

  `☐ ja  ☐ nein  ☐ umformulieren  ☐ verstehe ich nicht`  →

**4.03** An welchen Institutionen waren Geistliche als Kurialen tätig?
  <sub>Herkunft: Gramsch 2014 · alte ID: F.2 · UUID: 4d7a72de</sub>
  <sub>Beispielantwort: päpstliche Kanzlei, Rota Romana, Pönitentiarie, Audientia.</sub>
  <sub>Textstelle: S. 138 Abs. 4 — Kanzlei und Rota Romana als zentrale kuriale Behörden. S. 139 Abs. 3 — kuriale Tätigkeit als Karrieresprungbrett seit dem Schisma. S. 143 Abs. 1 — Audientiaprokuratur (Johannes von Durkheim).</sub>

  `☐ ja  ☐ nein  ☐ umformulieren  ☐ verstehe ich nicht`  →

**4.04** Welche Personen waren Mitglied der päpstlichen Kanzlei?
  <sub>Herkunft: Gramsch 2014 · alte ID: F.3 · UUID: 5e90ffd3</sub>
  <sub>Beispielantwort: Nikolaus Hertnid, Heinrich Massheim, Antonius Molitoris, Peter Quentin, Thomas Rode.</sub>
  <sub>Textstelle: S. 138 Abs. 4 — namentliche Aufzählung als Bedienstete der päpstlichen Kanzlei bzw. der Rota Romana.</sub>

  `☐ ja  ☐ nein  ☐ umformulieren  ☐ verstehe ich nicht`  →

**4.05** Welche Personen waren zugleich Mitglieder einer kurialen Behörde *und* Inhaber von Pfründen in mehr als einer Diözese?
  <sub>Herkunft: Gramsch 2014 · alte ID: F.4 · UUID: e9dfb1b4</sub>
  <sub>Beispielantwort: Johannes Helling (48 Pfründen, 17 Diözesen, Tätigkeit als Kurienprokurator).</sub>
  <sub>Textstelle: S. 138 Abs. 4 — Helling stritt zeitlebens um 48 Pfründen in 17 Diözesen bei subalterner Tätigkeit als Kurienprokurator; Anm. 18 verweist auf Vinckes Charakterisierung als „Auswuchs des Systems" und das Personenkatalog-Lemma in Gramsch 2003 Nr. 249.</sub>

  `☐ ja  ☐ nein  ☐ umformulieren  ☐ verstehe ich nicht`  →

**4.06** Finde Belegstellen zu öffentlichen Notaren im Zeitraum XY / im Gebiet XY.
  <sub>Herkunft: Umfrage (Tobias)</sub>

  `☐ ja  ☐ nein  ☐ umformulieren  ☐ verstehe ich nicht`  →

**4.07** Welche Kleriker gehörten zum Familiat (fam.) von Papst XY?
  <sub>Herkunft: Umfrage (Tobias)</sub>

  `☐ ja  ☐ nein  ☐ umformulieren  ☐ verstehe ich nicht`  →

**4.08** Welche päpstlichen Kollektoren waren im deutschen Sprachraum tätig?
  <sub>Herkunft: Umfrage (Silas)</sub>

  `☐ ja  ☐ nein  ☐ umformulieren  ☐ verstehe ich nicht`  →

**4.09** Für welche Personen wurde geschlussfolgert, dass sie ab einem Zeitpunkt eine Amtsinhaberschaft hatten?
  <sub>Herkunft: Projektnotizen / GitHub · UUID: 85d89681</sub>

  `☐ ja  ☐ nein  ☐ umformulieren  ☐ verstehe ich nicht`  →

> **Was fehlt in Bereich 4?** Bitte hier eintragen:
>
> 

---

### Bereich 5 — Studium und akademische Grade

*11 Fragen · 5 davon Kernfragen*

**5.01 ⭐** An welchen Universitäten haben die im Repertorium Germanicum verzeichneten Geistlichen studiert?
  <sub>Herkunft: Gramsch 2014 · alte ID: E.1 · UUID: de56c971</sub>
  <sub>Beispielantwort: Heidelberg, Erfurt, Leipzig, Siena, Bologna, Köln, Wien.</sub>
  <sub>Textstelle: S. 136 Anm. 10 — Lysuras Immatrikulationen in Heidelberg (1417), Erfurt (1423), Leipzig (1424); Promotion in Siena. S. 137 Abs. 2 — Hinweis auf RG-Belege zu Studienorten und Promotionen in Italien. S. 139 Anm. 20 — Eintrag Hartung Molitoris' in der Bologneser Matrikel der deutschen Nation.</sub>

  `☐ ja  ☐ nein  ☐ umformulieren  ☐ verstehe ich nicht`  →

**5.02 ⭐** An welchen Universitäten studierte Graf Georg von Mansfeld und welche akademischen Grade absolvierte er?
  <sub>Herkunft: Gramsch-Stehfest 2023 S. 169f.</sub>

  `☐ ja  ☐ nein  ☐ umformulieren  ☐ verstehe ich nicht`  →

**5.03 ⭐** Liste alle Artistenmagister im Zeitraum 1400–1410 mit ihren Herkunftsdiözesen auf.
  <sub>Herkunft: Gramsch-Stehfest 2023 S. 185</sub>

  `☐ ja  ☐ nein  ☐ umformulieren  ☐ verstehe ich nicht`  →

**5.04 ⭐** Gibt es Universitäten, die in einem bestimmten Zeitraum besonders häufig erwähnt werden?
  <sub>Herkunft: Umfrage (Tobias)</sub>

  `☐ ja  ☐ nein  ☐ umformulieren  ☐ verstehe ich nicht`  →

**5.05 ⭐** Wie häufig wird der Bildungsgrad bei einer Bepfründung mit genannt? Verändert sich der Anteil mit der Zeit?
  <sub>Herkunft: Umfrage (Tobias)</sub>

  `☐ ja  ☐ nein  ☐ umformulieren  ☐ verstehe ich nicht`  →

**5.06** An welchen Orten studierten die Graduierten der dilecti Graf Ulrichs V. von Württemberg?
  <sub>Herkunft: Gramsch-Stehfest 2025 (Tübingen) · UUID: c4cdddb4</sub>

  `☐ ja  ☐ nein  ☐ umformulieren  ☐ verstehe ich nicht`  →

**5.07** Liste alle Namen derer auf, die zur Zeit des Pontifikats Sixtus IV. den Abschluss des magister artium besitzen.
  <sub>Herkunft: Gramsch-Stehfest 2023 S. 167</sub>

  `☐ ja  ☐ nein  ☐ umformulieren  ☐ verstehe ich nicht`  →

**5.08** Liste die Personen mit ihren akademischen Graden auf, die im Rotulus des Königs Christian I. von Dänemark genannt werden.
  <sub>Herkunft: Gramsch-Stehfest 2023 S. 173</sub>

  `☐ ja  ☐ nein  ☐ umformulieren  ☐ verstehe ich nicht`  →

**5.09** Welche Personen erwarben einen Doktorgrad an einer italienischen Universität?
  <sub>Herkunft: Gramsch 2014 · alte ID: E.2 · UUID: 41f9f3f5</sub>
  <sub>Beispielantwort: Johannes von Lysura — *decretorum doctor* in Siena.</sub>
  <sub>Textstelle: S. 136 Abs. 1; Anm. 10 — Lysura/Hoffmann als *decretorum doctor* in Siena belegt durch RG IV 2031.</sub>

  `☐ ja  ☐ nein  ☐ umformulieren  ☐ verstehe ich nicht`  →

**5.10** Erfasse den Karriereweg des Absolventen XY der Universität XY.
  <sub>Herkunft: Umfrage (Tobias)</sub>

  `☐ ja  ☐ nein  ☐ umformulieren  ☐ verstehe ich nicht`  →

**5.11** Suche alle Einträge heraus, in denen die Universität XY benannt wird bzw. es um das Konzil XY geht.
  <sub>Herkunft: Umfrage (Tobias)</sub>

  `☐ ja  ☐ nein  ☐ umformulieren  ☐ verstehe ich nicht`  →

> **Was fehlt in Bereich 5?** Bitte hier eintragen:
>
> 

---

### Bereich 6 — Institutionen: kirchlich und weltlich

*28 Fragen · 22 davon Kernfragen*

**6.01 ⭐** Welche Anhaltspunkte ergeben sich für eine Gegnerschaft der Stadt Ulm mit der Abtei Reichenau unter Eugen IV.?
  <sub>Herkunft: Schwarz 1991 S. 258</sub>

  `☐ ja  ☐ nein  ☐ umformulieren  ☐ verstehe ich nicht`  →

**6.02 ⭐** Welche Stiftskirchen werden unter dem Pontifikat Eugen IV. (1431–1447) errichtet?
  <sub>Herkunft: Schwarz 1991 S. 259–261</sub>

  `☐ ja  ☐ nein  ☐ umformulieren  ☐ verstehe ich nicht`  →

**6.03 ⭐** In welchem begrifflichen Zusammenhängen wird die Abkürzung hosp. verwendet?
  <sub>Herkunft: Germania Sacra (HisQu-Wikibase) · UUID: 25796ffd</sub>

  `☐ ja  ☐ nein  ☐ umformulieren  ☐ verstehe ich nicht`  →

**6.04 ⭐** Welche Informationen gibt es im RG zum Kollegiatstift St. Maria, Wurzen?
  <sub>Herkunft: Germania Sacra (HisQu-Wikibase) · UUID: 85804683</sub>

  `☐ ja  ☐ nein  ☐ umformulieren  ☐ verstehe ich nicht`  →

**6.05 ⭐** Welche kirchlichen Institutionen werden am häufigsten genannt?
  <sub>Herkunft: Germania Sacra (HisQu-Wikibase) · UUID: 8d19cd32</sub>

  `☐ ja  ☐ nein  ☐ umformulieren  ☐ verstehe ich nicht`  →

**6.06 ⭐** Welche kirchlichen Institutionen werden im RG erwähnt?
  <sub>Herkunft: Germania Sacra (HisQu-Wikibase)</sub>

  `☐ ja  ☐ nein  ☐ umformulieren  ☐ verstehe ich nicht`  →

**6.07 ⭐** Finde alle Belege, die von der Verteilung von Kirchenpatrozinien in der Diözese Osnabrück handeln.
  <sub>Herkunft: Umfrage (Tobias)</sub>

  `☐ ja  ☐ nein  ☐ umformulieren  ☐ verstehe ich nicht`  →

**6.08 ⭐** In welchen Einträgen ist die Observanz explizit erfassbar? Wie gestaltet sich ihre chronologische und raumspezifische Verteilung, und gibt es Häufungen in einzelnen Diözesen?
  <sub>Herkunft: Umfrage (Tobias)</sub>

  `☐ ja  ☐ nein  ☐ umformulieren  ☐ verstehe ich nicht`  →

**6.09 ⭐** In welchen Regesten schlagen sich monastische Reformbewegungen nieder?
  <sub>Herkunft: Umfrage (Tobias)</sub>

  `☐ ja  ☐ nein  ☐ umformulieren  ☐ verstehe ich nicht`  →

**6.10 ⭐** Wann wird die geistliche Institution XY zum ersten Mal erwähnt?
  <sub>Herkunft: Umfrage (Tobias)</sub>

  `☐ ja  ☐ nein  ☐ umformulieren  ☐ verstehe ich nicht`  →

**6.11 ⭐** Welche Informationen gibt es zu Pfarrern, Patrozinien, Altären, Vikarien etc. im Gebiet der ev.-luth. Landeskirche Hannovers?
  <sub>Herkunft: Umfrage (Tobias)</sub>

  `☐ ja  ☐ nein  ☐ umformulieren  ☐ verstehe ich nicht`  →

**6.12 ⭐** Welche Pfarrkirchen sind in der Diözese XY nachweisbar?
  <sub>Herkunft: Umfrage (Tobias)</sub>

  `☐ ja  ☐ nein  ☐ umformulieren  ☐ verstehe ich nicht`  →

**6.13 ⭐** Welche Verbindungen bestehen zwischen der Stadt Rinteln und der Kurie?
  <sub>Herkunft: Umfrage (Silas)</sub>

  `☐ ja  ☐ nein  ☐ umformulieren  ☐ verstehe ich nicht`  →

**6.14 ⭐** Welches Patrozinium hatte Kirche XY im 15. Jahrhundert?
  <sub>Herkunft: Umfrage (Silas)</sub>

  `☐ ja  ☐ nein  ☐ umformulieren  ☐ verstehe ich nicht`  →

**6.15 ⭐** Welche Pfarrkirchen werden im RG auch als Stiftskirchen genannt?
  <sub>Herkunft: Projektnotizen / GitHub · UUID: 2ca963c7</sub>

  `☐ ja  ☐ nein  ☐ umformulieren  ☐ verstehe ich nicht`  →

**6.16 ⭐** Welche Pfründen werden einer Institution inkorporiert?
  <sub>Herkunft: Projektnotizen / GitHub · UUID: f626fc17</sub>

  `☐ ja  ☐ nein  ☐ umformulieren  ☐ verstehe ich nicht`  →

**6.17 ⭐** In welcher übergeordneten Institution liegt eine Institution, und wie sieht die vollständige Verschachtelung aus?
  <sub>Herkunft: aus der Ontologie abgeleitet · alte ID: A / K1</sub>

  `☐ ja  ☐ nein  ☐ umformulieren  ☐ verstehe ich nicht`  →

**6.18 ⭐** Wann wird einer Institution etwas gewährt, wann einer Personengruppe, wann einer für sie handelnden Person?
  <sub>Herkunft: aus der Ontologie abgeleitet · alte ID: A / L2</sub>

  `☐ ja  ☐ nein  ☐ umformulieren  ☐ verstehe ich nicht`  →

**6.19 ⭐** Welche Institutionen werden in einem Regest genannt, und um welche konkrete Institution handelt es sich jeweils?
  <sub>Herkunft: aus der Ontologie abgeleitet · alte ID: A / I1</sub>

  `☐ ja  ☐ nein  ☐ umformulieren  ☐ verstehe ich nicht`  →

**6.20 ⭐** Welche Lesart einer Abkürzung ist gemeint, wie sicher ist sie, und welche konkurrierenden Lesarten gibt es?
  <sub>Herkunft: aus der Ontologie abgeleitet · alte ID: A / I3</sub>

  `☐ ja  ☐ nein  ☐ umformulieren  ☐ verstehe ich nicht`  →

**6.21 ⭐** Wie wird eine Pfründe verortet, wenn Institution oder Ort im Text fehlen?
  <sub>Herkunft: aus der Ontologie abgeleitet · alte ID: A / K4</sub>

  `☐ ja  ☐ nein  ☐ umformulieren  ☐ verstehe ich nicht`  →

**6.22 ⭐** Worauf bezieht sich eine Kurzform wie „d. eccl.“ — welche zuvor genannte Institution ist gemeint?
  <sub>Herkunft: aus der Ontologie abgeleitet · alte ID: A / I2</sub>

  `☐ ja  ☐ nein  ☐ umformulieren  ☐ verstehe ich nicht`  →

**6.23** Liste die Naturkatastrophen unter dem Pontifikat Eugen IV. auf, die kirchliche Institutionen beschädigten.
  <sub>Herkunft: Schwarz 1991 S. 262</sub>

  `☐ ja  ☐ nein  ☐ umformulieren  ☐ verstehe ich nicht`  →

**6.24** Wer beantragt die Inkorporation von Pfründen in eine Institution und wer wird der Exekutor?
  <sub>Herkunft: Projektnotizen / GitHub · UUID: bd0ed06a</sub>

  `☐ ja  ☐ nein  ☐ umformulieren  ☐ verstehe ich nicht`  →

**6.25** An welchen Vorgängen ist eine Institution beteiligt, und in welcher Rolle?
  <sub>Herkunft: aus der Ontologie abgeleitet · alte ID: A / L1</sub>

  `☐ ja  ☐ nein  ☐ umformulieren  ☐ verstehe ich nicht`  →

**6.26** Mit welchen Normdatensätzen ist eine Institution identifiziert, und aufgrund welchen Kriteriums?
  <sub>Herkunft: aus der Ontologie abgeleitet · alte ID: A / I6</sub>

  `☐ ja  ☐ nein  ☐ umformulieren  ☐ verstehe ich nicht`  →

**6.27** Welche Häuser eines Ordens sind bezeugt, und wo?
  <sub>Herkunft: aus der Ontologie abgeleitet · alte ID: A / K6</sub>

  `☐ ja  ☐ nein  ☐ umformulieren  ☐ verstehe ich nicht`  →

**6.28** Welche Institutionen bleiben unidentifiziert — geordnet danach, wie viel an ihnen hängt?
  <sub>Herkunft: aus der Ontologie abgeleitet · alte ID: A / I5</sub>

  `☐ ja  ☐ nein  ☐ umformulieren  ☐ verstehe ich nicht`  →

> **Was fehlt in Bereich 6?** Bitte hier eintragen:
>
> 

---

### Bereich 7 — Ablass und Privilegien

*13 Fragen · 4 davon Kernfragen*

**7.01 ⭐** Welche Arten von Ablässen gibt es?
  <sub>Herkunft: Projektnotizen / GitHub · UUID: cea1b1df</sub>
  <sub>Beispielantwort: Vollständiger Plenarablass, Teilablass, unbestimmter Ablass?</sub>

  `☐ ja  ☐ nein  ☐ umformulieren  ☐ verstehe ich nicht`  →

**7.02 ⭐** Wer ist Empfänger eines Ablasses?
  <sub>Herkunft: Projektnotizen / GitHub · UUID: 5767e79a</sub>

  `☐ ja  ☐ nein  ☐ umformulieren  ☐ verstehe ich nicht`  →

**7.03 ⭐** Wer ist der Petent einer Bitte um ein Ablassprivileg?
  <sub>Herkunft: Projektnotizen / GitHub · UUID: 281f5e99</sub>
  <sub>Beispielantwort: Die Kirche St. Marien in Bamberg samt Kirchenvorstand</sub>

  `☐ ja  ☐ nein  ☐ umformulieren  ☐ verstehe ich nicht`  →

**7.04 ⭐** Wie hat sich der Geldbedarf einer Institution auf die Gewährung und Dimensionen der Ablassprivilegien ausgewirkt?
  <sub>Herkunft: Projektnotizen / GitHub · UUID: 477b4651</sub>

  `☐ ja  ☐ nein  ☐ umformulieren  ☐ verstehe ich nicht`  →

**7.05** Unter welchen Bedingungen wird ein Ablass vergeben?
  <sub>Herkunft: Projektnotizen / GitHub · UUID: 9e1060e1</sub>

  `☐ ja  ☐ nein  ☐ umformulieren  ☐ verstehe ich nicht`  →

**7.06** Welche Höhe hat der durch das Ablassprivileg verursachte Ablass?
  <sub>Herkunft: Projektnotizen / GitHub · UUID: 7e40e985</sub>
  <sub>Beispielantwort: 1 Jahr und 40 Tage</sub>

  `☐ ja  ☐ nein  ☐ umformulieren  ☐ verstehe ich nicht`  →

**7.07** Welche beantragte Dauer hat das Ablassprivileg?
  <sub>Herkunft: Projektnotizen / GitHub · UUID: 1fd44f4a</sub>
  <sub>Beispielantwort: 7 Jahre</sub>

  `☐ ja  ☐ nein  ☐ umformulieren  ☐ verstehe ich nicht`  →

**7.08** Welche bewilligte Dauer hat das Ablassprivileg?
  <sub>Herkunft: Projektnotizen / GitHub · UUID: ea2bbbcb</sub>
  <sub>Beispielantwort: 3 Jahre (häufig niedriger als die beantragte Dauer)</sub>

  `☐ ja  ☐ nein  ☐ umformulieren  ☐ verstehe ich nicht`  →

**7.09** Welchen Typ haben Entitäten die Ablassprivilegien erhalten?
  <sub>Herkunft: Projektnotizen / GitHub · UUID: 68f8c408</sub>
  <sub>Beispielantwort: Institution</sub>

  `☐ ja  ☐ nein  ☐ umformulieren  ☐ verstehe ich nicht`  →

**7.10** Wer darf ein Ablassprivileg ausstellen?
  <sub>Herkunft: Projektnotizen / GitHub · UUID: b668f840</sub>
  <sub>Beispielantwort: Der Papst</sub>

  `☐ ja  ☐ nein  ☐ umformulieren  ☐ verstehe ich nicht`  →

**7.11** Wie kommt es zu den Unterschieden zwischen dem Beantragten und dem bewilligten Ablass?
  <sub>Herkunft: Projektnotizen / GitHub · UUID: 76ccd39d</sub>

  `☐ ja  ☐ nein  ☐ umformulieren  ☐ verstehe ich nicht`  →

**7.12** Wie sind die Unterschiede der beantragten und bewilligten Dauer der Ablässe zustandegekommen?
  <sub>Herkunft: Projektnotizen / GitHub · UUID: 027c85a6</sub>

  `☐ ja  ☐ nein  ☐ umformulieren  ☐ verstehe ich nicht`  →

**7.13** Zu welchem Ablassprivileg ist der ad-instar-Ablassprivileg gleich?
  <sub>Herkunft: Projektnotizen / GitHub · UUID: 6c65330c</sub>
  <sub>Beispielantwort: Berühmte Kirche</sub>

  `☐ ja  ☐ nein  ☐ umformulieren  ☐ verstehe ich nicht`  →

> **Was fehlt in Bereich 7?** Bitte hier eintragen:
>
> 

---

### Bereich 8 — Netzwerke, Patronage, Umfeld

*16 Fragen · 2 davon Kernfragen*

**8.01 ⭐** Welche Arten sozialer Beziehungen zwischen Geistlichen werden im Quellenmaterial erkennbar?
  <sub>Herkunft: Gramsch 2014 · alte ID: G.1 · UUID: 08d1468d</sub>
  <sub>Beispielantwort: Verwandtschaft, Landsmannschaft, Lehrer-Schüler, Patron-Klient, Pfründenkonkurrenz, Cliquenkooperation, Vertrauensbeziehungen (Annatenverbürgung, Prokuratorentätigkeit).</sub>
  <sub>Textstelle: S. 141 Abs. 2 — Auflistung der prägenden Bezüge: familiäre Abstammung, landsmannschaftliche Gegebenheiten, Universitäts- und Institutionenzugehörigkeit, Beziehungen zu Fürstenhöfen oder Kurie, Kooperation und Konkurrenz mit anderen Klerikern. S. 145 Abs. 3 — Vertrauen als Voraussetzung für Kooper…</sub>

  `☐ ja  ☐ nein  ☐ umformulieren  ☐ verstehe ich nicht`  →

**8.02 ⭐** Lässt sich abfragen, ob ein Pfründenbewerber in einem Abhängigkeitsverhältnis zu einem Kardinal, Fürsten oder einer Stadt stand?
  <sub>Herkunft: aus der Ontologie abgeleitet · UUID: 4fe56702</sub>
  <sub>Beispielantwort: Ja, Statusangaben wie „Bediensteter“ (familiaris) oder „Günstling“ (dilectus) wurden in den Suppliken minutiös deklariert, um Prärogativen bei der Gunstvergabe zu sichern.</sub>

  `☐ ja  ☐ nein  ☐ umformulieren  ☐ verstehe ich nicht`  →

**8.03** Gibt es Überschneidungen der im Zusammenhang mit Francesco Gonzaga genannten Personen, zu denen die im Zusammenhang mit Herzog Sigismund von Tirol genannt werden?
  <sub>Herkunft: Gramsch-Stehfest 2025 (Tübingen) · UUID: 7f83c9ec</sub>

  `☐ ja  ☐ nein  ☐ umformulieren  ☐ verstehe ich nicht`  →

**8.04** Liste alle Personen auf, die als dilectus des Grafen Ulrich V. von Württemberg genannt werden.
  <sub>Herkunft: Gramsch-Stehfest 2025 (Tübingen) · UUID: 0f243afc</sub>

  `☐ ja  ☐ nein  ☐ umformulieren  ☐ verstehe ich nicht`  →

**8.05** Liste alle Personen auf, die im Umfeld Kardinals Francesco Gonzaga genannt werden.
  <sub>Herkunft: Gramsch-Stehfest 2025 (Tübingen) · UUID: d3a878a6</sub>

  `☐ ja  ☐ nein  ☐ umformulieren  ☐ verstehe ich nicht`  →

**8.06** Liste alle Personen auf, die im Zusammenhang mit Burchard Regis genannt werden.
  <sub>Herkunft: Gramsch-Stehfest 2025 (Tübingen) · UUID: c318833c</sub>

  `☐ ja  ☐ nein  ☐ umformulieren  ☐ verstehe ich nicht`  →

**8.07** Nenne Kookkurenzen in Quellen von der Stadt Tübingen und Eberhard im Bart.
  <sub>Herkunft: Gramsch-Stehfest 2025 (Tübingen) · UUID: dfa657c8</sub>

  `☐ ja  ☐ nein  ☐ umformulieren  ☐ verstehe ich nicht`  →

**8.08** Welche Personen aus derselben Region studierten an derselben Universität?
  <sub>Herkunft: Gramsch 2014 · alte ID: G.3 · UUID: b7542709</sub>
  <sub>Beispielantwort: Erfurter „Einflussgruppen", landsmannschaftlich strukturiert.</sub>
  <sub>Textstelle: S. 142 Abs. 1 — Beobachtung informeller, landsmannschaftlich geprägter „Einflussgruppen" an der Erfurter Universität, mehrjährzehntelange Kontinuität; Anm. 34 verweist auf Gramsch 2003, Kap. 2.3.b, S. 167–173.</sub>

  `☐ ja  ☐ nein  ☐ umformulieren  ☐ verstehe ich nicht`  →

**8.09** Welche Personen erscheinen im Umfeld Ludwigs von Freiburg?
  <sub>Herkunft: Gramsch-Stehfest 2025 (Tübingen) · UUID: 6f1cfd33</sub>
  <sub>Beispielantwort: Ulrich V. von Württemberg; Herzog Sigismund von Tirol</sub>

  `☐ ja  ☐ nein  ☐ umformulieren  ☐ verstehe ich nicht`  →

**8.10** Welche Personen sind durch verwandtschaftliche Beziehungen mit einer gegebenen Person verbunden?
  <sub>Herkunft: Gramsch 2014 · alte ID: G.2 · UUID: bf80e1c4</sub>
  <sub>Beispielantwort: Familie von Goch (rheinisch, mit zahlreichen Pfründen im mitteldeutschen Raum, Bischof von Naumburg 1409–1422); Bruder des Cusanus als Supplikant.</sub>
  <sub>Textstelle: S. 143 Anm. 39 — die rheinische Familie von Goch besetzte im 14./15. Jahrhundert zahlreiche Pfründen in Mitteldeutschland und stellte 1409–1422 den Bischof von Naumburg (Verweis auf Gramsch 2008). S. 144 Anm. 44 — bei der Aufteilung der Pfründen Jakob Ruschs am 2. Mai 1450 supplizierte unter ande…</sub>

  `☐ ja  ☐ nein  ☐ umformulieren  ☐ verstehe ich nicht`  →

**8.11** Welche Personen treten gemeinsam in einer reifizierten *Annatenverbürgung* als Bürgen auf?
  <sub>Herkunft: Gramsch 2014 · alte ID: G.11 · UUID: d0178e58</sub>
  <sub>Beispielantwort: Vertrauenspartner bei Annatenzahlungen (vgl. Anm. 48 zu Geldhäusern und persönlichen Bürgen).</sub>
  <sub>Textstelle: S. 146 Anm. 48 — Annatenverbürgungen und -zahlungen im 15. Jahrhundert zumeist persönlich durch Geistliche; Geldhäuser wie die Medici und della Casa erst Ende des 15. Jahrhunderts vermehrt als Finanzmakler; Verweis auf Weissen 2010.</sub>

  `☐ ja  ☐ nein  ☐ umformulieren  ☐ verstehe ich nicht`  →

**8.12** Welche Personen waren Klienten desselben weltlichen oder geistlichen Patrons?
  <sub>Herkunft: Gramsch 2014 · alte ID: G.4 · UUID: f688ba28</sub>
  <sub>Beispielantwort: drei Bedienstete des Trierer Erzbischofs als Supplikanten für die Pfründen des verstorbenen Kanzlers Jakob Rusch von Linz.</sub>
  <sub>Textstelle: S. 144 Anm. 44 — Aufteilung der fünf Pfründen Jakob Ruschs am 2. Mai 1450 unter drei Trierer erzbischöflichen Bediensteten, einem Bruder des Cusanus und einem Kurialen, mit Heinrich Kalteisen OP als ebenfalls beteiligter Person (RG VI 2748, 2998, 3297, 4507, 5698).</sub>

  `☐ ja  ☐ nein  ☐ umformulieren  ☐ verstehe ich nicht`  →

**8.13** Welche der Personen im Umfeld des Grafen Ulrich V. von Württemberg treten als dilecti anderer Machthaber auf?
  <sub>Herkunft: Gramsch-Stehfest 2025 (Tübingen) · UUID: 5e2c41b5</sub>

  `☐ ja  ☐ nein  ☐ umformulieren  ☐ verstehe ich nicht`  →

**8.14** Welche der dilecti des Grafen Ulrich V. von Württemberg treten als dilecti anderer Machthaber auf?
  <sub>Herkunft: Gramsch-Stehfest 2025 (Tübingen) · UUID: c9a55027</sub>
  <sub>Beispielantwort: Ludwig von Freiberg als dilectus Graf Ulrichs V. von Württemberg und Herzog Sigismund von Tirol</sub>

  `☐ ja  ☐ nein  ☐ umformulieren  ☐ verstehe ich nicht`  →

**8.15** Welche Personen treten als Familiaren von Papst/Kardinal XY auf?
  <sub>Herkunft: Umfrage (Silas)</sub>

  `☐ ja  ☐ nein  ☐ umformulieren  ☐ verstehe ich nicht`  →

**8.16** Wer gehört zum Netzwerk des Heinrich Urdemann?
  <sub>Herkunft: Umfrage (Silas)</sub>

  `☐ ja  ☐ nein  ☐ umformulieren  ☐ verstehe ich nicht`  →

> **Was fehlt in Bereich 8?** Bitte hier eintragen:
>
> 

---

### Bereich 9 — Raum und Zeit

*14 Fragen · 4 davon Kernfragen*

**9.01 ⭐** Welche geographischen Einheiten (Diözesen, Städte, Regionen, Universitätsstandorte) werden im Repertorium Germanicum erfasst?
  <sub>Herkunft: Gramsch 2014 · alte ID: I.1 · UUID: bbf8fd9b</sub>
  <sub>Beispielantwort: Rom, Erfurt, Heidelberg, Lieser, Magdeburg, Lübeck, Verden, Basel, Trier, Straßburg, Naumburg.</sub>
  <sub>Textstelle: S. 136 Anm. 10 (Universitäten Heidelberg, Erfurt, Leipzig; Herkunftsort Lieser an der Mosel). S. 138 Abs. 4 (Diözesenliste Bremen–Trient–Konstanz–Breslau). S. 139 Abs. 2 (Erfurt–Rom). S. 142–143 Anm. 35 (Magdeburg, Lübeck, Verden, Basel).</sub>

  `☐ ja  ☐ nein  ☐ umformulieren  ☐ verstehe ich nicht`  →

**9.02 ⭐** Welche im Repertorium Germanicum verzeichneten Suppliken stammen aus einem bestimmten Pontifikat?
  <sub>Herkunft: Gramsch 2014 · alte ID: I.6 · UUID: 34c79a7e</sub>
  <sub>Beispielantwort: Suppliken in RG V → Pontifikat Eugens IV.</sub>
  <sub>Textstelle: S. 134 Anm. 1 — RG-Bände entsprechend Pontifikaten organisiert; Band V umfasst Eugen IV. (Verweis auf Gramsch 2006). Belegstellen wie RG V 6085 (S. 136 Anm. 11) oder RG V 1865/1088 (S. 141 Anm. 28–29) gehören entsprechend zu diesem Pontifikat.</sub>

  `☐ ja  ☐ nein  ☐ umformulieren  ☐ verstehe ich nicht`  →

**9.03 ⭐** Suche alle Einträge aus der Diözese XY sowie aus den benachbarten Diözesen heraus.
  <sub>Herkunft: Umfrage (Tobias)</sub>

  `☐ ja  ☐ nein  ☐ umformulieren  ☐ verstehe ich nicht`  →

**9.04 ⭐** Welcher Zeitrechnung folgt ein mit einem Regest assoziiertes Datum?
  <sub>Herkunft: Projektnotizen / GitHub · UUID: bd24d644</sub>

  `☐ ja  ☐ nein  ☐ umformulieren  ☐ verstehe ich nicht`  →

**9.05** An welchen Daten ist Ulrich Wirtemberger an der Kurie nachgewiesen?
  <sub>Herkunft: Gramsch-Stehfest 2025 (Tübingen) · UUID: fafc050e</sub>

  `☐ ja  ☐ nein  ☐ umformulieren  ☐ verstehe ich nicht`  →

**9.06** Aus welchem Pontifikat stammt eine bestimmte Belegstelle?
  <sub>Herkunft: Gramsch 2014 · alte ID: H.2 · UUID: 260a03c8</sub>
  <sub>Beispielantwort: RG IV (Pontifikat Eugens IV.) für Johannes von Lysura; RG VIII für Christoph von Uttenheim.</sub>
  <sub>Textstelle: S. 134 Anm. 1 — Bandzählung des RG, zuletzt Band V (Eugen IV.) gemäß Gramsch 2006. S. 136 Anm. 10 — Lysura belegt in RG IV 2031 (Pontifikat Eugens IV.). S. 137 Anm. 13 — Uttenheim belegt in RG VIII 5154 (Pius II.).</sub>

  `☐ ja  ☐ nein  ☐ umformulieren  ☐ verstehe ich nicht`  →

**9.07** Welche Personen supprimieren am bzw. um den 4. Mai 1474 an den Papst?
  <sub>Herkunft: Gramsch-Stehfest 2025 (Tübingen) · UUID: caf8a74c</sub>
  <sub>Textstelle: u.a. Urlich V. von Württemberg; Eberhard im Bart</sub>

  `☐ ja  ☐ nein  ☐ umformulieren  ☐ verstehe ich nicht`  →

**9.08** Welche Personen unternahmen reifizierte *Romreisen*?
  <sub>Herkunft: Gramsch 2014 · alte ID: I.2 · UUID: c9d72625</sub>
  <sub>Beispielantwort: Konrad Stolle (Erfurt → Rom, 1477).</sub>
  <sub>Textstelle: S. 139 Abs. 2 — Konrad Stolle, einfacher Vikar an St. Severi in Erfurt, reist im Winter durch verschneite Gebirge nach Rom, um Pfründenangelegenheiten und städtische Aufträge zu erledigen; Anm. 21 datiert die Reise auf 1477 (Thiele 1900, S. 374).</sub>

  `☐ ja  ☐ nein  ☐ umformulieren  ☐ verstehe ich nicht`  →

**9.09** Zu welchen Daten wird im RG behauptet, dass Burchard Regis persönlich an der päpstlichen Kurie gewesen sei?
  <sub>Herkunft: Gramsch-Stehfest 2025 (Tübingen) · UUID: c804b816</sub>

  `☐ ja  ☐ nein  ☐ umformulieren  ☐ verstehe ich nicht`  →

**9.10** Gib mir alle Einträge, in denen eine Benefizienvergabe in sprachlichen Mischgebieten stattfand.
  <sub>Herkunft: Umfrage (Tobias)</sub>

  `☐ ja  ☐ nein  ☐ umformulieren  ☐ verstehe ich nicht`  →

**9.11** Gibt es päpstliche Gnadenakte oder Mandate für Empfänger in Livland/Estland/Kurland aus den Jahren 1484–1494?
  <sub>Herkunft: Umfrage (Tobias)</sub>

  `☐ ja  ☐ nein  ☐ umformulieren  ☐ verstehe ich nicht`  →

**9.12** Hielt sich der Geistliche XY im Laufe seines Lebens an der römischen Kurie auf? (fam.)
  <sub>Herkunft: Umfrage (Tobias)</sub>

  `☐ ja  ☐ nein  ☐ umformulieren  ☐ verstehe ich nicht`  →

**9.13** Im Zusammenhang mit welchen Orten steht eine Person?
  <sub>Herkunft: Projektnotizen / GitHub · UUID: 0423b12e</sub>
  <sub>Beispielantwort: Diözese Metz</sub>

  `☐ ja  ☐ nein  ☐ umformulieren  ☐ verstehe ich nicht`  →

**9.14** Welchen geografischen und zeitlichen Raum umfasst das Sachgebiet des Repertorium Germanicum?
  <sub>Herkunft: Projektnotizen / GitHub · UUID: e9a31918</sub>
  <sub>Beispielantwort: Das Deutsche Reich, seine Diözesen und Territorien vom Beginn des Großen Schismas im Jahr 1378 bis zur Reformation.</sub>

  `☐ ja  ☐ nein  ☐ umformulieren  ☐ verstehe ich nicht`  →

> **Was fehlt in Bereich 9?** Bitte hier eintragen:
>
> 

---

### Bereich 10 — Quellenkritik, Widersprüche, Belege

*8 Fragen · 1 davon Kernfragen*

**10.01 ⭐** Welche Widersprüche gibt es zwischen den Behauptungen im RG und der historischen Realität (in einer externen Quelle)?
  <sub>Herkunft: Projektnotizen / GitHub · UUID: a6d5d587</sub>

  `☐ ja  ☐ nein  ☐ umformulieren  ☐ verstehe ich nicht`  →

**10.02** Welche Quellengattungen werden im Repertorium Germanicum erfasst?
  <sub>Herkunft: Gramsch 2014 · alte ID: H.1 · UUID: 8056578e</sub>
  <sub>Beispielantwort: päpstliche Briefeingangs- und -ausgangsregister, Suppliken, Kameralakten, Annatenverzeichnisse.</sub>
  <sub>Textstelle: S. 133 Abs. 1 — RG-Definition mit Bezug auf päpstliche Register und Kameralakten, Personen, Kirchen und Orte des deutschen Reiches vom Beginn des Schismas bis zur Reformation. S. 134 Abs. 2 — Charakterisierung der Briefeingangs- und -ausgangsregister als repräsentativer Ausschnitt des kurialen Br…</sub>

  `☐ ja  ☐ nein  ☐ umformulieren  ☐ verstehe ich nicht`  →

**10.03** Welche Regesten haben Nikolaus von Kues als Akteur?
  <sub>Herkunft: Gramsch 2014 S. 169</sub>

  `☐ ja  ☐ nein  ☐ umformulieren  ☐ verstehe ich nicht`  →

**10.04** Welche Bücher gehörten zur Bibliothek des Heinrich Urdemann, die er der Stadt Bocholt vermachte?
  <sub>Herkunft: Umfrage (Silas)</sub>

  `☐ ja  ☐ nein  ☐ umformulieren  ☐ verstehe ich nicht`  →

**10.05** Welche Regesten dokumentieren eine Reform des Kirchenrechts (z. B. „non obstante constitutione“)?
  <sub>Herkunft: Umfrage (Tobias)</sub>

  `☐ ja  ☐ nein  ☐ umformulieren  ☐ verstehe ich nicht`  →

**10.06** Was impliziert die Äußerung "et uxor"?
  <sub>Herkunft: Projektnotizen / GitHub · UUID: 65c572a1</sub>
  <sub>Textstelle: Colinus Voginelet et uxor Margarita Meten. dioc. rem. plen. 17 nov. 1379 A 223 91.</sub>

  `☐ ja  ☐ nein  ☐ umformulieren  ☐ verstehe ich nicht`  →

**10.07** Welche Aussagen und Folgerungen müssten nach finden einer falschen Datierung eines Regestes ebenfalls in Frage gestellt werden?
  <sub>Herkunft: Projektnotizen / GitHub · UUID: 397cf0aa</sub>
  <sub>Beispielantwort: Wenn für z.B. einen Ablass ein falsches Datum angegeben ist, sind ja auch Folgerungen wie, dass eine referenzierte Person zu diesem Datum am Leben war, und alles was man wiederum daraus folgert, falsch. Das müssen wir…</sub>

  `☐ ja  ☐ nein  ☐ umformulieren  ☐ verstehe ich nicht`  →

**10.08** Welche Petentenviten/Regesten sind nach weichen/harten Kriterien ähnlich?
  <sub>Herkunft: Projektnotizen / GitHub · UUID: 116672d5</sub>

  `☐ ja  ☐ nein  ☐ umformulieren  ☐ verstehe ich nicht`  →

> **Was fehlt in Bereich 10?** Bitte hier eintragen:
>
> 

---
# Teil II — Modellierungsfragen

*Für das Ontologie-Team. Historiker:innen müssen diesen Teil nicht bearbeiten.*

Diese Fragen sind keine Kompetenzfragen im eigentlichen Sinn: Sie fragen nicht, was das System
beantworten soll, sondern wie etwas ontologisch zu fassen ist. Sie stehen hier, weil sie in der
Fragendatenbank mitgeführt werden und nicht verloren gehen sollen — aber sie gehören nicht in
denselben Prüfvorgang.

Die meisten sind gegen BFO formuliert. Das Projekt hat sich in den Unterlagen für eine Anbindung an
**CIDOC-CRM** ausgesprochen. Bevor diese Fragen beantwortet werden, ist zu klären, ob sie auf
CIDOC umgestellt oder als Parallelspur geführt werden sollen.

Bei zweien lohnt trotzdem eine historische Einschätzung; sie sind zusätzlich als E7 unter den
offenen Entscheidungen aufgeführt.

**M01** Ist eine im Repertorium Germanicum erwähnte Person als Instanz von BFO `object` (BFO:0000040, material entity) zu modellieren?
  <sub>alte ID: A.4 · UUID: 31484c07</sub>
  <sub>bisherige Antwort: Ja.</sub>

**M02** Ist die Geburt einer Person in BFO als `process boundary` (BFO:0000035) zu modellieren?
  <sub>alte ID: B.4 · UUID: 7fc45c48</sub>
  <sub>bisherige Antwort: Ja — als Übergang zwischen Nicht-Existenz und Existenz des Objekts.</sub>

**M03** Ist der Tod einer Person in BFO als `process boundary` zu modellieren?
  <sub>alte ID: B.5 · UUID: db7fe6ba</sub>
  <sub>bisherige Antwort: Ja.</sub>

**M04** Ist eine Pfründe in BFO als `generically dependent continuant` (institutionelle, konventions- und dokumentabhängige Entität) zu modellieren?
  <sub>alte ID: C.4 · UUID: 54bc154d</sub>
  <sub>bisherige Antwort: Ja — eine Pfründe ist eine durch kirchenrechtliche Akte konstituierte Entität, die in mehreren Trägern (Urkunden, Registern) generisch existiert.</sub>

**M05** Ist ein Pfründenerwerb (Providierung) in BFO als `process` (BFO:0000015) zu modellieren?
  <sub>alte ID: D.4 · UUID: 8aee9d64</sub>
  <sub>bisherige Antwort: Ja.</sub>

**M06** Ist eine *Vakanz per obitum* in BFO als eigener Prozesszustand zu modellieren oder als Eigenschaft der Pfründe nach einem Tod-process-boundary?
  <sub>alte ID: D.5 · UUID: 1a4dd03d</sub>
  <sub>bisherige Antwort: Modellierung als zeitlich befristeter Status der Pfründe (specifically dependent continuant einer generically dependent continuant) ist mit BFO konsistent. Alternativ als Phase ein</sub>

**M07** Ist eine Immatrikulation in BFO als `process` zu modellieren?
  <sub>alte ID: E.4 · UUID: ce322499</sub>
  <sub>bisherige Antwort: Ja — als kurzes Ereignis mit beteiligter Person und Universität als Partizipanten.</sub>

**M08** Ist ein akademischer Grad in BFO als `role` oder als `quality` zu modellieren?
  <sub>alte ID: E.5 · UUID: e8ce1e8c</sub>
  <sub>bisherige Antwort: Empfehlung: `role` — der Grad ist realisierbar (z. B. bei Pfründenbewerbungen). Alternative: `generically dependent continuant` (Diplom als Träger).</sub>

**M09** Ist ein kirchliches Amt in BFO als `role` (BFO:0000023) zu modellieren?
  <sub>alte ID: F.5 · UUID: b572496a</sub>
  <sub>bisherige Antwort: Ja — Ämter sind realisierbare Entitäten, die in Tätigkeitsprozessen (z. B. Gerichtssitzungen, Kanzleitätigkeit) realisiert werden.</sub>

**M10** Ist eine soziale Beziehung in BFO als `specifically dependent continuant` (relationale Qualität bzw. relationale Rolle) zu modellieren oder als Object Property zwischen Personen?
  <sub>alte ID: G.5 · UUID: bd8643e3</sub>
  <sub>bisherige Antwort: Designfrage. In BFO-konsistenter Modellierung ist eine relationale Qualität als specifically dependent continuant darstellbar; in OWL 2 DL pragmatisch häufig als Object Property zw</sub>

**M11** Ist eine Supplik in BFO als `information content entity` (eine Klasse von `generically dependent continuant`) zu modellieren?
  <sub>alte ID: H.3 · UUID: 955215c0</sub>
  <sub>bisherige Antwort: Ja — der Inhalt der Supplik ist generisch in mehreren Trägern (Original, Registereintrag, Edition) realisierbar.</sub>

**M12** Ist das Repertorium Germanicum als Aggregat von information content entities (auf zweiter Edierungsebene) zu modellieren?
  <sub>alte ID: H.4 · UUID: f0d816ef</sub>
  <sub>bisherige Antwort: Ja.</sub>

**M13** Ist eine Diözese in BFO als `site` (BFO:0000029) zu modellieren?
  <sub>alte ID: I.3 · UUID: 220cf686</sub>
  <sub>bisherige Antwort: Ja — Diözese als geographisch abgegrenzter, durch kirchenrechtliche Konvention konstituierter Site.</sub>

**M14** Ist eine Reise in BFO als `process` zu modellieren?
  <sub>alte ID: I.4 · UUID: aa11e711</sub>
  <sub>bisherige Antwort: Ja — mit Person als Partizipant und temporal/spatiotemporal regions.</sub>

**M15** Ist ein Pontifikat in BFO als `temporal region` oder als `process` zu modellieren?
  <sub>alte ID: I.5 · UUID: e6e4ef89</sub>
  <sub>bisherige Antwort: Beides möglich. Empfehlung: als `process` mit dem Papst als Bearer der Rolle, alternativ als `temporal region` für reine Datierungszwecke.</sub>

**M16** Gehört das mit einer Pfründe verbundene Seelsorgeamt (cura animarum) ontologisch zur Essenz der Entität „Pfründe“, oder ist es eine separate, abhängige Instanz?
  <sub>UUID: 9102901a</sub>
  <sub>bisherige Antwort: Das Amt wird im späten Mittelalter lediglich als Annex der Pfründe betrachtet und nicht als essenzieller Teil, weshalb es häufig an Stellvertreter subdelegiert wurde.</sub>

**M17** Welche ontologischen Beziehungsklassen bestehen zwischen einem „Pfründenbewerber“ (Petent) und seinem „Protektor“?
  <sub>UUID: 24480ace</sub>
  <sub>bisherige Antwort: Hierarische und schützende Rollen wie familiaris (Bediensteter) oder Zugehörigkeit zu einer familia (gedruckte Seiten 252, 255).</sub>

**M18** Tritt ein Kleriker in der Domäne ausschließlich als direkter Begünstigter auf, oder kann er relationale Stellvertreter-Rollen für dritte Personen einnehmen?
  <sub>UUID: f752d917</sub>
  <sub>bisherige Antwort: Er kann auch relationale Funktionen übernehmen, beispielsweise als „Prokurator“ bei einem Amtsverzicht oder als „Bürge“ bei der Einzahlung von Geldern.</sub>

**M19** Besitzt die Kategorie „Pfründe“ die ontologische Meta-Eigenschaft der direkten Erbbarkeitanalog zur Kategorie „Lehen“?
  <sub>UUID: 52c20b17</sub>
  <sub>bisherige Antwort: Nein, da das kanonische Recht eine direkte und offene Vererbung von Pfründen strikt verbietet</sub>

**M20** Ist die Eigenschaft der kanonischen „Inhabilität“ (etwa durch unstandesgemäßes Verhalten, Gewalttaten oder Unfälle) bei einem Kleriker starr und permanent?
  <sub>UUID: 1280f4dd</sub>
  <sub>bisherige Antwort: Nein, denn die Inhabilität konnte durch eine formelle päpstliche Absolution oder einen Dispens aufgehoben werden, um den Pfründenbesitz weiterhin zu sichern.</sub>

---

# Teil III — Systemfragen

*Für die technische Umsetzung. Historiker:innen müssen diesen Teil nicht bearbeiten.*

Diese Fragen betreffen nicht das RG, sondern das System: Woher stammt eine Behauptung, welcher
Extraktionslauf hat sie erzeugt, welche Lesarten konkurrieren, wie wird identifiziert und exportiert.
Sie sind bereits im englischsprachigen Katalog der Kernontologie (`factoid_core.md`, Gruppen A–H)
ausformuliert und dort teilweise schon als SPARQL-Abfragen umgesetzt.

Sie stehen hier nur der Vollständigkeit halber, damit dieses Dokument den gesamten Fragenbestand
abbildet.

**S01** Welche Behauptungen lassen sich hier rausziehen?
  <sub>UUID: df94cec8</sub>

**S02** Welche Behauptungen macht Quelle S über eine Entität E?
  <sub>UUID: 42b6703e</sub>

**S03** Auf welchem Fragment beruht die Behauptung, dass "E das Attribut bzw. Relation X" habe?
  <sub>UUID: f4ab14d6</sub>

**S04** Where exactly in the source text is claim F anchored - which character span(s), and what is the quoted surface form?
  <sub>UUID: 61188e08</sub>

**S05** Which claims of type T exist about E across the whole corpus?
  <sub>UUID: 4e50247e</sub>

**S06** What is the claim date of F (date carried by the source citation) as distinct from the content date (when the claimed event/state held)?
  <sub>UUID: 53a04717</sub>

**S07** Which entities are mentioned in S only implicitly or relationally (no full name in the text)?
  <sub>UUID: f3b8f418</sub>

**S08** Which corpora/sources are represented in the dataset, and how many claims (by type and status) does each contribute?
  <sub>UUID: 3f954d0d</sub>

**S09** Which claims about E are corroborated by more than one independent source?
  <sub>UUID: c3e30734</sub>

**S10** Which attestations (proxies) have been identified with canonical entity E — by whom, when, on what basis, and with what confidence?
  <sub>UUID: 427eb7db</sub>

**S11** Which attestations remain unidentified, and which are the highest-value open cases (most claims attached)?
  <sub>UUID: fcbf0b45</sub>

**S12** Which extraction run produced claim F — model, prompt version, parameters, ontology-module versions, date?
  <sub>UUID: 99f0d8c5</sub>

**S13** Which candidate claims compete over the same span or the same putative source assertion (different readings)?
  <sub>UUID: df08faf8</sub>

**S14** Which attestations are merge or split candidates — distinct canonical entities sharing improbably similar claim profiles, or one canonical entity with internally contradictory claims?
  <sub>UUID: 5ab004da</sub>

**S15** "See also" für Ressourcen, die auch über Claims sprechen, die wir im RG haben, also bspw.
  <sub>UUID: 1a9da2b4</sub>

---

# Anhang: Herkunft der Fragen

| Quelle | Fragen | Bemerkung |
|---|---|---|
| Fragendatenbank (Export mit UUIDs) | 113 | eine Dublette entfernt |
| Literatur- und Umfragesammlung | 52 | fünf bereits in der Datenbank enthalten |
| Institutionen-Katalog | 10 | aus der Referenzontologie abgeleitet |
| Kernontologie (`factoid_core.md`) | 15 | in Teil III |
| **Gesamt nach Entdopplung** | **170** | 135 Forschungsfragen, 20 Modellierungs-, 15 Systemfragen |

Literatur, aus der Fragen stammen:

- Brigide Schwarz, *Klerikerkarrieren und Pfründenmarkt*, in: QFIAB 71 (1991), S. 243–265.
- Robert Gramsch, *Prosopographische Auswertung der päpstlichen Briefregister*, in: Rainer Berndt
  (Hg.), *„Eure Namen sind im Buch des Lebens geschrieben"*, Münster u. a. 2014, S. 167–180.
- Robert Gramsch-Stehfest, *Das „Repertorium Germanicum" als serielle Quelle zur Geschichte der
  akademischen Eliten*, in: Claudia Märtl u. a. (Hgg.), *Die römischen Repertorien* (Bibliothek des
  DHI Rom 145), Berlin/Boston 2023, S. 159–181.
- Robert Gramsch-Stehfest (2025), Studie zu den Netzwerkstrukturen im Umfeld der
  Universitätsgründung Tübingens (Exzerpt und CQ-Liste als PDF im Projekt hinterlegt).
- Germania Sacra, HisQu-Wikibase.
- Projektumfrage (QFIAB-Aufsatz in Vorbereitung).

**Noch nicht eingearbeitet:** die dreizehn Kompetenzfragen aus `CQ_RGS_Tübingen.pdf`. Die Fragen der
Tübingen-Studie, die bereits in der Fragendatenbank stehen, sind enthalten; ein Abgleich mit dem
vollständigen PDF steht aus.

---

## Zwei Beobachtungen zum Bestand

**Zeit fehlt fast überall.** Die Fragen aus der Literatur sind fast durchweg zeitlich eingegrenzt:
„unter dem Pontifikat Eugen IV.", „im Zeitraum 1400–1410", „aus den Jahren 1484–1494", „verändert
sich der Anteil mit der Zeit?". In der Ontologie ist Zeit an Ereignisse gebunden, nicht an
Institutionen oder Zustände. Ein Teil dieser Fragen lässt sich billig lösen, weil die RG-Bände den
Pontifikaten entsprechen (RG 5 = Eugen IV., RG 10 = Sixtus IV.) — „unter Eugen IV." ist dann eine
Bandauswahl und keine Datumsabfrage. Der schwierigere Teil bleibt: das Datum der Fundstelle ist
nicht das Datum des Ereignisses.

**Die meisten Fragen sind Zählungen und Listen** („wie häufig", „liste auf", „zeichne die
Entwicklung nach"), während der Katalog überwiegend Fragen nach Struktur und Nachweis enthält. Das
ist kein Widerspruch: Zählungen sind nur so verlässlich wie die Identifikation der gezählten
Entitäten. Die Fragen zur Identifikation (Bereich 1 und 6) sind die Voraussetzung dafür, dass die
Zählungen etwas wert sind — sie sind das Fundament, nicht der Zweck.
