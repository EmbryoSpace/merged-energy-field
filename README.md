# Merged energy field

A skill for facilitators and teams. Claude reads each person's own check-in into a reading on a logarithmic power scale of consciousness, from 20 to 1000. At 200, courage, the scale turns from force to power. Claude then merges everyone into one shared field, simulates the team's timelines toward a date they name, and draws the result as a picture.

![The merged field of the sample team: a 3D power map, the scale, the headline figures and the timeline cone](docs/sample-field.svg)

## What it does

- **Reads check-ins.** Paste, upload or dictate a check-in round: transcripts, VTT or SRT captions, or meeting notes. Claude turns each speaker's words into a reading: the emotions present with a SUD intensity (subjective units of distress, 1 to 10), five energy channels (mental, emotional, physical, vitality and chi flow), how they express themselves, and recent life events.
- **Merges the field.** It finds each person's calibration, then the merged level of the whole group. It also gives the power share, coherence, who lifts or drags whom, the remarks still lingering in the room, the vision horizon, and how firmly the group holds the future as fixed.
- **Simulates timelines.** It runs the months ahead many times toward the named date. You get the resultant time, the share of runs on time, the band the work most often arrives in, and the same group held three ways: as a fixed track, a likely course, or co-created.
- **Draws the picture.** One SVG holds a 3D power map, with people as pillars of light on the merged terrain and arcs of influence between them. It also holds the scale with everyone on it, the headline figures, a 3D timeline cone, and a flat timeline fan.

## How to use it

Install the plugin, then ask Claude in plain words. For example:

- "Here's the transcript of this morning's check-in. Map our merged energy field for the launch on March 15."
- "Run the merged energy field on the sample team and draw it."
- "How would the timeline change if we held the date as co-created instead of fixed?"

On claude.ai and in the Claude apps, the skill needs file creation and code execution turned on, under Settings, Capabilities. In Claude Code, it needs Python 3.7 or later.

## Consent and privacy

Claude asks for consent before it reads anyone. Each person should agree to be read, and should be able to see and correct their own reading. The skill never reads someone from another person's account of them.

Everything is computed inside your conversation. Nothing is sent anywhere.

## What it runs

The skill has one script: `skills/merged-energy-field/scripts/field.py`, readable Python that uses only the standard library. Claude runs it on a team file in JSON. The script:

- reads the team file or transcript you give it;
- prints the merged field and timelines as JSON;
- writes a file only when asked to: the picture (`--svg`) or an updated team file (`apply -o`);
- makes no network requests, reads no environment variables or credentials, and installs nothing.

## Limits

This is a reflective mapping for group conversation, not a measurement, a diagnosis, or medical or psychological advice. A reading below 200 is not a judgement of a person. It shows where support would help the whole field. The timelines are a simulation of one model, not a forecast.

## Background

The level names and numbers follow a consciousness-calibration scale widely published since the 1990s. This project is independent of that scale's author and publisher, who have not endorsed it. The life-event weights come from Holmes and Rahe's Social Readjustment Rating Scale (1967).

## Files

- `skills/merged-energy-field/SKILL.md`: how Claude reads check-ins, runs the model and presents the field.
- `skills/merged-energy-field/references/model.md`: every scale, table and formula.
- `skills/merged-energy-field/scripts/field.py`: the model, the simulation, the keyword reader and the picture.
- `skills/merged-energy-field/examples/sample-team.json`: a fictional sample team.

## License

MIT. See `LICENSE`.
