# cli-interface Specification

## Purpose

The `python -m voice2midi` command-line interface converts a vocal recording file into MIDI, CSV, and PNG outputs in one invocation. It is the first user-facing adapter over the reusable conversion core.

## Requirements

### Requirement: Single-file conversion command

The CLI SHALL be invoked as `python -m voice2midi <INPUT>` and SHALL decode WAV, FLAC, and MP3 files. It SHALL write `<stem>.mid`, `<stem>.csv`, and `<stem>.png` where `<stem>` is the input file name without extension, into the input file's directory by default or into the directory given by `-o, --output-dir <DIR>`. Existing output files SHALL be overwritten. On success it SHALL print each written path and the number of notes, and exit with code 0.

#### Scenario: Default output location

- **WHEN** the user runs `python -m voice2midi recordings/take1.wav`
- **THEN** `recordings/take1.mid`, `recordings/take1.csv`, and `recordings/take1.png` are written and the exit code is 0

#### Scenario: Custom output directory

- **WHEN** the user runs `python -m voice2midi take1.flac -o out` and `out` exists
- **THEN** `out/take1.mid`, `out/take1.csv`, and `out/take1.png` are written

---
### Requirement: Tuning options

The CLI SHALL expose these options with the listed defaults, passing them to the core: `--pitch-bend` (off), `--bend-range <1-24>` (2), `--fmin <HZ>` (65), `--fmax <HZ>` (1000), `--voicing-threshold <0-1>` (0.5), `--split-cents <CENTS>` (50), `--min-note-ms <MS>` (60). `--help` SHALL list all options with their defaults.

#### Scenario: Enable pitch bend with wider range

- **WHEN** the user runs `python -m voice2midi take1.wav --pitch-bend --bend-range 12`
- **THEN** the MIDI file contains an RPN bend range of 12 semitones and pitch bend events

---
### Requirement: Errors and exit codes

The CLI SHALL exit with code 2 and a usage message for invalid arguments (including out-of-range option values), and with code 1 and a one-line error message on stderr naming the file when the input cannot be read or decoded, the output directory does not exist, an output file cannot be written, or the core rejects the configuration. Outputs SHALL be replaced all together: when any output cannot be written, previously existing output files SHALL be left unchanged. Warnings (clamped pitch bend frames, zero notes transcribed) SHALL be printed to stderr without changing the exit code 0.

#### Scenario: Missing input file

- **WHEN** the user runs `python -m voice2midi missing.wav` and the file does not exist
- **THEN** stderr contains an error naming `missing.wav`, no output files are written, and the exit code is 1

#### Scenario: Output file cannot be replaced

- **WHEN** a previous run left `take1.mid` and `take1.csv` cannot be written (for example it is locked by another program)
- **THEN** stderr contains an error naming `take1.csv`, the exit code is 1, the previous `take1.mid` is left unchanged, and no temporary files remain

#### Scenario: Out-of-range bend range

- **WHEN** the user runs `python -m voice2midi take1.wav --bend-range 30`
- **THEN** a usage error is printed and the exit code is 2

#### Scenario: Silent recording

- **WHEN** the input file contains only silence
- **THEN** all three output files are written, stderr contains a warning that zero notes were transcribed, and the exit code is 0
