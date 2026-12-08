---
name: merged-energy-field
description: Model a team's merged energy field from each person's own check-in. Read spoken or pasted check-ins (transcripts, VTT/SRT files, meeting notes) into readings on a logarithmic power scale of consciousness (20 to 1000; 200 is courage), merge everyone into one field (power share, coherence, who lifts or drags whom, lingering remarks, vision horizon), simulate collective timelines toward a named date, and draw it all as a picture (a 3D power map of pillars and a timeline cone). Use this whenever the user mentions team or group energy, a merged energy field, a check-in round, calibrating a person, team or meeting on levels of consciousness or the line between force and power, tapping or SUD intensity ratings, five elements or chakras for a group, or asks how a team's mood bears on a launch or deadline, even if they never name this skill. Also use it for the merged energy page, its sample team or its saved data.
---

# Merged energy field

This skill does what the merged energy page does, without the page:

1. Read each person's check-in into a **reading**: channels, expression, feelings, life events, and how they hold the future.
2. Turn each reading into a **calibration** on a logarithmic power scale.
3. **Merge** the people into one field.
4. Run **timelines** toward the group's named date.

`scripts/field.py` does the arithmetic, exactly as the page does. Your part is the reading: it takes judgment and care.

Everything this produces is a reflective mapping for group conversation, not a measurement, a diagnosis or a performance review. Say so when you present it, plainly and once.

## Consent comes first

Read a person's words into a reading only when that person has agreed to it. That means one of these:
- they shared their check-in for this purpose;
- the user confirms that everyone being read agreed.

If a transcript holds people who have not agreed, or you cannot tell:
- read only those who did, and say whose words you left out;
- or ask the user before reading anyone.

The reason: a reading turns someone's private words about their life into numbers others will see. That is fine only when they chose it.

Within that:
- **Use only what a speaker says about themself and their own life.** Never build a reading from what others said about them.
- **Do not diagnose or judge.** The scales are for reflection.
- **Keep the transcript out of anything you save.** As on the page, store the reading and a one-line summary, never the words themselves. Short quotes (under 12 words) inside a reading are fine; they show the person what was heard.
- **People can see, correct or withdraw their reading.** If someone disagrees with how they were read, their own account wins. Remove a person from the team file whenever they ask.

## Workflow

### 1. The circle

Gather or default these:

| Field | Meaning | Default |
|---|---|---|
| `name` | The group's name | Our circle |
| `event` | What they are heading toward | Our shared goal |
| `date` | The named date, YYYY-MM-DD | three months ahead |
| `world` | How the group holds the future: `fixed` (a set course), `prob` (a likely course they can bend) or `open` (co-created) | `prob` |
| `intent` | The vision level, from the scale: 200 to 700 | 400 |
| `prac` | Practices the group keeps, as ids (below) | none |
| `seed` | Random seed | 7 |

Practice ids:
- Power side: `tap` (tapping round), `intent` (shared intention, spoken weekly), `grat` (gratitude round), `forgive` (forgiveness and release work), `breath` (coherence breathing or meditation), `rest` (protected rest and recovery), `truth` (honest dialogue, no hidden agendas), `celebrate` (celebrating milestones).
- Force side: `push` (deadline pressure and overwork), `fear` (fear-based messaging), `blame` (blame and fault-finding), `avoid` (avoiding hard conversations).

Ask only for what matters to the question. If the user just wants the field, defaults are fine; say which you used.

### 2. Read each check-in into the reading schema

If the input is one transcript with several people, split it by speaker. Lines like `Name: words`, VTT `<v Name>` and SRT all work; `field.py read` shows how the page does it. Then, for each consenting speaker with at least a few words, return this JSON. It is the exact schema the page asks Claude for:

```json
{"ch":{"m":0-10,"e":0-10,"p":0-10,"pr":0-10,"chi":0-10},
 "ex":{"t":-5 to 5,"w":-5 to 5,"a":-5 to 5,"d":-5 to 5},
 "emo":[{"id":"emotion id","sud":1-10,"quote":"their words"}],
 "ev":[{"id":"life event id","daysAgo":0-180,"quote":"their words"}],
 "time":"fixed" or "open" or "none","timeQuote":"their words or empty",
 "level":nearest level, one of 20, 30, 50, 75, 100, 125, 150, 175, 200, 250, 310, 350, 400, 500, 540, 600, 700,
 "summary":"one or two plain sentences on how they are",
 "confidence":"low" or "medium" or "high"}
```

How to read each field:

