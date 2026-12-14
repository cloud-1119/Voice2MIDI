# pitch-tracking Specification

## Purpose

Pitch tracking estimates a frame-by-frame fundamental frequency curve from monophonic vocal audio. It is the foundation for note transcription and for displaying the continuous voice pitch curve.

## Requirements

### Requirement: Mono mixdown of multi-channel audio

The core library SHALL accept interleaved multi-channel samples and produce a single mono channel by averaging all channels per sample frame. Mono input SHALL pass through unchanged.

#### Scenario: Stereo input is averaged

- **WHEN** a stereo buffer is mixed down
- **THEN** each output sample equals the arithmetic mean of the left and right samples at that position

##### Example: two-frame stereo buffer

- **GIVEN** interleaved stereo samples [0.5, -0.5, 1.0, 0.0]
- **WHEN** mixdown is applied with 2 channels
- **THEN** the mono output is [0.0, 0.5]

---
### Requirement: Frame-based pitch curve with fixed hop

The pitch tracker SHALL analyze mono samples at the input sample rate and emit one pitch frame per hop of 10 ms (hop length = round(sample_rate × 0.010) samples). Each frame SHALL contain: time in seconds (frame center), f0 in Hz, MIDI pitch in cents (MIDI note number × 100, so A4 = 440 Hz = 6900), voicing confidence in [0.0, 1.0], and a voiced flag. Unvoiced frames SHALL have no f0 value and no MIDI pitch value.

#### Scenario: Frame count matches duration

- **WHEN** a 1.0 second mono buffer at 44100 Hz is analyzed
- **THEN** the curve contains 100 frames (±1) and consecutive frame times differ by 0.010 s (±0.0001 s)

#### Scenario: MIDI cents conversion

- **WHEN** a voiced frame has f0 = 440.0 Hz
- **THEN** its MIDI pitch is 6900 cents (±1 cent)

---
### Requirement: pYIN pitch estimation within a configurable range

The pitch tracker SHALL use the pYIN algorithm (YIN difference function with a probabilistic threshold distribution, followed by HMM Viterbi decoding of pitch and voicing). The search range SHALL default to 65 Hz – 1000 Hz and SHALL be configurable via minimum and maximum frequency settings. The analysis frame length SHALL be at least 40 ms, rounded up to the next power of two in samples.

#### Scenario: Steady sine wave is tracked accurately

- **WHEN** a 1.0 second 440 Hz sine wave at amplitude 0.5 and 44100 Hz is analyzed with default settings
- **THEN** at least 95% of frames are voiced and every voiced frame's f0 is within ±10 cents of 440 Hz

#### Scenario: Frequencies across the default range

- **WHEN** steady sine waves are analyzed with default settings
- **THEN** the median voiced f0 is within ±10 cents of the input frequency

##### Example: range boundaries

| Input frequency | Expected median f0 | Notes |
| --------------- | ------------------ | ----- |
| 82.41 Hz (E2) | 82.41 Hz ±10 cents | low male voice |
| 261.63 Hz (C4) | 261.63 Hz ±10 cents | mid range |
| 880.0 Hz (A5) | 880.0 Hz ±10 cents | high female voice |

#### Scenario: Silence is unvoiced

- **WHEN** 1.0 second of digital silence is analyzed
- **THEN** every frame is unvoiced

---
### Requirement: Invalid tracker configuration is rejected

The pitch tracker SHALL return an error, without producing a curve, when the minimum frequency is not positive, when the minimum frequency is greater than or equal to the maximum frequency, or when the maximum frequency is greater than or equal to half the sample rate.

#### Scenario: Inverted frequency range

- **WHEN** the tracker is configured with minimum 1000 Hz and maximum 65 Hz
- **THEN** analysis returns an invalid-configuration error
