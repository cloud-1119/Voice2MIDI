# note-transcription Specification

## Purpose

Note transcription turns a continuous pitch curve into discrete, quantized MIDI notes with start time, end time, pitch, and velocity. It converts sung melodies into editable note data.

## Requirements

### Requirement: Voiced segments become notes

The transcriber SHALL treat a frame as voiced only when its voiced flag is set and its confidence is at least the voicing threshold (default 0.5). Each maximal run of consecutive voiced frames SHALL be a candidate segment; an unvoiced frame SHALL end the current note.

#### Scenario: Gap between two phrases

- **WHEN** the curve has 50 voiced frames at 6000 cents, 20 unvoiced frames, then 50 voiced frames at 6200 cents
- **THEN** two notes are produced: MIDI 60 then MIDI 62, with a rest between them

---
### Requirement: Pitch-change splitting with minimum duration

Within a voiced segment the transcriber SHALL start a new note when the pitch stays more than the split threshold (default 50 cents) away from the current note's running median pitch for at least the minimum note duration (default 60 ms). Notes shorter than the minimum note duration SHALL be discarded. Split threshold and minimum note duration SHALL be configurable.

#### Scenario: Stepwise melody is split

- **WHEN** a single voiced segment holds 6000 cents for 300 ms then 6400 cents for 300 ms
- **THEN** two notes are produced, MIDI 60 then MIDI 64, with the boundary within ±20 ms of 0.300 s

#### Scenario: Vibrato does not split

- **WHEN** a voiced segment of 1.0 s oscillates around 6900 cents with ±40 cents depth at 5.5 Hz
- **THEN** exactly one note of MIDI 69 is produced

#### Scenario: Short blip is discarded

- **WHEN** a voiced segment is only 40 ms long with default settings
- **THEN** no note is produced for it

#### Scenario: Lowered minimum duration keeps short notes

- **WHEN** the minimum note duration is 30 ms and a single voiced segment holds 6000 cents for 300 ms, 6400 cents for 50 ms, then 6000 cents for 300 ms
- **THEN** three notes are produced: MIDI 60, 64, 60

---
### Requirement: Note pitch is the rounded median

Each note's MIDI pitch SHALL be the median of its frames' MIDI cents, divided by 100 and rounded to the nearest integer, clamped to 0–127.

#### Scenario: Median rounding

- **WHEN** a note's frames have MIDI cents [6040, 6045, 6060, 6060, 6070, 6080]
- **THEN** the note pitch is MIDI 61 (median 6060 → 60.6 → 61)

---
### Requirement: Velocity from loudness

Each note's velocity SHALL be derived from the RMS level of the mono samples spanning the note: level in dBFS mapped linearly from -60 dBFS → 1 to 0 dBFS → 127, rounded and clamped to 1–127.

#### Scenario: Velocity mapping

| RMS level | Expected velocity | Notes |
| --------- | ----------------- | ----- |
| 0 dBFS | 127 | full scale |
| -30 dBFS | 64 | midpoint |
| -80 dBFS | 1 | clamped floor |

- **WHEN** a note's sample span has the RMS level in the table
- **THEN** its velocity is the expected value