- **Channels** (`ch`): 6 is ordinary, 0 depleted, 10 abundant.
  - `m`: mental clarity and focus.
  - `e`: emotional steadiness.
  - `p`: physical energy and health.
  - `pr`: prana, vitality, aliveness.
  - `chi`: flow and ease in the body.

  Leave a channel at 6 when nothing in their words bears on it.
- **Expression** (`ex`): from contracting (−5: blaming, withholding, avoiding, harming) to expanding (+5: generous, constructive, kind). Use 0 when it is not shown.
  - `t`: thoughts.
  - `w`: words.
  - `a`: actions.
  - `d`: deeds.
- **Emotions** (`emo`): up to 6 clearly present in the speaker now. Give each an intensity as a SUD rating (subjective units of distress), 1 to 10.

  Emotion ids: `shame` `guilt` `despair` (hopelessness) `grief` `sadness` `lonely` `rejection` `fear` `anxiety` `worry` `doubt` `overwhelm` `jealousy` `craving` `anger` `resent` `frustration` `critic` (self-criticism) `pride` `courage` `trust` `calm` `hope` `enthus` (enthusiasm) `curious` `confident` `accept` `forgive` `clarity` `gratitude` `love` `compassion` `joy` `peace`.
- **Life events** (`ev`): up to 4 that happened to the speaker or their close family, each with how many days before the conversation.

  Event ids: `ev_spouse` `ev_famdeath` `ev_friend` `ev_divorce` `ev_separation` `ev_ill` `ev_famhealth` `ev_sleep` `ev_eat` `ev_fired` `ev_retire` `ev_business` `ev_newline` `ev_resp` (change in responsibilities at work) `ev_boss` `ev_hours` `ev_marriage` `ev_reconcile` `ev_pregnancy` `ev_newmember` `ev_argue` `ev_childleaves` `ev_inlaws` `ev_move` `ev_gather` `ev_fin` `ev_mortgage` `ev_foreclose` `ev_achieve` `ev_school` `ev_habits` `ev_recreation` `ev_spiritual` `ev_social` `ev_vacation` `ev_holiday` `ev_violation`.

  Names and weights are in `references/model.md` §3.
- **`time`**:
  - `fixed`: they speak of the future as already set or unalterable ("it's going to slip no matter what").
  - `open`: they speak of it as something they or the group can shape ("if we split the campaign we could still make it").
  - `none`: otherwise.
- **`level`**: your own read of their nearest level. It is shown beside the computed calibration for comparison and never changes the math.
- **Quotes**: copied from their words, each under 12 words.
- **`confidence`**: use `low` when there is little to go on.

**Keyword fallback.** When the user wants the page's offline reading, or you want a cross-check, run:

```
python scripts/field.py read transcript.txt --team team.json
```

It gives keyword readings per speaker in the same schema, always at low confidence. Your own reading is better; the keyword one is a rough floor.

### 3. Write the team file

Use the page's short keys. A person can carry their own settings (`ch`, `ex`, `emo`, `ev`), a `reading`, or both. The script applies a `reading` the way the page's Apply button does:
- it replaces channels, expression and feelings;
- it adds the reading's events;
- it logs a check-in remark dated the conversation.

```json
{
  "circle": {"name": "Harbor project team", "event": "Prototype launch", "date": "2027-04-08",
             "world": "prob", "intent": 400, "prac": ["tap", "truth"], "seed": 11},
  "people": [
    {"id": "p1", "name": "Asha", "reading": { ...the reading JSON..., "date": "2026-12-08" }},
    {"id": "p2", "name": "Ben", "ch": {"m": 5, "e": 4, "p": 3, "pr": 4, "chi": 3},
     "ex": {"t": -1, "w": 0, "a": 1, "d": 1}, "emo": {"overwhelm": 7, "doubt": 4},
     "ev": [{"id": "ev_resp", "daysAgo": 4}]}
  ],
  "remarks": [
    {"who": "p2", "hoursAgo": 5, "text": "Too much on my plate since the reorg.",
     "emo": ["overwhelm"], "ev": ["ev_resp"], "time": "none", "k": 7}
  ]
}
```

- **Times** can be relative (`daysAgo`, `hoursAgo`, `minutesAgo`), dates (`"date": "YYYY-MM-DD"`, meaning local noon that day, or now if it is today) or ISO datetimes (`"at"`).
- **The circle** may give `monthsAhead` instead of `date`.
- **Remarks** are optional. They are things said in the meeting, with an intensity `k` from 1 to 10. They linger in the speaker's feelings with a three-day half-life and count toward fixed or open talk about the future. `field.py tag "…"` tags one remark the page's keyword way.
- **`who`** may be a person's id or name.
- **Sensors** are optional, per person: `"sense": {"hr": {"value": 62, "minutesAgo": 10}, "co2": 740}`. They nudge channels halfway toward what the sensors suggest, weighted by freshness. The metrics are in `references/model.md` §11.
- **The page's own saved state** (`people`, `log`, `cfg`, `sense` from its local storage) is also accepted as-is.

