# desktop-gui Specification

## Purpose

The desktop GUI is a PySide6 window that lets a user pick a vocal recording, tune conversion parameters, convert in the background, inspect the result in an interactive pitch preview, and save the MIDI, CSV, and PNG outputs. It is the second user-facing adapter over the conversion core, sharing the conversion pipeline and output writing with the CLI.

## Requirements

### Requirement: GUI launch and optional dependency

The system SHALL open the main window titled "Voice2MIDI" when the user runs `python -m voice2midi.gui` or `voice2midi-gui`. PySide6 SHALL be declared as the optional dependency group `gui`, and the CLI SHALL keep working without PySide6 installed. When PySide6 is not installed, launching the GUI SHALL print `error: PySide6 is not installed; run: pip install -e .[gui]` to stderr and exit with code 1 without a traceback.

#### Scenario: Launch without PySide6

- **WHEN** the user runs `voice2midi-gui` in an environment where PySide6 is not installed
- **THEN** stderr contains `error: PySide6 is not installed; run: pip install -e .[gui]`, no traceback is printed, and the exit code is 1

#### Scenario: CLI without PySide6

- **WHEN** PySide6 is not installed and the user runs `python -m voice2midi take1.wav`
- **THEN** the CLI converts the file exactly as before and exits with code 0

---
### Requirement: Parameter inputs mirror the CLI

The window SHALL provide inputs for lowest pitch (Hz, > 0, default 65), highest pitch (Hz, > 0, default 1000), voicing threshold (0–1, default 0.5), split cents (> 0, default 50), minimum note length (ms, > 0, default 60), a pitch bend checkbox (default off), and bend range (integer 1–24, default 2). The inputs SHALL NOT accept values outside these ranges. The bend range input SHALL be editable only while the pitch bend checkbox is checked.

#### Scenario: Defaults on startup

- **WHEN** the window opens
- **THEN** the inputs show 65, 1000, 0.5, 50, 60, pitch bend unchecked, and bend range 2 disabled

#### Scenario: Bend range follows the checkbox

- **WHEN** the user checks the pitch bend checkbox
- **THEN** the bend range input becomes editable, and it becomes disabled again when the checkbox is unchecked

---
### Requirement: Background conversion

The window SHALL enable the Convert button only when an input file is selected. Pressing Convert SHALL decode the file and run the shared conversion pipeline on a background thread using the parameter values captured at the moment of the press, so that the window keeps processing events during conversion. While a conversion runs, the Convert and Save buttons SHALL be disabled. On success, the preview SHALL show the full time range of the new result and the status bar SHALL show `音符數：N` followed by any warnings (zero notes transcribed, clamped pitch bend frames). If any parameter is changed after a successful conversion, the status bar SHALL append `參數已變更，尚未重新轉換`.

#### Scenario: Successful conversion

- **WHEN** the user selects a WAV file containing a 440 Hz tone and presses Convert
- **THEN** the Convert button is disabled until the conversion finishes, the preview shows notes at A4, and the status bar shows the note count

#### Scenario: Silent recording

- **WHEN** the selected file contains only silence and the user presses Convert
- **THEN** the status bar shows `音符數：0` together with a zero-notes warning and Save becomes enabled

#### Scenario: Parameters changed after conversion

- **WHEN** a conversion has succeeded and the user then changes the split cents value
- **THEN** the status bar appends `參數已變更，尚未重新轉換` and the preview keeps showing the previous result

---
### Requirement: Conversion errors keep the previous preview

When decoding fails, the core rejects the configuration, or the output directory does not exist, the window SHALL show a one-line message in the status bar naming the file or directory and the reason, SHALL NOT open an error dialog, and SHALL keep showing the previous successful preview and result.

#### Scenario: Inverted pitch range

- **WHEN** a previous conversion succeeded and the user sets lowest pitch 1000 and highest pitch 500 and presses Convert
- **THEN** the status bar shows the core's message that fmin must be lower than fmax and the preview still shows the previous result

#### Scenario: Undecodable file

- **WHEN** the selected file is a text file renamed to `bad.wav` and the user presses Convert
- **THEN** the status bar shows `無法解碼音檔：bad.wav` with the reason

---
### Requirement: Saving outputs

The Save button SHALL be enabled only when a conversion result exists. Saving SHALL write `<stem>.mid`, `<stem>.csv`, and `<stem>.png` of the currently displayed result into the selected output directory, or into the input file's directory when none is selected, where `<stem>` is the input file name without extension. The written files SHALL be byte-identical to what the CLI produces for the same input and parameters. When any of the three files already exists, the window SHALL ask for confirmation listing the existing files, and SHALL write nothing if the user cancels. Writing SHALL replace all three files or none; on failure the status bar SHALL show `無法寫入：<file name>` with the reason, existing files SHALL be left unchanged, and no temporary files SHALL remain.

