# Projekteinstellungen

Die Einstellungen eines Projekts enthalten, was zu diesem Projekt gehört, in vier Reitern:
**Zugriff**, **Regeln**, **Historie** und **Allgemein**. Sie öffnen sie im Projektmenü:
**Einstellungen** unter dem aktuellen Projekt, oder das Zahnrad neben einem anderen.

## Zugriff {#members}

Wer was darf, legen **Gruppen** fest. Eine Gruppe ist ein Satz von Berechtigungen, und alle in
ihr bekommen sie. Jede Person darf, was eine ihrer Gruppen erlaubt; die Reihenfolge der
Gruppen regelt nur, wer wen verwaltet: Wer verwalten darf, verwaltet die Gruppen unter der
eigenen höchsten.

Jedes Projekt beginnt mit **Administrierende** (immer oben), **Kuratierende**, **Mitwirkende**
und **Lesende**. Öffnen Sie eine Gruppe, um ihre Berechtigungen ein- oder auszuschalten und
Personen hinzuzufügen oder herauszunehmen. Eine Änderung gilt sofort; **Rückgängig** nimmt sie
zurück. Ziehen Sie eine Gruppe über eine andere, oder nutzen Sie **Verschieben über** in ihrem
Menü.

Sie können nur Berechtigungen vergeben, die Sie selbst haben. Agenten mit den API-Schlüsseln
des Servers vergibt nur, wer Server-Schlüssel verwaltet, mit Begründung
([Serverschlüssel](/help/server-keys)).

Um jemanden hinzuzufügen, nutzen Sie **Personen hinzufügen**: Tippen Sie einen Namen oder eine
vollständige E-Mail-Adresse, wählen Sie das Konto und die Gruppe. Passt kein Konto, lädt
dasselbe Feld die eingegebene Adresse in diese Gruppe ein.

Um Personen ohne Konto einzuladen, öffnen Sie eine Gruppe und wählen **Einladen**: Tippen Sie
eine oder mehrere E-Mail-Adressen ein und senden Sie. Sie kommen in die Gruppe, sobald sie
annehmen; niemand muss sie freigeben. DMW verschickt noch keine E-Mails: Der Link jeder
Einladung erscheint einmal, damit Sie ihn selbst weitergeben.

Damit ein ganzer Kurs oder ein Team beitreten kann, erstellen Sie unter **Zugriff** einen
**Beitrittslink**: Wählen Sie die Gruppe, wie lange er gilt und wie viele Personen er zulässt.
Wer ihn öffnet und sich anmeldet, tritt der Gruppe bei. Die Liste zeigt, wer jeden Link erstellt
hat, wie oft er genutzt wurde und bis wann er gilt; **Widerrufen** stoppt einen Link sofort.

Braucht etwas eine Berechtigung, die Ihnen fehlt, sagt es welche, wer sie hat und wer Sie
hinzufügen kann, und **Anfragen** schickt diesen Ihre Anfrage. Anfragen, die Sie gewähren
können, stehen oben unter **Zugriff**: Fügen Sie die Person der zuerst angebotenen Gruppe
hinzu, die am wenigsten dazugibt, oder einer anderen, oder lehnen Sie ab.

> [!NOTE/Die letzte Administration]
> „Administrierende“ eines Projekts behalten immer ein aktives Mitglied. Wer gehen will, fügt
> zuerst jemand anderen hinzu.

## Kuratierung {#curators}

**Kuratierende** geben Änderungssätze frei und übernehmen sie. Um jemanden kuratieren zu
lassen, fügen Sie die Person zu „Kuratierende“ hinzu, oder schalten Sie **Kuratieren** für eine
ihrer Gruppen ein und wählen die Arten von Elementen.

## Gruppen der Installation {#groups}

Gruppen der ganzen Installation, etwa „Historians“, entstehen in der
[Administration](/help/administration#groups). Ein Projekt nimmt eine mit **Neue Gruppe** ›
**Von der Installation** auf. Ihre Berechtigungen gelten dort, wie die Installation sie setzt;
das Projekt kann jede hier ein- oder ausschalten. Ihre Mitglieder werden in der
Administration verwaltet.

## Der Zugriff einer Person {#check}

Klicken Sie auf eine Person, um jede Berechtigung mit ✓ oder – zu sehen: bei ✓ die Gruppen,
die sie geben, bei – die Gruppen, die sie haben, und wer den Zugriff dieser Person ändern kann.

## Regeln {#rules}

Die Regeln sagen:

- für jede Art von Änderung, etwa an Prozessen, am Datenmodell oder an Werkzeugen mit Code,
  wann eine eigene Änderung eine weitere Freigabe braucht;
- ob das Projekt in ResearchSpace veröffentlicht;
- ob DMW seine eigenen Systemänderungen hier übernimmt, etwa die Umstellung auf eine neue
  Version seiner Prozessontologie. Aus: Die Änderung wartet auf die Kuratierenden des
  Projekts, und im Projekt startet kein Durchlauf, bis sie sie übernommen haben.

Jede Regel zeigt, wer sie zuletzt geändert hat, wann und warum. Ändern Sie eine, geben Sie
eine Begründung an und speichern Sie.

## Was die Installation festlegt {#installation}

Wie viele Projekte eine Person anlegen darf, und ob die Person, die ein Projekt anlegt, es
kuratiert, gilt für die ganze Installation. Der Reiter **Regeln** zeigt das nur zum Lesen;
ändern können es Administratorinnen und Administratoren unter
[Administration](/help/administration#installation).

## Historie {#history}

Wer Personen verwalten darf, sieht jede Änderung an Gruppen, ihren Berechtigungen und
Mitgliedern und an den Regeln, mit wer, wann und warum.
