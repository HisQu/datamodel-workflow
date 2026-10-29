# GitHub verbinden

Eine Verbindung mit GitHub lässt DMW die privaten Repositorys lesen, die Sie auswählen, damit
Sie sie in ein Projekt importieren können. Sie gehört nur Ihnen und ist keine Anmeldung bei
DMW.

## Was die Verbindung ist {#what}

- **Sie gehört Ihnen.** Eine je Person, angelegt unter **Verbindungen** in Ihrem Profil.
  Niemand sonst nutzt oder erbt sie, auch Ihr Projekt nicht.
- **Sie nutzt DMWs GitHub-App,** den kostenlosen Weg, den GitHub anbietet. Die App darf nur
  den Inhalt der Repositorys lesen, in denen Sie sie installieren. Sie schreibt nie auf
  GitHub.
- **Ihre Tokens bleiben verschlüsselt auf dem Server.** DMW nutzt sie nur zum Abrufen. Sie
  erscheinen nie in Ihrem Browser, in einem Thread, bei einem Agenten oder auf einem
  Connector.
- **Jeder Abruf wird erneut geprüft:** dass Sie noch verbunden sind, im Projekt noch die
  Kuratierung verwalten dürfen und das Repository noch lesen können. Sonst kommt nichts Neues
  herein.

## Verbinden {#connect}

1. Öffnen Sie Ihr Profil und wählen Sie unter **Verbindungen** **Mit GitHub verbinden**.
2. GitHub fragt, ob Sie DMWs App zulassen. Sie kehren zu Ihrem Profil zurück, das „Verbunden
   als“ und Ihren GitHub-Namen zeigt.
3. Wählen Sie **DMWs App in Repositorys installieren** und dort nur die Repositorys, die DMW
   lesen soll. Alles andere sieht DMW nicht.

Steht in der Zeile „Auf diesem Server nicht eingerichtet.“, hat Ihre Installation die App noch
nicht eingerichtet. Fragen Sie Ihre Administration.

## Ein privates Repository importieren {#private-repository}

1. Wählen Sie unter **Dokumente** **Importieren** und dann **Cloud**.
2. Geben Sie die Adresse `https://github.com/…` des Repositorys ein. DMW prüft sie sofort. Bei
   einem privaten Repository sagt es, was fehlt: GitHub verbinden, die App in diesem
   Repository installieren oder erneut verbinden.
3. Bestätigen Sie, dass alle im Projekt lesen dürfen, was DMW kopiert, samt Verlauf. Die
   Kopie folgt den Berechtigungen des Projekts; ob Sie das teilen, entscheiden Sie.
4. Wählen Sie **Verbinden und Import ausführen**. Jeder neue Commit wird über Ihre Verbindung
   abgerufen und in einem Thread importiert, wie bei einem öffentlichen Repository; siehe
   [Dokumente importieren](/help/import#cloud).

## Trennen {#disconnect}

**Trennen** unter **Verbindungen** beendet die Verbindung sofort: Quellen, die Sie darüber
importiert haben, werden nicht mehr abgerufen. Was DMW schon kopiert hat, bleibt im Projekt.

DMW zieht auch seinen Zugriff bei GitHub zurück. Bestätigt GitHub das nicht, sagt es das
Profil; entfernen Sie DMWs App dann selbst in Ihren GitHub-Einstellungen unter
**Applications**.

Nimmt GitHub die Verbindung nicht mehr an, sagt es die Zeile. Wählen Sie **Erneut mit GitHub
verbinden**, damit weiter abgerufen wird.

> [!NOTE/Später]
> Heute gehört eine Verbindung einer Person. Ob ein Projekt eine dauerhafte eigene Freigabe
> haben darf, ist noch zu entscheiden, und weitere Anbieter folgen.
