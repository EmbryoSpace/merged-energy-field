# The merged energy model, as the page implements it

This is the model in `merged-energy/index.html`, written out formula by formula. `scripts/field.py` follows it line for line. On the page's sample team, at the same instant, the script and the page agree to the last bit, simulation included.

Read the section you need:

1. [Reading schema](#1-reading-schema): what Claude returns for one person
2. [Power scale](#2-power-scale): levels, sides, outcome bands
3. [Vocabularies](#3-vocabularies): emotions, life events, channels, expression
4. [Personal calibration](#4-personal-calibration)
5. [Remarks](#5-remarks-lingering-and-future-talk)
6. [Influence matrix](#6-influence-of-a-on-b)
7. [Merged field](#7-merged-field)
8. [Vision horizon and future held fixed](#8-vision-horizon-and-future-held-fixed)
9. [Timelines](#9-timelines-the-simulation)
10. [Applying a reading](#10-applying-a-reading)
11. [Sensors (optional)](#11-sensors-optional)
12. [Keyword fallback reader](#12-keyword-fallback-reader)
13. [Sample team](#13-sample-team-and-its-numbers)

Notation: `log` is log10; `clamp(x, a, b)`; `round` is JavaScript's Math.round, which rounds halves up. "Now" is one instant used for everything.

---

## 1. Reading schema

This is what a reading of one speaker's check-in returns. It is the same JSON form the page asks Claude for:

```json
{"ch":{"m":0-10,"e":0-10,"p":0-10,"pr":0-10,"chi":0-10},
 "ex":{"t":-5 to 5,"w":-5 to 5,"a":-5 to 5,"d":-5 to 5},
 "emo":[{"id":"emotion id","sud":1-10,"quote":"their words"}],
 "ev":[{"id":"life event id","daysAgo":0-180,"quote":"their words"}],
 "time":"fixed" | "open" | "none", "timeQuote":"their words or empty",
 "level": one of 20, 30, 50, 75, 100, 125, 150, 175, 200, 250, 310, 350, 400, 500, 540, 600, 700,
 "summary":"one or two plain sentences on how they are",
 "confidence":"low" | "medium" | "high"}
```

| Field | Meaning | Range, default | Cleaning (cleanRead) |
|---|---|---|---|
| `ch.m` | Mental clarity and focus | 0 to 10, 6 is ordinary | rounded, clamped, missing = 6 |
| `ch.e` | Emotional steadiness | 0 to 10 | same |
| `ch.p` | Physical energy and health | 0 to 10 | same |
| `ch.pr` | Prana, vitality, aliveness | 0 to 10 | same |
| `ch.chi` | Flow and ease in the body | 0 to 10 | same |
| `ex.t` `ex.w` `ex.a` `ex.d` | Thoughts, words, actions, deeds: −5 contracting (blaming, withholding, avoiding, harming) to +5 expanding (generous, constructive, kind); 0 when not shown | −5 to 5 | rounded, clamped, missing = 0 |
| `emo[]` | Emotions clearly present now, with intensity as a SUD rating | up to 6; `sud` 1 to 10 | unknown ids and repeats dropped; `sud` rounded, missing = 5 |
| `ev[]` | Life events that happened to the speaker or close family, with days before the conversation | up to 4; `daysAgo` 0 to 180 | unknown ids and repeats dropped; missing `daysAgo` = 7 |
| `time` | `fixed`: the future is spoken of as set or unalterable. `open`: something they or the group can shape | | anything else = `none` |
| `level` | The reader's own nearest level on the scale. It is shown beside the computed calibration and never feeds the math | a level from the table | otherwise null |
| `summary` | Plain words, no diagnosis | up to 320 chars | |
| `confidence` | Use `low` when there is little to go on | | otherwise `medium` |

Every quote is copied from their words and is under 12 words.

## 2. Power scale

A logarithmic scale of levels of consciousness, from 20 to 1000. The level names and numbers follow a consciousness-calibration scale widely published since the 1990s; this skill is independent of, and not endorsed by, that scale's author or publisher. Below 200 the levels run on force; at 200, courage, they turn to power. A calibration takes the name of the highest level at or below it. For example, 296 is Neutrality.

| Calibration | Level | Emotion | Side |
|---:|---|---|---|
| 20 | Shame | humiliation | Force |
| 30 | Guilt | blame | Force |
| 50 | Apathy | despair | Force |
| 75 | Grief | regret | Force |
| 100 | Fear | anxiety | Force |
| 125 | Desire | craving | Force |
| 150 | Anger | hate | Force |
| 175 | Pride | scorn | Force |
| 200 | Courage | affirmation | Power |
| 250 | Neutrality | trust | Power |
| 310 | Willingness | optimism | Power |
| 350 | Acceptance | forgiveness | Power |
| 400 | Reason | understanding | Power |
| 500 | Love | reverence | Power |
| 540 | Joy | serenity | Power |
| 600 | Peace | bliss | Power |
| 700 to 1000 | Enlightenment | ineffable | Power |

The position on the scale is `norm(L) = (log clamp(L,20,1000) − log 20) / (log 1000 − log 20)`, from 0 to 1.

Outcome bands are for the level a timeline arrives at:

| Band | Range |
|---|---|
| Contracted | arrives in force, below 200 |
| Workable | 200 to 349 |
| Clear | 350 to 499 |
| Expansive | 500 and above |

## 3. Vocabularies

### Channels and expression

- Channels (0 to 10, default 6): `m` Mental, `e` Emotional, `p` Physical, `pr` Prana and vitality, `chi` Chi flow.
- Expression (−5 to +5, default 0): `t` Thoughts, `w` Words, `a` Actions, `d` Deeds.

### Five elements and seven centres

- Elements, in cycle order 0 to 4: Wood (anger, frustration, growth), Fire (joy, excitement, love), Earth (worry, care, trust), Metal (grief, letting go, clarity), Water (fear, stillness, peace).
- Generating cycle: Wood feeds Fire, Fire feeds Earth, Earth feeds Metal, Metal feeds Water, Water feeds Wood.
- Controlling cycle: Wood restrains Earth, Earth restrains Water, Water restrains Fire, Fire restrains Metal, Metal restrains Wood.
- Centres: Root (safety), Sacral (desire, creativity), Solar plexus (will, power), Heart (love, connection), Throat (expression), Third eye (insight), Crown (transcendence).

### Emotions (34)

Intensity is a SUD rating (subjective units of distress): 0 (none) to 10 (as strong as it gets).

| id | Emotion | Calibration | Element | Centre |
|---|---|---:|---|---|
| `shame` | Shame | 20 | Water | Root |
| `guilt` | Guilt | 30 | Earth | Solar plexus |
| `despair` | Hopelessness | 50 | Metal | Heart |
| `grief` | Grief | 75 | Metal | Heart |
| `sadness` | Sadness | 80 | Metal | Heart |
| `lonely` | Loneliness | 85 | Metal | Heart |
| `rejection` | Rejection | 90 | Fire | Heart |
| `fear` | Fear | 100 | Water | Root |
| `anxiety` | Anxiety | 100 | Water | Root |
| `worry` | Worry | 105 | Earth | Solar plexus |
| `doubt` | Doubt | 110 | Earth | Third eye |
| `overwhelm` | Overwhelm | 120 | Earth | Solar plexus |
| `jealousy` | Jealousy | 125 | Wood | Sacral |
| `craving` | Craving | 125 | Fire | Sacral |
| `anger` | Anger | 150 | Wood | Solar plexus |
| `resent` | Resentment | 150 | Wood | Heart |
| `frustration` | Frustration | 160 | Wood | Solar plexus |
| `critic` | Self-criticism | 170 | Metal | Throat |
| `pride` | Pride | 175 | Fire | Solar plexus |
| `courage` | Courage | 200 | Wood | Solar plexus |
| `trust` | Trust | 250 | Earth | Root |
| `calm` | Calm | 250 | Water | Third eye |
| `hope` | Hope | 310 | Wood | Heart |
| `enthus` | Enthusiasm | 310 | Fire | Sacral |
| `curious` | Curiosity | 320 | Wood | Third eye |
| `confident` | Confidence | 330 | Wood | Solar plexus |
| `accept` | Acceptance | 350 | Earth | Heart |
| `forgive` | Forgiveness | 350 | Metal | Heart |
| `clarity` | Clarity | 400 | Metal | Third eye |
| `gratitude` | Gratitude | 460 | Fire | Heart |
| `love` | Love | 500 | Fire | Heart |
| `compassion` | Compassion | 510 | Earth | Heart |
| `joy` | Joy | 540 | Fire | Heart |
| `peace` | Peace | 600 | Water | Crown |

### Life events (37), weights from Holmes and Rahe (1967)

Life change units measure how much adjustment an event asks for, welcome or not. Each event's weight fades with a half-life of `5 + 0.6 × units` days.

| id | Event | Units | Kind | Half-life, days | Category |
|---|---|---:|---|---:|---|
| `ev_spouse` | Death of spouse or partner | 100 | Hard | 65 | Loss |
| `ev_famdeath` | Death of close family member | 63 | Hard | 43 | Loss |
| `ev_friend` | Death of close friend | 37 | Hard | 27 | Loss |
| `ev_divorce` | Divorce | 73 | Hard | 49 | Loss |
| `ev_separation` | Separation from partner | 65 | Hard | 44 | Loss |
| `ev_ill` | Personal injury or illness | 53 | Hard | 37 | Health |
| `ev_famhealth` | Change in health of family member | 44 | Hard | 31 | Health |
| `ev_sleep` | Change in sleep habits | 16 | Hard | 15 | Health |
| `ev_eat` | Change in eating habits | 15 | Mixed | 14 | Health |
| `ev_fired` | Dismissal from work | 47 | Hard | 33 | Work |
| `ev_retire` | Retirement | 45 | Mixed | 32 | Work |
| `ev_business` | Business readjustment | 39 | Mixed | 28 | Work |
| `ev_newline` | Change to a different line of work | 36 | Mixed | 27 | Work |
| `ev_resp` | Change in responsibilities at work | 29 | Mixed | 22 | Work |
| `ev_boss` | Trouble with boss | 23 | Hard | 19 | Work |
| `ev_hours` | Change in work hours | 20 | Mixed | 17 | Work |
| `ev_marriage` | Marriage | 50 | Welcome | 35 | Home and family |
| `ev_reconcile` | Reconciliation with partner | 45 | Welcome | 32 | Home and family |
| `ev_pregnancy` | Pregnancy | 40 | Welcome | 29 | Home and family |
| `ev_newmember` | New family member | 39 | Welcome | 28 | Home and family |
| `ev_argue` | More arguments with partner | 35 | Hard | 26 | Home and family |
| `ev_childleaves` | Child leaving home | 29 | Mixed | 22 | Home and family |
| `ev_inlaws` | Trouble with in-laws | 29 | Hard | 22 | Home and family |
| `ev_move` | Change in residence | 20 | Mixed | 17 | Home and family |
| `ev_gather` | Family gathering | 15 | Welcome | 14 | Home and family |
| `ev_fin` | Change in financial state | 38 | Mixed | 28 | Money |
| `ev_mortgage` | Major mortgage or loan | 32 | Mixed | 24 | Money |
| `ev_foreclose` | Foreclosure | 30 | Hard | 23 | Money |
| `ev_achieve` | Outstanding personal achievement | 28 | Welcome | 22 | Growth and joy |
| `ev_school` | Beginning or ending school | 26 | Welcome | 21 | Growth and joy |
| `ev_habits` | Revision of personal habits | 24 | Welcome | 19 | Growth and joy |
| `ev_recreation` | Change in recreation | 19 | Welcome | 16 | Growth and joy |
| `ev_spiritual` | Change in spiritual practice | 19 | Welcome | 16 | Growth and joy |
| `ev_social` | Change in social activities | 18 | Welcome | 16 | Growth and joy |
| `ev_vacation` | Vacation | 13 | Welcome | 13 | Growth and joy |
| `ev_holiday` | Holiday season | 12 | Welcome | 12 | Growth and joy |
| `ev_violation` | Minor violation of the law | 11 | Hard | 12 | Growth and joy |

## 4. Personal calibration

`L = clamp(felt × vitality × expression × life events, 20, 1000)`

- **Felt, E.** Start from the person's emotions, `{id: intensity}`. Add each lingering remark of theirs (section 5). Then take the intensity-weighted geometric mean of the emotions' calibrations, counting only intensities above 0:
  `E = 10^(Σ s·log l ÷ Σ s)`. If there are no emotions, E = 250.
- **Vitality.** `V = mean(channels) ÷ 10`; factor `mV = 0.8 + 0.4·V` (0.8 to 1.2). Balance `= 1 − sdev(channels) ÷ 5`, with the population standard deviation. Balance is shown but does not enter L.
- **Expression.** `X = mean(t, w, a, d)`; factor `mX = 10^(0.1·X ÷ 5)` (0.79 to 1.26).
- **Life events.** For each event, `k = 0.5^(age days ÷ (5 + 0.6·units)) × units`, with age = max(0, now − when).
  - Hard events add `k` to load, St.
  - Welcome events add `0.6k` to lift, U, and `0.35k` to load.
  - Mixed events add `0.6k` to load.
  - Factor: `mS = 10^(−0.0012·St + 0.003·U)`.
- **Element mix and centre mix.** Each emotion's intensity goes to its element and centre, normalised to sum 1. With no emotions, the elements are 0.2 each and the centres 1/7 each.
- **Dominant element or centre.** The first largest share.

## 5. Remarks: lingering and future talk

A remark is something said in the meeting: `{who, at, text, emo[≤4], ev[≤3], time, k 1-10, ci}`. `ci` marks a check-in summary logged by applying a reading.

- **Into the speaker's feelings.** Only remarks that are not check-ins count here. `d = 0.5^(age ÷ 3 days)`. A remark with d < 0.02 is skipped. Each tagged emotion gains `0.6 × k × d` of intensity. The person's lingering impact is `imp = Σ d·k/10`, flagged when over 0.05.
- **Lingering count** (headline): the number of all remarks, check-ins included, with `0.5^(age ÷ 3 days) > 0.1`, that is, younger than about ten days.
- **Future talk** (stance), over all remarks:
  - weight `0.5^(age ÷ 14 days)`;
  - f = Σ over `fixed` remarks, o = Σ over `open` remarks;
  - fixed share `d = (f + 1) ÷ (f + o + 2)`.

## 6. Influence of A on B

`dl = log L_A − log L_B`

- **Level u:**
  - A ≥ 200, dl > 0: `min(1, 2.2·dl)`. Power lifts a lower field.
  - A ≥ 200, dl ≤ 0: `+0.05`. Steady support.
  - A < 200, dl < 0: `−min(0.8, −dl)`. Force drags a higher field.
  - A < 200, dl ≥ 0: `−0.15`. Counter-force: force meeting force.
- **Elements r** = `clamp(1.4 × Σ_a Σ_b el_A[a]·el_B[b]·G(a,b), −1, 1)`, where G(a,b) is:
  - +0.3 when they match (a = b);
  - +0.6 when a feeds b (b = a+1 mod 5);
  - −0.5 when a restrains b (b = a+2 mod 5);
  - −0.05 when a draws on b (a = b+1 mod 5);
  - −0.2 when a pushes back on its controller (all other pairs).
- **Resonance** `s = e^(−|dl| ÷ 0.12)`.
- **Expression x** = `clamp((X_A ÷ 5)·(0.5 + V_A), −1, 1)`.
- **Influence** `M = clamp(0.5·u + 0.3·r·(0.7 + 0.3·s) + 0.2·x, −1, 1)`. The three terms are the level, element and expression parts.

Verbs for a pair:

| M | Verb |
|---|---|
| > 0.25 | lifts |
| > 0.08 | supports |
| > −0.08 | is neutral to |
| > −0.25 | weighs on |
| otherwise | pulls down |

The matrix headline names the pair with the largest positive |M| ("X lifts the field most") and the pair with the largest negative |M| ("Y pulls down Z"). The page lists the six strongest pairs.

## 7. Merged field

People are ordered by creation, then id. Each person is weighted by `w = L·(0.5 + V)`.

- **Weighted level** `Lw = 10^(Σ w·log L ÷ Σ w)`. This is a weighted geometric mean, so higher levels weigh more.
- **Coherence** `C` = the mean of M over all ordered pairs, A ≠ B. With one person, C = 0. Words:
  - C > 0.08: mostly nourishing;
  - C < −0.08: mostly draining;
  - otherwise: mixed currents.
- **Merged field** `Lm = clamp(Lw × 10^(0.12·C), 20, 1000)`.
- **Power share** = Σ w over people at L ≥ 200, divided by Σ w.
- **Element and centre balance** = Σ w·mix ÷ Σ w. **Mean vitality** = mean V.

## 8. Vision horizon and future held fixed

- **Vision horizon** = `1 + 23·norm(Lm)^1.5` months, shown rounded ("about 14 months").
- **Futures in view** = `1 + round(8·norm(Lm)²)`.
- **Future held fixed** `D = 0.6·world + 0.4·d`, with d from section 5. The worldview weights are:

| Worldview | id | Weight | How it is said |
|---|---|---:|---|
| Fixed track | `fixed` | 0.85 | "We are headed for a set time. The course can't change." |
| Likely course | `prob` | 0.5 | "There is a probable path, and we can bend it." (default) |
| Co-created | `open` | 0.15 | "The time and the outcome are ours to make." |

The headline reads: "D%: worldview, plus round(f) fixed and round(o) open remarks".

## 9. Timelines (the simulation)

### Inputs

From the circle:

| Field | Meaning | Default |
|---|---|---|
| `date` | The named date, local midnight | three months ahead |
| `intent` | The vision level, a level from 200 to 700 | 400 |
| `prac[]` | Practices, from the table below | none |
| `seed` | Random seed | 7 |
| `world` | Worldview | `prob` |

### Practices

| id | Practice | Side | Drift per month | Volatility × | Coherence + | Pace × |
|---|---|---|---:|---:|---:|---:|
| `tap` | Tapping round before meetings | Power | +0.020 | 0.9 | +0.05 | 1 |
| `intent` | Shared intention, spoken each week | Power | +0.015 | 1 | +0.10 | 1.03 |
| `grat` | Gratitude round | Power | +0.012 | 1 | +0.04 | 1 |
| `forgive` | Forgiveness and release work | Power | +0.018 | 0.95 | +0.06 | 1 |
| `breath` | Coherence breathing or meditation | Power | +0.012 | 0.8 | +0.05 | 1 |
| `rest` | Protected rest and recovery | Power | +0.010 | 0.9 | +0.03 | 1.05 |
| `truth` | Honest dialogue, no hidden agendas | Power | +0.020 | 1.1 | +0.08 | 1.04 |
| `celebrate` | Celebrating milestones | Power | +0.010 | 1 | +0.04 | 1.02 |
| `push` | Deadline pressure and overwork | Force | −0.015 | 1.2 | −0.04 | 1.12 |
| `fear` | Fear-based messaging | Force | −0.025 | 1.3 | −0.06 | 1 |
| `blame` | Blame and fault-finding | Force | −0.030 | 1.15 | −0.10 | 0.95 |
| `avoid` | Avoiding hard conversations | Force | −0.010 | 0.9 | −0.06 | 0.97 |

Practices combine as follows: drift and coherence add; volatility and pace multiply.

### Set-up

- `planM = max(0.5, (named date − now) ÷ 30.44 days)` months.
- Horizon `H = min(36, max(1.8·planM, planM + 3))`, in 72 steps of `dt = H/72`.
- `y0 = log Lm`, `yI = log intent`, `yRef = log 310`, `r0 = 1/planM`.
- `coh = clamp((C+1)/2 + Σ practice coherence, 0, 1)`.
- `σ = 0.05·Π volatility·(1 − 0.7·D) + 0.01`.
- `damp = (1 − D)^1.5`.
- The anchor equals D.

### Each run, each step

```
hold  = 1 if 10^y ≥ 200 else 0.4
drift = (Σ practice drift + 0.25·(yI − y)·hold)·damp + 0.2·(nearest level on the map, in log − y)
y     = clamp(y + drift·dt + σ·√dt·gauss(), log 20, log 1000)
inc   = ((1 − D)·r0·(y/yRef)^3·(0.8 + 0.4·coh)·Π pace + D·r0)·dt
P    += inc; the first time P ≥ 1, arrival = k·dt − (P − 1)/inc·dt and the arrival level is 10^y
```

Work moves at the planned pace when the field holds at 310, faster above it and slower below. A group that holds the future as fixed enacts the expected pace: a share D of each step follows the named date, whatever the field.

### Random numbers

The generator is Park–Miller:

- `s = (|floor(seed)| mod 2147483646) + 1`;
- each draw: `s = s·16807 mod 2147483647`, giving `s/2147483647`;
- `gauss() = √(−2 ln u)·cos(2π·u2)`, redrawing u while it is 0.

The page's main run uses N = 160 and keeps the paths. Each worldview comparison uses N = 120. Every run starts from the same seed, so results repeat exactly.

### Results

- Sort the arrivals, counting no arrival as infinity. `a10, a50, a90` = sorted[floor((N−1)·p)], or none if infinite.
- **Resultant time** = now + a50 × 30.44 days. It is "on the named date" within ±3 days; otherwise "N days/months before/after".
- **On time** = share of runs arriving by planM.
- **Middle 80%** = a10 to a90.
- **Outcomes**: share of all runs arriving in each band, plus "not yet arrived" (beyond H). The most frequent band is reported as "Most often arrives …".
- **Arrive at 200 or above** = share of runs arriving at L ≥ 200.
- **Field on arrival** = the median arrival level (linear interpolation).
- **Fan** = 10/25/50/75/90% quantiles of the paths at each step. The page stores paths as float32; the script does too.
- **Worldview comparison**: the same simulation for each of the three worldviews, with `D = 0.6·weight + 0.4·d`.

## 10. Applying a reading

This is the page's Apply button, and `field.py` does it for any person with a `reading`.

1. Set the person's channels and expression to the reading's. Set their emotions to `{id: sud}` from the reading. This replaces, not adds.
2. For each reading event, set `at = when − daysAgo` days. Add it unless the person already has the same event within 14 days of that time.
3. Log a check-in remark:
   - `ci: true`, `k = 5`, `at = when`;
   - text "Check-in: " + summary;
   - emotions: the reading's top 3 by sud;
   - events: those with daysAgo < 14, at most 3;
   - `time` from the reading.
   Check-ins count for lingering and future talk, but do not add to anyone's feelings. The reading already set those.
4. `when` is the conversation date. If that is today, `when` is now. An earlier date means local noon that day, but never later than now. The transcript itself is not stored.

## 11. Sensors (optional)

A reading's score follows straight lines between set points. Light is on a log scale. Freshness is `0.5^(age ÷ half-life)`, and under 0.05 a reading no longer counts.

- **Sensed channel** = Σ(freshness × score) ÷ Σ freshness, over the readings that bear on it.
- **Blended channel** = `own + 0.5 × newest freshness × (sensed − own)`. It replaces the hand-set channel in vitality and balance. Readings inform the field; they do not override what people say of themselves.
- Temperatures from 45 to 120 are read as Fahrenheit.
- Values outside the range are refused, and readings older than seven days are dropped.

| id | Reading | Unit | Kind (half-life) | Channels | Score curve (value: score) |
|---|---|---|---|---|---|
| `hr` | Heart rate | bpm | body (30 min) | p, pr | 50: 8.5; 62: 8; 75: 6.8; 90: 5; 110: 3; 140: 2 |
| `hrv` | Heart rate variability (RMSSD) | ms | body (30 min) | e, chi, pr | 12: 3; 25: 5; 40: 6.8; 60: 8; 90: 9 |
| `coh` | Heart coherence | of 10 | body (30 min) | e, chi | 0: 3; 3: 5; 6: 7.5; 10: 9.5 |
| `br` | Breathing rate | per min | body (30 min) | chi, e | 5: 9; 7: 8.5; 10: 7.5; 14: 6; 20: 4; 28: 2.5 |
| `eda` | Skin conductance | µS | body (30 min) | e | 1: 8; 4: 6.5; 10: 4.5; 20: 2.5 |
| `att` | Attention on the page | % | page (5 min) | m | 20: 4; 50: 5.5; 80: 7.5; 100: 8 |
| `rst` | Restlessness on the page | % | page (5 min) | m, chi | 5: 8; 25: 7; 50: 5.5; 80: 3.5; 100: 2.5 |
| `co2` | CO₂ in the room | ppm | room (60 min) | m, pr | 450: 9; 700: 8.5; 1000: 6.5; 1400: 4.5; 2500: 2.5 |
| `pm25` | Fine particles, PM2.5 | µg/m³ | room (60 min) | pr, p | 5: 9; 12: 8; 35: 5.5; 55: 4; 150: 2 |
| `noise` | Sound level | dB | room (60 min) | m, e | 30: 9; 40: 8.5; 50: 7.5; 60: 6; 70: 4.5; 85: 2.5 |
| `lux` | Light | lux | room (60 min) | pr, m | 10: 3; 100: 5; 300: 7; 750: 8.5; 5000: 9 (log scale) |
| `temp` | Temperature | °C | room (60 min) | p | 12: 3.5; 17: 6; 20: 8; 23: 8.5; 26: 6.5; 30: 4; 35: 2.5 |
| `hum` | Humidity | % | room (60 min) | p, pr | 15: 4; 30: 6.5; 40: 8.5; 60: 8.5; 70: 6.5; 85: 4 |
| `mag` | Magnetic field | µT | room (60 min) | none | Shown only. It changes no channel, as nothing shows it reflects a person's energy |

## 12. Keyword fallback reader

The page uses this reader when Claude is not available ("keyword reading", always `confidence: low`). The exact patterns are in `scripts/field.py`: `KW_EMO`, `KW_EV`, `FIXED`, `OPEN`, `CHW`, `EXW`. They are copied from the page, and the port gives the same output on the page's sample transcript.

- **Splitting a transcript by speaker.**
  - VTT `<v Name>` lines, SRT cue numbers and timestamps are recognised and skipped as needed.
  - "Name: words" lines count when Name is a known person.
  - Otherwise a Capitalised name of one to three words, up to 30 characters, followed by a colon, counts, unless it is a word like Notes, Today or Summary, or a weekday or month.
  - Lines without a label go to the last speaker.
  - At most 12 speakers. Speakers with fewer than 3 words are dropped.
- **Matching a speaker to a person**, in order: the exact name (case and punctuation ignored), then a unique first name, then initials for a two-word name. Otherwise the speaker is a new person.
- **Per speaker.** The text is split into sentences, and a "hit" is a sentence that matches a pattern.
  - **Emotions.** For each of 29 emotion patterns with hits, `sud = clamp(3 + 2·hits + 1 if an intensifier (really, so, very, extremely, totally, completely, incredibly) is in a hit, 2, 9)`. Keep the top 6 by sud.
  - **Events.** For each of 21 event patterns, the first hit gives `daysAgo` from its wording. Keep the first 4. Illness and death are split by whether family words appear (mom, dad, partner, kid…).
  - **`daysAgo` from wording:**
    - today, this morning: 0;
    - yesterday, last night: 1;
    - "N days/weeks/months/years ago": N × 1/7/30/365, capped at 180;
    - last week: 7;
    - this week, on a weekday, the weekend, recently, lately: 3;
    - last month: 30;
    - this month: 14;
    - this or last year: 120;
    - anything else: 7.
  - **Channels.** `pos` = emotions at 200 or above; `neg` = the rest.
    - `e = clamp(round(6 + 1.2·(pos − neg)), 1, 10)`.
    - m, p, pr, chi: `clamp(round(6 + 1.5·(positive hits − negative hits)), 1, 10)`. Examples: focus/sharp vs scattered/foggy; gym/walk/sleeping well vs tired/sick/not sleeping; energised/refreshed vs drained/burnt out; calm/grounded/breath vs stuck/tense/restless.
  - **Expression.**
    - `t = clamp(round(1.2·(pos − neg) + open hits − fixed hits), −5, 5)`.
    - w, a, d: `clamp(round(1.5·(positive − negative hits)), −5, 5)`. Words loses 1 more when fixed-future talk appears.
  - **Future.** `fixed` if fixed hits outnumber open hits; else `open` if there are any open hits; else `none`.
    - Fixed: no matter what, inevitable, bound to, going to slip/fail, can't change, too late, headed for, is coming, anyway…
    - Open: we could, we can, let's, what if, if we, choose, possible, imagine, options, try, could still, create.
  - **Summary.** "Mentions a, b, c; event names; speaks of the future as …".
- **Tagging one meeting remark** (`field.py tag`):
  - emotions: the first 3 patterns that match;
  - events: the first 2;
  - time: fixed if only fixed talk matches; open if open talk matches, alone or with fixed;
  - `k = clamp(5 + 1 if "!" + 1 if an intensifier + 1 if more than one emotion, 1, 9)`.

## 13. Sample team and its numbers

The page's sample circle is in `examples/sample-team.json`:

- Harbor project team, heading toward a prototype launch four months ahead.
- Likely course; vision 400; practices tapping, honest dialogue, and avoiding hard conversations; seed 11.
- Five people, Asha, Ben, Carmen, Dev and Eli, with six remarks from the last 26 hours.

The page and `field.py` both show:

| Measure | Value |
|---|---|
| Asha | 286 Neutrality, Wood |
| Ben | 112 Fear, Earth |
| Carmen | 104 Fear, Metal |
| Dev | 474 Reason, Fire |
| Eli | 111 Fear, Wood |
| Merged field | 296 Neutrality: trust, power side of the 200 line |
| Power share | 75% |
| Coherence | +0.12, mostly nourishing |
| Lingering | 6 remarks |
| Vision horizon | about 14 months, 5 futures in view |
| Future held fixed | 50%: likely course, plus 2 fixed and 2 open remarks |
| Matrix | Dev lifts the field most; Carmen pulls down Dev |
| Resultant time | about 5 days before the named date, 95% on time; most often arrives clear (57%) |

The date of the resultant time moves with the day you run it, because the named date is "four months from now".
