# Tag audit, round 3: ranks 501–1000 (Dec 10 2026, evening)

First round using the new prompt (`docs/TAG-AUDIT-PROMPT.md`: tag labels, Brent's rules, sources required). Brent
sent ranks 501–1000 to ChatGPT, Gemini and a separate Claude session. Claude checked all 144 proposed changes against
our records and the definitions.

Every proposal and its verdict: [`tag-audit-2026-12-10-round3.csv`](tag-audit-2026-12-10-round3.csv).

| | |
|---|---|
| Proposals | 144 (Gemini 127, ChatGPT 40, Claude 27) |
| **Applied** | **68 changes on 50 movies** |
| Questions for Brent | 8 (three definitions, below) |
| Not applied | 66: release-type corrections (batched for later), unverifiable 2025–26 titles, judgement calls |
| Rejected | 2: contradict our sourced data |

Hit rate (applied ÷ proposed): Claude 81%, ChatGPT 68%, Gemini 50%. Round 2 (old prompt): 5%. **The prompt works.**

## What was applied

- **Missing Romance on 8 TV romances** (A Veteran's Christmas, Switched for Christmas, Christmas in Angel Falls...):
  TMDB lists them as Drama or Family only. 101 network TV movies lack Romance; a rule needs care because not all are romances.
- **12 sequels**: Mrs. Miracle films, Angel Falls, A Very Country Christmas Homecoming, Circle of Love, the Time to Come
  Home and Holiday Touchdown series, Unwrapping Christmas: Mia's Prince, A Fairly Odd Christmas, The Magic Snowflake.
- **Leads**: 9 Black-leads (Every Day Is Christmas, Tidings for the Season, Bells Are Ringing, Dashing Through the Snow...),
  3 Latino-leads (A Christmas Proposal, Christmas...Again?!, Snowglobe).
- **Musicals**: Elmo Saves Christmas, Elmo's Christmas Countdown, The Cat in the Hat Knows a Lot About Christmas,
  Mickey Saves Christmas, Urkel Saves Santa.
- **Keyword false alarms removed**: weddings (Christmas in Conway, Circle of Love), swaps (A Very Merry Mix-Up,
  Merry Missed Connection), Snowed in (Scooby-Doo! Haunted Holidays), Santa (Dear Santa 2011, SNDN 5), LGBTQ+ on
  Twinkle All the Way (gay couple are side characters), Carol on two movies about staging the play.
- Others: GAF origin (A Royal in Paradise 2), Niko 2 not theatrical in the US, Christmas with the Campbells grown-ups,
  Pentatonix special is a concert not a documentary, Snowglobe not for kids, A Christmas in Vermont off Date night
  (a Dec 7 hand-add from before Brent's TV-romance rule).

## Questions for Brent

1. **Hallmark Hall of Fame on broadcast TV**: A Season for Miracles (CBS), Christmas in Conway (ABC), November
   Christmas (CBS) carry the Hallmark tag. Gemini added it on purpose on Dec 7 (PR 68). Keep, or Hallmark channels only?
   **Answered Dec 11 (Brent): "Yes, HHOF counts." Keep the tag; no change.**
2. **Dukes and nobility as Royal romance**: A Merry Scottish Christmas, A Royal Date for Christmas.
3. **One Black lead with a white co-lead**: Northpole (Tessa Thompson), Wrapped Up in Christmas (Tatyana Ali),
   Christmas Unwrapped (Amber Stevens West). Today the tag needs the lead or both leads of a two-hander.

## Follow-ups

- ~15 `first_us_release` corrections (Hallmark+ and Hallmark Movies Now premieres filed as TV, direct-to-DVD titles
  filed as unknown). Each needs a sourced `facts` entry; batch them in one pass.
