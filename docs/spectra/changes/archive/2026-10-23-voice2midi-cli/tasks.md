## 1. 專案骨架與核心型別

- [x] 1.1 依「Python 套件拆成 core 與 cli 兩層」建立 voice2midi/（`__init__.py`、`__main__.py`、`cli.py`、`decode.py`）、voice2midi/core/、tests/ 與 pyproject.toml（記錄 numpy、scipy、soundfile、pillow 與 requires-python >= 3.11）；`__main__.py` 呼叫 `cli.main()`。驗證：`python -m voice2midi --help` 印出用法且結束碼 0；`tests/test_core_purity.py` 斷言 voice2midi/core/ 原始碼不含 `import os`、`pathlib`、`soundfile`、`open(` 並通過
- [x] 1.2 [after: 1.1] 在 voice2midi.core 定義 design.md Implementation Contract 中的公開型別：`PitchFrame`、`PitchCurve`、`PitchConfig`、`NoteConfig`、`Note`、`MidiOptions`、`MidiReport`、`CoreError`、`InvalidConfigError`，皆為 frozen dataclass 並帶規格預設值。驗證：`tests/test_types.py::test_config_defaults` 斷言各預設值（65/1000 Hz、0.5、50 cents、60 ms、bend off、range 2）
- [x] 1.3 [after: 1.2] 實作 Mono mixdown of multi-channel audio：`mixdown(interleaved, channels)` 逐樣本平均各聲道、單聲道原樣輸出、回傳 float32。驗證：`tests/test_mixdown.py` 的 `test_stereo_average`（[0.5, -0.5, 1.0, 0.0] → [0.0, 0.5]）與 `test_mono_passthrough` 通過

## 2. 音高偵測（pYIN）

- [x] 2.1 [after: 1.2] 依「pYIN 以 numpy 自行實作」完成單幀候選函式 `yin_candidates`：幀長取 ≥ 40 ms 的下一個 2 的次方、hop 10 ms，以 numpy FFT 計算 YIN 累積平均正規化差分，套用 Beta 先驗門檻，輸出 fmin–fmax 內的候選 f0 與機率；並實作 Invalid tracker configuration is rejected（fmin ≤ 0、fmin ≥ fmax、fmax ≥ 取樣率一半時 raise `InvalidConfigError`）。驗證：`tests/test_pyin.py` 的 `test_yin_candidate_440`（440 Hz 正弦單幀的最高機率候選在 ±10 cents 內）與 `test_rejects_inverted_range` 通過
- [x] 2.2 [after: 2.1] 完成 pYIN pitch estimation within a configurable range 的 HMM Viterbi 階段（20 cents 一格音高狀態 + 無聲狀態、帶狀轉移矩陣、參考 librosa 預設），並組成 `track_pitch` 輸出 Frame-based pitch curve with fixed hop：每幀含幀中心時間、f0、MIDI cents（A4 = 6900）、信心值、有聲旗標，無聲幀 f0 與 cents 為 `None`。驗證：`tests/test_pyin.py` 的 `test_frame_count_one_second`（44100 Hz 1 秒 → 100±1 幀、間隔 0.010 s）、`test_midi_cents_conversion`、`test_sine_440_accuracy`（≥ 95% 有聲且誤差 ±10 cents）、`test_sine_range_boundaries`（82.41 / 261.63 / 880 Hz 中位數 ±10 cents）、`test_silence_unvoiced` 全部通過

## 3. 音符切分

- [x] 3.1 [after: 1.2] 依「音符切分採用持續偏離加最短長度的規則」實作 `transcribe`：Voiced segments become notes（有聲旗標且信心值 ≥ voicing_threshold 才算有聲，無聲幀結束音符）、Pitch-change splitting with minimum duration（持續偏離中位數超過 split_cents 達 min_note_ms 才切新音符，短於 min_note_ms 的音符丟棄）、Note pitch is the rounded median（中位數 cents ÷ 100 四捨五入並限制 0–127）。驗證：`tests/test_notes.py` 以人工建構的 `PitchCurve` 涵蓋 `test_gap_two_phrases`（MIDI 60、62）、`test_stepwise_split`（60→64，邊界在 0.300 s ±20 ms）、`test_vibrato_no_split`（±40 cents 5.5 Hz 只產生 MIDI 69）、`test_short_blip_dropped`、`test_median_rounding`（[6040..6080] → 61）
- [x] 3.2 [after: 3.1] 實作 Velocity from loudness：`velocity_from_rms_db` 將 -60 dBFS → 1、0 dBFS → 127 線性換算並限制 1–127，`transcribe` 以音符時間範圍內 mono 樣本的 RMS dBFS 計算力度。驗證：`tests/test_notes.py::test_velocity_mapping` 涵蓋 0 dBFS → 127、-30 dBFS → 64、-80 dBFS → 1

