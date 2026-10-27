# Erinnerungen

Eine **Erinnerung** ist eine kurze Notiz, die Agenten in späteren Threads lesen, damit sie
wissen, was das Team gelernt hat: eine Konvention, eine Falle, eine Entscheidung. Jede
Erinnerung verweist auf die Stellen, aus denen sie stammt.

## Projekt- und persönliche Erinnerungen {#scopes}

- Eine **Projekterinnerung** lenkt die Agenten aller Mitglieder des Projekts.
- Eine **persönliche Erinnerung** lenkt nur Ihre eigenen Agenten, und nur Sie sehen sie.

## Eine Erinnerung behalten {#keep}

Markieren Sie Text in einem Thread und wählen Sie **Als Erinnerung behalten**. Geben Sie einen
Titel, eine optionale Notiz und den Geltungsbereich an: das Projekt oder nur Sie. Die
markierten Stellen werden ihre Quellen.

Eine Erinnerung zu behalten ist ein eigener kleiner Thread, des Workflows „Keep a memory“, der
mit DMW kommt. Er ist in beide Richtungen mit dem Thread verknüpft, aus dem er stammt.

Auch der Agent kann Erinnerungen behalten, wenn ein Schritt oder der Erinnerungs-Skill ihn
darum bittet. Der Thread zeigt dann, dass der Agent eine Erinnerung behalten oder
vorgeschlagen hat.

## Erinnerungen prüfen {#review}

Das Projekt entscheidet, was mit einer Erinnerung geschieht, die ein Agent behält:

| Regel | Die Erinnerung des Agenten |
|---|---|
| keep | gilt sofort (Standard für persönliche Erinnerungen) |
| confirm | wartet auf eine Person (Standard für Projekterinnerungen) |
| off | wird abgelehnt |

Eine wartende Erinnerung ist ein Review-Schritt in ihrem kleinen Thread und steht unter
**Wartet auf Sie** bei denen, die sie bestätigen dürfen. Eine Projekterinnerung darf jedes
Mitglied bestätigen, das das Projekt ändern darf, denn sie lenkt die Agenten aller. Ihre
persönlichen Erinnerungen bestätigen Sie selbst.

## Erinnerungen finden und entfernen {#manage}

Ihre persönlichen Erinnerungen stehen in Ihrem Profil unter **Meine Erinnerungen**. Um die
Erinnerungen des Projekts aufzuräumen, führen Sie unter Workflows den Workflow „Review
memories“ aus: Er läuft in einem Thread wie jeder andere.

Eine entfernte Erinnerung ist endgültig gelöscht.

## Wie Agenten Erinnerungen nutzen {#agents}

Zu Beginn eines Turns bekommt der Agent einen kurzen Index der passenden Erinnerungen,
innerhalb eines Budgets, und liest die nötigen vollständig. Er kopiert die Erinnerungen von
DMW nie in seinen eigenen Speicher.
