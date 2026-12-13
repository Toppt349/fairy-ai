# Special days plan

Approved in chat: a small celebration on special days, offline, drawn by Fairy (no image files).

- `fairy/holidays.py`: which days a date is. Fixed days, Children's Day (second Saturday of January), a table for
  Chinese New Year and Loy Krathong (2027-2028), the user's birthday, the day Fairy was first used, own days.
  Solemn days (28 July, 13 October) get words only.
- `fairy/celebrate.py`: the drawn effects (a click-through layer under the Island, 4.5 s, once a day), a small
  badge on the eye for the rest of the day, and the controller that decides when.
- Settings (Island section): on/off, birthday, own days (date, name, effect), preview button.
- Not when the Island is hidden (fullscreen); no particles when motion is off. The eye artwork is not changed.
- Buddhist holy days are left out until their dates can be checked; add them as own days.

Check: `tests/test_holidays.py` (dates, drawing, once a day), then look at rendered frames of every effect.