#### Scenario: Save next to the input

- **WHEN** the user converts `recordings/take1.wav` with no output directory selected and presses Save
- **THEN** `recordings/take1.mid`, `recordings/take1.csv`, and `recordings/take1.png` are written and match the CLI output for the same parameters byte for byte

#### Scenario: Cancel overwrite

- **WHEN** `take1.mid` already exists in the output directory and the user cancels the overwrite confirmation
- **THEN** no file in the output directory is modified

#### Scenario: Locked output file

- **WHEN** a previous `take1.mid` exists and `take1.csv` cannot be replaced because another program locks it
- **THEN** the status bar shows `無法寫入：take1.csv`, the previous `take1.mid` is unchanged, and no `.tmp` file remains

---
### Requirement: Interactive pitch preview

The preview SHALL draw the transcribed notes as filled rectangles and the voiced pitch-curve frames as a line broken at unvoiced frames, with note-name labels on the pitch axis and time labels in seconds. The pitch range, time tick interval, and note names SHALL come from the same core chart-layout functions used by the PNG chart. The mouse wheel SHALL zoom the time axis around the time under the cursor, left-button dragging SHALL pan the time axis, and double-clicking SHALL reset to the full time range. The visible time range SHALL always stay within `[0, duration]`, SHALL be no narrower than `min(0.1 s, duration)`, and no wider than `duration`. Hovering SHALL show a tooltip for the frame nearest the cursor time: for a voiced frame, the time with 3 decimals, the note name with signed cent deviation, and the frequency with 1 decimal; for an unvoiced frame, the time and `無聲`.

#### Scenario: Zoom and pan stay within bounds

- **WHEN** the visible range is the full 0–10 s of a recording
- **THEN** zoom and pan operations produce the visible ranges in the example below

##### Example: viewport operations on a 10 s recording

| Starting range | Operation | Resulting range | Notes |
| -------------- | --------- | --------------- | ----- |
| 0–10 s | zoom factor 2 anchored at 5 s | 2.5–7.5 s | zoom in around the cursor |
| 0–10 s | zoom factor 2 anchored at 0 s | 0–5 s | anchor at the start |
| 2.5–7.5 s | pan +5 s | 5–10 s | clamped at the end |
| 2.5–7.5 s | pan -5 s | 0–5 s | clamped at the start |
| 0–10 s | zoom factor 0.5 anchored at 5 s | 0–10 s | cannot zoom out past the full range |
| 4.95–5.05 s | zoom factor 2 anchored at 5 s | 4.95–5.05 s | minimum width 0.1 s |
| 2.5–7.5 s | double-click | 0–10 s | reset |

#### Scenario: Hover tooltip

- **WHEN** the cursor hovers over a time whose nearest frame is voiced or unvoiced
- **THEN** the tooltip text is as in the example below

##### Example: tooltip text

| Nearest frame | Tooltip |
| ------------- | ------- |
| 1.234 s, voiced, 443.1 Hz, 6912.0 midi cents | `1.234 s　A4 +12¢　443.1 Hz` |
| 2.000 s, voiced, 261.63 Hz, 6000.0 midi cents | `2.000 s　C4 +0¢　261.6 Hz` |
| 3.500 s, unvoiced | `3.500 s　無聲` |

---
### Requirement: Nordic colour theme

The window SHALL apply a single stylesheet built from the ten-colour palette: Matte Black #1A1A1A, Slate Gray #333D42, Forest Green #1E352F, Mossy Sage #3A5040, Muted Teal #4A6B6C, Smoky Blue #5C7A89, Dusty Turquoise #83A6A5, Tundra Green #A3B19B, Cool Gray #D0D7D7, Arctic White #F4F7F6. Every colour used by the window stylesheet and the preview drawing SHALL be one of these ten values. The preview SHALL draw the pitch curve in Dusty Turquoise and note rectangles in Tundra Green. The saved PNG file SHALL keep the existing white-background chart.

#### Scenario: Stylesheet uses only palette colours

- **WHEN** the stylesheet text is generated
- **THEN** every hex colour it contains is one of the ten palette values and each palette value appears at least once

#### Scenario: Saved PNG keeps the CLI look

- **WHEN** the user saves a result from the window
- **THEN** the PNG file is identical to the one the CLI writes for the same input and parameters
