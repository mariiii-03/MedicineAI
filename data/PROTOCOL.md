# Recording protocol for the TachyCam evaluation dataset

Goal: measure how closely TachyCam's breathing rate matches a careful manual count, on
people the method was never tuned on. Decide everything below **before** recording.

## Participants and consent
- Adults (18+) only. Each person agrees, after reading this page, to be filmed from the
  neck to the waist. Keep a written or recorded "yes" for every participant.
- Explain that videos stay on the team's machines and are never published. Only the
  motion signals extracted from them (`data/signals/*.npz`) become public.
- Anyone may stop at any time and ask for their clips to be deleted.

## Safety
- Sit down for every clip. Fast rates (44 and 52 per minute) are shallow, quick breaths,
  not deep ones.
- Rest about 1 minute between clips. Stop at once if anyone feels dizzy or tingly.

## Setup
- Phone resting on a table or stand (not hand-held), about 0.5-1 m from the person, landscape.
- Frame from the neck to the waist. **No faces.** Turn the microphone off or mute it.
- Normal room light for the `normal` condition; plain or patterned clothing both fine.

## Clips (30 seconds each)
Rates: 12, 24, 36, 44 and 52 breaths/min. They sit on both sides of the WHO IMCI
cutoffs of 40 and 50. Use any metronome app set to the rate; breathe in on each beat.

Conditions (one clip per rate per condition):
- `normal`: good light, sitting still.
- `hard`: pick one per person and write it in the label row, e.g. `low_light`,
  `hoodie`, `talking`, `small_movement`.

That gives 10 clips per person. Four people = 40 clips, about 20 minutes of filming.

## Reference standard: two independent manual counts
- Two people watch each clip separately and count every breath (one rise and fall of the
  chest) over the full 30 seconds. They do not see each other's count or TachyCam's output.
- Write both counts in `count_a` and `count_b`. The reference rate is their mean x 2.

## Files
- Save each video as `data/raw/<clip_id>.mp4` (gitignored). `clip_id` uses letters, digits,
  `_`, `.` and `-` only, e.g. `S3_44_normal`.
- Add one row per clip to `data/labels.csv`, using `data/labels.template.csv` as the pattern:

| column | meaning |
|---|---|
| clip_id | file name without extension |
| subject | person code: S1, S2, ... (never a name) |
| condition | `normal` or the hard condition used |
| duration_s | length of the clip that was counted (30) |
| count_a, count_b | the two manual counts |
| target_bpm | metronome rate |

## Dev/test split (fixed in advance)
`configs/default.yaml` lists the dev subjects (`S1`, `S2`). Only their clips are used to tune
the quality gate (`eval/tune.py`). Every other subject is held-out test data and is scored
once, by `eval/evaluate.py`, after tuning is frozen.

## What this dataset can and cannot show
It shows agreement on adults imitating children's breathing rates under controlled
conditions. It cannot show accuracy on infants, on sick children, or in clinics.
