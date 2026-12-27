### Polski

- **Przed aktualizacją z 1.x** zrób kopię zapasową Home Assistanta. Migracja usuwa zapisany klucz miejskiego API, a powrót do 1.x wymaga przywrócenia kopii.
- **Po aktualizacji** uruchom ponownie Home Assistant i odśwież pulpit. Sprawdź przystanki i automatyzacje korzystające z dawnych atrybutów trasy, brygady, ulicy lub linku do rozkładu WTP.
- **Jeśli brakuje lokalizacji**, otwórz ustawienia przystanku na danej linii i zaznacz **Wyszukaj ponownie ten przystanek w Transitous**. Wybierz to samo miejsce odjazdu bez usuwania przystanku.

### English

- **Before upgrading from 1.x**, back up Home Assistant. Migration removes the saved city API key, so returning to 1.x requires restoring your backup.
- **After upgrading**, restart Home Assistant and refresh the dashboard. Check stops and automations that use the former route, brigade, street ID or WTP timetable link attributes.
- **If a stop has no location**, open its settings under the line and select **Find this stop again in Transitous**. Choose the same boarding place without deleting the stop.
