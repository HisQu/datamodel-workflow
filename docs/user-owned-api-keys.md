# Nutzerverwaltete API-Keys (BYOK) mit Vault Transit

## Sicherheitsmodell

Nutzer-Keys werden **nie** in `.env`, `localStorage`, `sessionStorage` oder
einem DMW-Cache abgelegt. Die `.env` bleibt ausschließlich der Fallback für
serverweite Provider-Keys.

```text
DMW-Backend -- TLS + begrenzter Vault-Token --> Vault Transit
      |                                          | verwaltet Transit-Key
      +---------- MongoDB <----------------------+ verschlüsselter Wert
```

MongoDB enthält nur Vault-Ciphertext, Nutzer-ID, Provider, Status, Zeitstempel
und die letzten vier Zeichen. Die Backend-API kann keinen Klartext ausliefern.

## Lokaler Start für Anwender

Lokale Entwickler und Administratoren starten den Stack mit genau einem Befehl:

```text
just run-project
```

Der Befehl erzeugt bei der ersten Ausführung lokale Docker-Secrets, richtet
Vault Transit ein, entsiegelt den lokalen Vault bei späteren Starts und startet
Backend sowie Frontend. Anwender geben danach ihre Provider-Keys ausschließlich
im Profil ein; sie müssen keine Vault- oder Docker-Befehle kennen.

Die dafür benötigte lokale Wiederherstellungsdatei liegt mit restriktiven
Dateirechten unter `.secrets/vault-unseal-key` (Linux/macOS: nur der aktuelle
Nutzer; Windows: ACL nur für den aktuellen Nutzer). Sie enthält keinen
Provider-Key und wird nicht versioniert. Für einen Gerätewechsel ist sie zusammen
mit den Docker-Volumes durch einen Administrator zu sichern.

Der Befehl verwendet eine vorhandene lokale GitHub-Anmeldung nur kurz als
Build-Secret, damit die GitHub-Python-Abhängigkeiten gebaut werden können. Der
Zugangstoken wird weder im Container noch im Image oder im Repository gespeichert.

`mongo` und `vault` veröffentlichen keine Ports. Nur das Backend gehört zu
beiden internen Netzen; das Frontend kann ausschließlich das Backend erreichen.

## Betrieb

- Drehen Sie den DMW-Vault-Token: neuen minimal berechtigten Token erzeugen,
  `.secrets/dmw_vault_token` ersetzen und das Backend neu erstellen.
- Drehen Sie den Transit-Key nach Vault-Vorgaben; Vault versioniert den Key und
  kann ältere Ciphertexte weiter lesen.
- Sichern Sie MongoDB, die Vault-Daten und `.secrets/vault-unseal-key` getrennt
  voneinander. Testen Sie Wiederherstellungen.
- Bei alten Fernet-Einträgen aus dem vorherigen Zwischenstand: Nutzer-Key im
  Profil löschen und neu hinterlegen.

Für reale Mehrbenutzer-Bereitstellungen übernimmt ein Administrator die
Ersteinrichtung und konfiguriert Vault mit externem Auto-Unseal (z. B. KMS/HSM).
Die lokale Ein-Befehl-Variante schützt den MongoDB-Ciphertext bei getrennten
Backups, ersetzt aber keine externe Schlüsselverwaltung bei einer vollständigen
Kompromittierung des Docker-Hosts. Zusätzlich werden ein TLS-fähiger Reverse
Proxy, restriktive Docker-Host-Zugriffe und Vault-Monitoring/Auditing benötigt.
