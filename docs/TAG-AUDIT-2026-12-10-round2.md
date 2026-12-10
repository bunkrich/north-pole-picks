# Tag audit, round 2 (Dec 10 2026, afternoon)

Brent sent the top-500 tag CSV to ChatGPT and Gemini again. Both audited the **old** CSV, exported before the
morning's fixes (PRs #29 and #31) went in, and neither saw what each tag means on the site. Claude checked all
153 proposed changes (Gemini 123, ChatGPT 81, 51 from both) against our records, the tag labels and Brent's
Dec 10 decisions.

Every proposal and its verdict: [`tag-audit-2026-12-10-round2.csv`](tag-audit-2026-12-10-round2.csv).

| Verdict | Changes |
|---|---|
| Already fixed this morning | 40 |
| Same proposal as round 1, same verdict | 51 (mostly Santa, which Brent kept broad) |
| Rejected (contradicts a tag's definition or our sourced data) | 31 |
| Not applied (judgement call or couldn't verify) | 23 |
| **Applied** | **8 changes on 7 movies** |

## Applied

- A Proud Family Wizmas: + Stop-motion (puppets by HouseSpecial; round 1 wrongly called it 2D), + Musicals (six original songs)
- The Gospel of Christmas: + Musicals (Netflix calls it a musical drama)
- Fraggle Rock: A Holiday Gift: + Musicals
- A Mouse Hunt for Christmas: − Animated (live action with CG mice)
- Blizzard (2003): − Snowed in (Blizzard is the reindeer)
- Ghosting: The Spirit of Christmas: + Black leads (Aisha Dee, Kendrick Sampson)
- Snow (2004): + Romance (the rules then drop Kids, as they do for every romance)

## Why most proposals failed

The AIs saw tag ids, not labels. Several ids mean more than their name:

- `time-loop` is "Time loops & time travel": the 10 time-travel removals (Biltmore, Knight Before Christmas...) are wrong.
- `dogs` is "Dogs & pets": Bob the cat and Garfield belong.
- `western` is "Westerns & ranches": the Guarding Stars ranch counts.
- `royal` is "Royal romance": Spencer isn't one.
- `international` is "Non-English": English-language co-productions (Endless Night, There's Something in the Barn) aren't.
- `theatrical` follows the first dated US release in TMDB, so UK/French theatrical claims don't apply. Student Services,
  Santa Claus Is a Stinker and Dial Code Santa Claus carry real US theatrical dates (restorations and limited runs).

**For any future AI audit:** send the tag labels (`npp/layout.py` LABELS) and Brent's rules with the CSV, and export a
fresh CSV after each fix round.

## Open note

The Diary of a Chambermaid (2026) and Jumanji: Open World are tagged "Released in theaters" before their theatrical dates
(Apr 30 2027, Dec 25 2026). Harmless for Jumanji; the Chambermaid date is months out. Not changed.