## 4. 輸出編碼

- [x] 4.1 [after: 1.2] 依「輸出編碼放在 core、以位元組或 writer 介面輸出」與「MIDI 時間軸固定 120 BPM、480 PPQ」實作 `encode_midi` 的 MIDI file with quantized notes：format 0、480 PPQ、tempo 500000 µs、channel 1、tick = round(秒 × 960)，無音符時只寫 tempo 與 end-of-track；同時建立測試用最小 SMF 解析器 tests/midi_reader.py。驗證：`tests/test_midi.py` 的 `test_single_note_ticks`（MIDI 60 vel 100 於 tick 480 開、960 關）與 `test_empty_notes_valid_file` 通過
- [x] 4.2 [after: 4.1] 依「Pitch bend 預設關閉，範圍 ±2 半音並寫入 RPN」實作 Optional pitch bend preserves slides and vibrato：開啟時開頭寫 RPN 0（CC101=0、CC100=0、CC6=range、CC38=0），音符期間每個音高幀一個 bend 事件（±range 對應 ±8191），note-off 時歸零，超出範圍截斷並計入 `MidiReport.clamped_frames`；關閉時不寫任何 RPN 與 bend。驗證：`tests/test_midi.py` 的 `test_bend_value_scaling`（range 2：+100 → 4096±1、-200 → -8191、+350 → 8191 且計數；range 12：+600 → 4096±1）與 `test_bend_disabled_by_default` 通過
- [x] 4.3 [after: 1.2] 實作 `write_csv` 的 CSV pitch curve data：標頭 `time_s,f0_hz,midi_cents,confidence,voiced`，小數位數 3/2/1/3，voiced 為 1/0，無聲幀 f0 與 cents 留空，換行為 `\n`。驗證：`tests/test_csv.py::test_csv_rows` 斷言輸出 `0.005,440.00,6900.0,0.970,1` 與 `0.015,,,0.120,0`
- [x] 4.4 [after: 3.1] 實作 `render_png` 的 PNG pitch curve chart：Pillow 繪製 1600 × 600，x 軸秒、y 軸 MIDI 音高附音名，音符畫成填色方塊、有聲幀畫成遇無聲即斷開的連續線，y 範圍涵蓋所有資料加一個半音邊界，無有聲幀時為 MIDI 48–72。驗證：`tests/test_png.py` 的 `test_png_dimensions` 與 `test_png_without_voiced` 以 Pillow 解碼出 1600 × 600；人工檢視一張合成旋律輸出圖確認曲線與方塊對齊

## 5. 命令列介面

- [x] 5.1 [after: 1.3] 依「音檔解碼使用 soundfile」實作 `voice2midi.decode.load_mono(path) -> tuple[np.ndarray, int]`：以 float32、always_2d 讀取，攤平成 interleaved 後呼叫 `mixdown`。驗證：`tests/test_decode.py::test_decode_generated_wav` 以 soundfile 產生 2 聲道 44100 Hz 0.5 秒 WAV，解碼後取樣率 44100、長度 22050
- [x] 5.2 [after: 2.2, 3.2, 4.2, 4.3, 4.4, 5.1] 實作 Single-file conversion command 與 Tuning options：argparse 解析 `INPUT`、`-o/--output-dir`、`--pitch-bend`、`--bend-range 1-24`、`--fmin`、`--fmax`、`--voicing-threshold 0-1`、`--split-cents`、`--min-note-ms`（`--help` 以 ArgumentDefaultsHelpFormatter 顯示預設值）；三份輸出內容全部在記憶體完成後才寫出 `<stem>.mid/.csv/.png`（覆寫既有檔），stdout 印出路徑與音符數。驗證：`tests/test_cli.py` 以 subprocess 執行 `python -m voice2midi`，`test_default_output_location`、`test_custom_output_dir`、`test_pitch_bend_range_12`（以 tests/midi_reader.py 確認 RPN = 12 與 bend 事件存在）通過
- [x] 5.3 [after: 5.2] 實作 Errors and exit codes：參數錯誤結束碼 2；讀檔/解碼/輸出目錄不存在/寫檔失敗/`InvalidConfigError` 時 stderr 印出 `error: <path>: <reason>` 一行並結束碼 1，不印 traceback 且不留下輸出檔；pitch bend 截斷數與零音符以 `warning:` 寫入 stderr 且結束碼 0。驗證：`tests/test_cli.py` 的 `test_missing_input`（碼 1、stderr 含 missing.wav、無輸出檔）、`test_bend_range_out_of_range`（碼 2）、`test_silent_recording`（三檔皆寫出、stderr 含零音符警告、碼 0）通過

