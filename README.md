# WhatsApp Info-Fix für Home Assistant

Angepasste Fassung des Add-ons **WhatsApp 3.5.1** aus
[moryoav/ha-addons](https://github.com/moryoav/ha-addons). Repariert ist nur
eines: Die Aktion `whatsapp.set_status` setzt den Info-Text im
WhatsApp-Profil wieder.

Das ist eine private, inoffizielle Anpassung. Sie stammt nicht von moryoav und
hat keine Verbindung zu WhatsApp oder Meta. Bitte Fehler dieser Fassung nicht
beim Original melden.

## Was geändert wurde

Baileys 6.7.23, die WhatsApp-Bibliothek des Originals, setzt den Info-Text noch
über eine alte Abfrage, die WhatsApp nicht mehr auswertet. In `whatsapp.js`
nutzt die Methode `updateProfileStatus()` jetzt die neue Abfrage
`xwa2_update_text_status`. Lehnt WhatsApp die Änderung ab, meldet die Aktion
einen Fehler.

Außerdem angepasst sind Name, Version, Slug, Beschreibung, Link und
Seitenleisten-Titel in `config.yaml`, der Profilname in `apparmor.txt` und die
Dokumentation. Das `Dockerfile` baut auf dem fertigen Image des Originals auf
und tauscht nur `whatsapp.js` aus.

## Voraussetzungen

- Home Assistant mit Add-on-Store, Architektur `amd64` oder `aarch64`
- die Integration „WhatsApp“ von moryoav; sie bleibt unverändert installiert

## Installation

1. **Einstellungen > Add-ons > Add-on-Store** öffnen (in neueren Versionen
   heißen Add-ons „Apps“).
2. Oben rechts **drei Punkte > Repositories** wählen und diese Adresse
   hinzufügen:

   ```text
   https://github.com/Max6025/ha-whatsapp-info-fix
   ```

3. **WhatsApp Info-Fix** installieren, aber noch nicht starten.
4. Weiter mit der [Anleitung zum Umstieg](whatsapp_addon_fix/DOCS.md).

**Wichtig:** Das Original und der Info-Fix dürfen nie gleichzeitig laufen.

## Lizenz

Apache License 2.0, siehe [LICENSE](LICENSE). Das Original stammt von moryoav
und den Mitwirkenden von
[moryoav/ha-addons](https://github.com/moryoav/ha-addons), Stand `v3.5.1`
(Commit `b88ae8e0935d8ff3a406e5a9a3c4e4137317b69e`). Die geänderte Datei
`whatsapp.js` ist in der ersten Zeile als geändert gekennzeichnet.

Die Schrift im `szenenbild` ist Montserrat unter der
[SIL Open Font License](whatsapp_addon_fix/szene/OFL.txt). Die 3D-Szenen samt
Auto sind selbst modelliert und mit den Skripten in [werkzeuge](werkzeuge) in
Blender gerendert.
