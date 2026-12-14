# transcription-output Specification

## Purpose

Transcription output writes the pitch curve and transcribed notes to files: a Standard MIDI File, a CSV pitch-curve data file, and a PNG chart that overlays the continuous voice pitch curve on the note blocks for visual accuracy checks.

## Requirements

### Requirement: MIDI file with quantized notes

The system SHALL write a Standard MIDI File, format 0, 480 ticks per quarter note, with a tempo of 120 BPM (500000 µs per quarter), containing one note-on/note-off pair per transcribed note on MIDI channel 1. Tick positions SHALL be computed as round(seconds × 960).

#### Scenario: Single note timing

- **WHEN** one note MIDI 60, velocity 100, from 0.5 s to 1.0 s is written
- **THEN** the file contains a note-on for key 60 velocity 100 at tick 480 and a matching note-off at tick 960

#### Scenario: No notes

- **WHEN** the note list is empty
- **THEN** a valid MIDI file containing only the tempo event and end-of-track is written

---
### Requirement: Optional pitch bend preserves slides and vibrato

When pitch bend is enabled, the MIDI file SHALL begin with an RPN 0 sequence (CC101=0, CC100=0, CC6=bend range in semitones, CC38=0) and SHALL contain, during each note, one pitch bend event per pitch frame encoding the frame's deviation from the note's MIDI pitch, scaled so that ±bend range maps to ±8191. Bend SHALL reset to center (0) at each note-off. Bend range SHALL default to 2 semitones and SHALL accept integers 1–24. Deviations beyond the bend range SHALL be clamped, and the count of clamped frames SHALL be reported as a warning. When pitch bend is disabled, no RPN or pitch bend events SHALL be written.

#### Scenario: Bend value scaling

| Bend range | Deviation | Expected bend value | Notes |
| ---------- | --------- | ------------------- | ----- |
| 2 | +100 cents | +4096 (±1) | half range |
| 2 | -200 cents | -8191 | full range |
| 2 | +350 cents | +8191, clamp counted | clamped |
| 12 | +600 cents | +4096 (±1) | wide range |

- **WHEN** a frame with the given deviation is written with the given bend range
- **THEN** the pitch bend value is as expected

#### Scenario: Pitch bend disabled by default

- **WHEN** output is written without enabling pitch bend
- **THEN** the MIDI file contains no pitch bend events and no RPN control changes

---
### Requirement: CSV pitch curve data

The system SHALL write a UTF-8 CSV file with header `time_s,f0_hz,midi_cents,confidence,voiced` and one row per pitch frame in time order. `time_s` SHALL have 3 decimals, `f0_hz` 2 decimals, `midi_cents` 1 decimal, `confidence` 3 decimals, and `voiced` SHALL be `1` or `0`. For unvoiced frames `f0_hz` and `midi_cents` SHALL be empty.

#### Scenario: Voiced and unvoiced rows

- **WHEN** the curve has a voiced frame at 0.005 s with f0 440 Hz, confidence 0.97 and an unvoiced frame at 0.015 s with confidence 0.12
- **THEN** the CSV rows are `0.005,440.00,6900.0,0.970,1` and `0.015,,,0.120,0`

---
### Requirement: PNG pitch curve chart

The system SHALL write a PNG image of 1600 × 600 pixels whose x axis is time in seconds and whose y axis is MIDI pitch with note-name labels. The chart SHALL draw each transcribed note as a filled rectangle spanning its start/end time at its pitch, and SHALL draw the voiced pitch-curve frames as a continuous line broken at unvoiced frames. The y axis range SHALL cover all notes and voiced frames with one semitone of margin; when there are no voiced frames the y axis SHALL default to MIDI 48–72.

#### Scenario: Chart is produced

- **WHEN** a curve with voiced frames and notes is rendered
- **THEN** a decodable PNG file of 1600 × 600 pixels is written

#### Scenario: Chart without voiced frames

- **WHEN** a curve with no voiced frames and no notes is rendered
- **THEN** a decodable PNG file of 1600 × 600 pixels is still written