### 4. Run the script

From the skill folder, with Python 3.7 or later and only the standard library:

```
python scripts/field.py team.json                  # field and timelines as JSON
python scripts/field.py team.json --compact        # without the per-pair matrix cells
python scripts/field.py team.json --fan            # add the step-by-step quantile fan
python scripts/field.py team.json --svg field.svg  # also draw the picture (see step 5)
python scripts/field.py team.json --now 2026-12-08T09:00   # compute as of a moment
python scripts/field.py apply team.json -o team.json       # fold readings in, make all times absolute
python scripts/field.py examples/sample-team.json  # the page's sample team
```

The output has these parts:
- `headline`: the page's hero lines, ready to quote.
- `people`: each person's calibration, level, element, the four factors, and Claude's own level where there was a reading.
- `field`: the merged level, coherence, power share, element and centre balance.
- `lingering`, `visionHorizon`, `futureHeldFixed`.
- `matrix`: a headline, the six strongest pairs, and every pair's working.
- `timelines`: the resultant time, on-time share, middle 80%, outcome bands.
- `worldviews`: the same group held as a fixed track, a likely course or co-created.
- `warnings`: unknown ids and out-of-range values that were dropped.

Read the warnings. A dropped emotion id usually means a typo in a reading; fix it and run again.

Use `apply` when the group will check in again later. It writes the readings into each person, as dated events and a check-in remark, so the next reading builds on the history. Without it, a `reading` is re-applied on every run, which is also fine for one-off use.

If Python is not available, say so. You can still compute each person's calibration by hand from `references/model.md` §4 and §7. The timelines need the script: do not guess them.

### 5. Present the field

Lead with the merged field, then open out. A good shape:

1. **The field now.** Give the merged level and name, which side of 200 it sits on, and one plain sentence on what that means. Example: "296, Neutrality: trust. Just on the power side of the 200 line."
2. **The people.** Each person's calibration and level, highest first or in the order given. Note the dominant element, and anyone whose remarks are still lingering.
3. **The texture.**
   - Power share: how much of the field's weight sits at 200 or above.
   - Coherence, with its word (nourishing, mixed, draining).
   - Lingering remarks.
   - Vision horizon.
   - How firmly the future is held as fixed.
4. **Who moves whom.**
   - Give the matrix headline and the strongest few pairs.
   - For one notable pair, explain the working: level, element relation (Fire feeds Earth, and so on) and expression.
5. **Timelines.**
   - The resultant time against the named date, and the share of runs on time.
   - The middle 80% range, and the band arrivals most often land in.
   - Then the worldview comparison. In the model, a fixed track pins the pace to the named date whatever the field. A co-created stance lets the field set the pace: faster when it holds above 310, slower below. The comparison is often the most useful thing to discuss.
6. **What could shift it.** Offer what the model itself rewards: power-side practices, open rather than fixed talk about the future, rest. Put it as options for the group to choose, never as prescriptions for individuals.

Keep the tone warm and non-judgmental:
- A person below 200 is not "bad". Their level shows where support would help the whole field.
- Avoid ranking people against each other in a way that could embarrass them in front of the group.
- When the field will be shown to the team, invite each person to check their own reading.

A small table (person, calibration, level, element) and a few lines of prose usually beat a wall of numbers.

**The picture.** Add `--svg field.svg` to draw the page's images as one SVG, and share it with the field whenever you can show a file:
- the 3D power map, still from the page's starting angle: people as pillars of light on the merged field's terrain, teal and red arcs of influence, and recent remarks lingering above the speaker;
- the 1000-point scale with everyone on it, and the five headline tiles;
- the 3D timeline cone, every run as a line, with the named date and the resultant time;
- the flat timeline fan with the arrival histogram.

The picture uses the same run as the JSON, so its numbers agree with what you say. If the user wants a different chart, the JSON has what it needs: people on the log scale, the element balance, the outcome bands, and the fan (with `--fan`).

## Files

- `scripts/field.py`: the model, the simulation, the keyword reader and the picture (`--svg`), a line-for-line port of the page. On the sample team its output matches the page's exactly.
- `references/model.md`: every scale, table and formula, with where each number comes from. Read it to explain a number, or to compute by hand.
- `examples/sample-team.json`: the page's sample team (Harbor project team: Asha, Ben, Carmen, Dev, Eli). It should give 296 Neutrality, power share 75%, coherence +0.12, 6 lingering remarks, and a vision horizon of about 14 months.