## 6. 端到端驗收

- [x] 6.1 [after: 5.3] 端到端測試 `tests/test_e2e.py::test_two_note_melody`：產生 440 Hz 0.5 s 接 523.25 Hz 0.5 s 的 WAV，執行 `python -m voice2midi`，三個輸出檔存在且 MIDI 解析出依序 MIDI 69 與 72 兩個音符；接著以 `time.perf_counter` 量測 10 秒合成音訊的完整轉換耗時，將實測值記錄到本 change 的 design.md Risks 段（取代「1 秒音訊 < 2 秒」的估計）。驗證：`python -m unittest discover -s tests -v` 全數通過，且 design.md 記有實測耗時

## 7. 驗證與審查後的修正

- [x] 7.1 [after: 6.1] 輸出檔改為「全部成功才換上」：先檢查既有目標檔可寫入（被其他程式鎖住或是資料夾時直接失敗），三份內容寫成 `<name>.tmp` 暫存檔後才以 `os.replace` 換成正式檔名，任一步失敗就刪除暫存檔、以結束碼 1 回報且不動到既有輸出。驗證：`tests/test_cli.py::test_unwritable_output_keeps_previous`（`take1.csv` 是資料夾時結束碼 1、stderr 含 take1.csv、既有 `take1.mid` 內容不變、沒有殘留 `.tmp`）通過
- [x] 7.2 [after: 6.1] 音高偵測記憶體上限：`_candidates_batch` 以每批 512 幀計算差分函數，Viterbi 回溯表改用 int16、對數觀測機率就地計算，結果與一次算完相同，並把 4 分鐘音訊的實測峰值記憶體記入 design.md。驗證：`tests/test_pyin.py::test_batched_matches_unbatched`（批次大小 7 與一次算完的候選完全相同）通過
- [x] 7.3 [after: 6.1] 切分判斷的中位數濾波視窗改為 min(150 ms, 2 × min_note_ms + 3 幀)（預設仍為 150 ms，以保留顫音穩定性），讓 Pitch-change splitting with minimum duration 在 `min_note_ms` 低於 75 ms 時仍有效，並將濾波步驟寫入 design.md「音符切分採用持續偏離加最短長度的規則」。驗證：`tests/test_notes.py::test_short_note_with_low_min_note_ms`（min_note_ms=30，6000/6400/6000 cents 300/50/300 ms → MIDI 60、64、60）與既有顫音測試通過
- [x] 7.4 [after: 6.1] 修正 Note pitch is the rounded median 的 spec 範例為 6 幀 [6040, 6045, 6060, 6060, 6070, 6080]，使其不短於預設最短音符長度，測試改用同一組數值。驗證：`tests/test_notes.py::test_median_rounding` 以 spec 範例數值通過
- [x] 7.5 [after: 7.1] 小修正：`--help` 中 `-o` 不再出現兩個預設值；pitch bend 改為依音符時間直接算出幀範圍；新增 MP3 解碼測試（libsndfile 無法寫 MP3 時跳過）；design.md 轉移半徑文字改為約 ±11 格。驗證：`tests/test_cli.py::test_help_lists_defaults` 斷言 help 不含 `(default: None)`、`tests/test_decode.py::test_decode_mp3`、`tests/test_midi.py` 全數通過
