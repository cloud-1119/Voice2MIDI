## Context

專案目前沒有任何原始碼。目標是做一個把單聲道人聲錄音轉成 MIDI 的工具，同時把連續的人聲音高曲線呈現出來。第一版是命令列工具，之後可能改成桌面程式或 VST 外掛。

原本規劃用 Rust，但本機沒有 Rust 工具鏈與 C++ 編譯工具；使用者決定改用本機既有的 Python 3.13 環境（已有 numpy 2.5、scipy 1.18、soundfile 0.14 / libsndfile 1.2.2（含 MP3）、pillow 12.1、pyinstaller），並且不安裝新套件。

## Goals / Non-Goals

**Goals:**

- 離線轉換單一人聲音檔，輸出 `.mid`、`.csv`、`.png`
- 單聲道人聲音高準確度：穩定音高誤差在 ±10 cents 內（用合成正弦波測試驗證）
- 轉換核心不碰檔案系統，可被未來的桌面程式重用，或作為移植到其他語言時的參考實作
- 只使用本機已安裝的套件，不需要任何神經網路模型

**Non-Goals:**

- 即時（串流）轉換與 VST 外掛本身：v1 的核心 API 一次處理整段音訊，因為 pYIN 的 Viterbi 解碼需要整段序列；Python 無法直接做成 VST，屆時需移植
- 圖形介面、手動修正音符
- 多音（和弦）或有伴奏的錄音
- CREPE 或其他神經網路音高模型（列為未來升級選項，可用既有的 onnxruntime）
- 拍速偵測與節拍量化：MIDI 固定 120 BPM，時間只按秒換算
- 批次處理多個檔案
- 打包成單一執行檔（既有 pyinstaller 可在之後處理）

## Decisions

### Python 套件拆成 core 與 cli 兩層

**Supersedes**: voice2midi-cli / Rust cargo workspace 拆成 core 與 cli 兩個 crate

`voice2midi.core` 只放純計算（混音、音高偵測、音符切分、MIDI/CSV/PNG 的編碼），不 import `os`、`pathlib`、`soundfile` 等檔案 I/O 模組；`voice2midi.cli` 與 `voice2midi.decode` 負責解碼音檔、解析參數、寫檔。未來的桌面程式是第二個使用 core 的程式；若之後改寫為 Rust/C++ 做 VST，core 的模組邊界與測試案例可直接對應。

替代方案：Rust（擴充到 VST 最方便、體積最小，但本機沒有工具鏈，使用者選擇不安裝）。代價：無法直接做成 VST，屆時需要移植 core。

### 輸出編碼放在 core、以位元組或 writer 介面輸出

MIDI、CSV、PNG 的產生函式放在 core，回傳 `bytes`（MIDI、PNG）或寫入傳入的文字串流 `typing.TextIO`（CSV），不接收路徑。這樣桌面程式可以直接在記憶體中產生預覽，也維持「core 不碰檔案系統」的規則。PNG 用 Pillow 的 `ImageDraw` 繪製再存到 `io.BytesIO`；MIDI 以 `struct` 自行編碼 SMF，不需要 mido。

### pYIN 以 numpy 自行實作

自行實作 pYIN：YIN 累積平均正規化差分函數、Beta 分佈門檻先驗產生多個音高候選、以音高狀態（20 cents 一格）加上無聲狀態的 HMM 做 Viterbi 解碼。參考 librosa `pyin` 的參數預設值。替代方案：librosa（環境中沒有，且依賴 numba，違反不安裝新套件的決定）；CREPE（需要模型檔，列為未來選項）。差分函數以 numpy FFT 向量化計算，Viterbi 以 numpy 陣列運算實作，避免逐幀的 Python 迴圈成為瓶頸。

幀長取「≥ 40 ms 的下一個 2 的次方樣本數」（44.1 kHz 時為 2048），足以涵蓋 65 Hz 的兩個週期；hop 固定 10 ms。直接在原始取樣率分析，不重新取樣。

### 音符切分採用持續偏離加最短長度的規則

在每段連續有聲幀內，維護目前音符的中位數音高；當音高持續偏離中位數超過 split 門檻（預設 50 cents）達最短音符長度（預設 60 ms）時切出新音符。音符音高取中位數再四捨五入到半音，避免顫音與滑音起點把音高拉偏。

實作時發現只靠這條規則，±40 cents 的顫音仍會被切斷：音符剛開始時中位數只涵蓋顫音的上半週期而偏高，下半週期就超過門檻，新音符又從最低點起算，每個週期重複一次。因此「切不切」的判斷改在中位數濾波後的曲線上做（每段有聲區間各自濾波，邊界用最近值延伸），濾波視窗為 min(150 ms, 2 × min_note_ms + 3 幀)，取奇數幀。中位數濾波會抹平週期約 140–220 ms 的顫音，但保留階梯的準確位置；長度 L 幀的音在視窗 k 幀下會保留的條件是 L ≥ (k + 1) / 2，因此同一段有聲區間中，長度至少 min_note_ms + 20 ms 的音一定保留。音符音高仍用未濾波的原始值計算。

取捨：曾嘗試 2 × min_note_ms − 1 幀（預設 110 ms），可完整保留 60 ms 的音，但 4.5 Hz、±40 cents 的顫音會被切開。因此預設維持 150 ms：同一段連續有聲區間中 60–70 ms 的音可能併入相鄰音符；需要更短的音時，調低 `--min-note-ms` 會同時縮小視窗（例如 30 ms → 90 ms 視窗，50 ms 的音可保留）。

### Pitch bend 預設關閉，範圍 ±2 半音並寫入 RPN

開啟時，每個音高幀輸出一個 pitch bend 事件（10 ms 一個），表示與音符音高的偏差；開頭寫 RPN 0 告知 DAW 範圍。±2 半音是 General MIDI 的預設，多數 DAW 不需調整即可正確播放。超出範圍的幀截斷並計數警告，而不是自動擴大範圍，因為部分 DAW 忽略 RPN，自動擴大反而會讓播放音高錯誤。

### MIDI 時間軸固定 120 BPM、480 PPQ

不做拍速偵測，1 秒 = 960 ticks。DAW 匯入後時間位置與錄音一致；使用者若需要對齊小節可在 DAW 內處理。

### 音檔解碼使用 soundfile

**Supersedes**: voice2midi-cli / 音檔解碼使用 symphonia

soundfile 0.14 內附的 libsndfile 1.2.2 已支援 WAV / FLAC / MP3（已在本機以 `soundfile.available_formats()` 確認），以 `dtype="float32"`、`always_2d=True` 讀取後攤平成 interleaved 陣列交給 `mixdown`。

## Implementation Contract

**行為**：使用者在專案根目錄執行 `python -m voice2midi <INPUT> [選項]`，工具解碼音檔、混為單聲道、偵測音高、切分音符，然後在輸出目錄寫出 `<stem>.mid`、`<stem>.csv`、`<stem>.png`，並在 stdout 印出寫入路徑與音符數量。

**Core 公開介面（`voice2midi.core`，皆從 `voice2midi.core` 匯出）**：

- `mixdown(interleaved: np.ndarray, channels: int) -> np.ndarray`（float32 一維）
- `@dataclass(frozen=True) PitchConfig(fmin_hz: float = 65.0, fmax_hz: float = 1000.0)`
- `track_pitch(mono: np.ndarray, sample_rate: int, cfg: PitchConfig = PitchConfig()) -> PitchCurve`，設定不合法時 raise `InvalidConfigError`
- `yin_candidates(frame: np.ndarray, sample_rate: int, cfg: PitchConfig) -> tuple[np.ndarray, np.ndarray]`（候選 f0 與機率，單幀，供未來串流版重用）
- `@dataclass(frozen=True) PitchFrame(time_s: float, f0_hz: float | None, midi_cents: float | None, confidence: float, voiced: bool)`；`@dataclass(frozen=True) PitchCurve(frames: list[PitchFrame], hop_s: float)`
- `@dataclass(frozen=True) NoteConfig(voicing_threshold: float = 0.5, split_cents: float = 50.0, min_note_ms: float = 60.0)`
- `transcribe(curve: PitchCurve, mono: np.ndarray, sample_rate: int, cfg: NoteConfig = NoteConfig()) -> list[Note]`；`@dataclass(frozen=True) Note(start_s: float, end_s: float, pitch: int, velocity: int)`
- `velocity_from_rms_db(db: float) -> int`
- `@dataclass(frozen=True) MidiOptions(pitch_bend: bool = False, bend_range: int = 2)`
- `encode_midi(notes, curve, opts: MidiOptions = MidiOptions()) -> tuple[bytes, MidiReport]`，`@dataclass(frozen=True) MidiReport(clamped_frames: int)`
- `write_csv(curve: PitchCurve, out: TextIO) -> None`
- `render_png(curve: PitchCurve, notes: list[Note]) -> bytes`
- 例外：`CoreError(Exception)` 為基底，`InvalidConfigError(CoreError)`

**失敗模式**：設定不合法 → `InvalidConfigError`，CLI 結束碼 1；參數格式或範圍錯誤 → argparse 用法錯誤，結束碼 2；讀檔/解碼/寫檔失敗 → stderr 一行 `error: <path>: <reason>`，結束碼 1，不印 traceback。所有輸出內容（三份位元組/文字）在寫入任何檔案前先在記憶體中完成，避免計算失敗時留下部分檔案。寫檔時先確認既有目標檔可寫入（Windows 上被 Excel 等程式開啟會被鎖住），再寫成 `<name>.tmp` 暫存檔，全部成功後以 `os.replace` 換上；任一步失敗就刪除暫存檔，既有輸出保持不變。警告（pitch bend 截斷數、零音符）以 `warning: ...` 寫到 stderr，結束碼仍為 0。

**驗收標準**：

- `python -m unittest discover -s tests -v` 全數通過，包含：合成正弦波音高準確度測試（E2 / C4 / A4 / A5 ±10 cents）、靜音全為無聲、音符切分（階梯、顫音、短音）、velocity 對照表、pitch bend 數值對照表、CSV 列格式、PNG 尺寸可解碼（Pillow）、MIDI tick 位置（以 tests/midi_reader.py 這個測試用的最小 SMF 解析器驗證）
- `tests/test_core_purity.py` 斷言 `voice2midi/core/` 的原始碼沒有 import `os`、`pathlib`、`soundfile`、`open(`
- CLI 端到端測試：以 soundfile 產生 440 Hz 0.5 s 接 523.25 Hz 0.5 s 的 WAV，以 subprocess 執行 `python -m voice2midi` 後三個檔案存在，MIDI 解析出 MIDI 69 與 72 兩個音符
- 一段 1 秒音訊的完整轉換耗時 < 2 秒（估計值；於最後任務以 `time.perf_counter` 量測 10 秒合成音訊並記錄實測值）

**範圍**：

- 範圍內：voice2midi 套件、core 全部公開介面、CLI、單元與端到端測試、pyproject.toml（記錄相依與 `requires-python >= 3.11`）
- 範圍外：GUI、VST、即時處理、CREPE、拍速偵測、批次處理、pyinstaller 打包、安裝任何新套件

## Risks / Trade-offs

- [Python 無法直接做成 VST，與使用者原本的第一優先衝突] → 使用者已接受；core 保持純計算與完整測試，移植時以測試案例作為規格對照
- [pYIN 對氣音、沙啞聲、背景噪音的準確度不如 CREPE] → 先用合成訊號與真實錄音人工比對 PNG 驗證；core 以 `PitchCurve` 為邊界，之後可替換為 CREPE（onnxruntime）而不影響切分與輸出
- [自行實作 pYIN 的 HMM 參數與 librosa 不一致造成八度錯誤] → 參考 librosa 預設值（20 cents 解析度、切換機率 0.01），以 E2 與 A5 邊界正弦波測試覆蓋
- [長錄音的記憶體用量] → 差分函數的 FFT 每批 512 幀計算，Viterbi 回溯表用 int16，對數觀測機率就地計算。實測（2026-10-23，tracemalloc）：4 分鐘 44.1 kHz 合成旋律含 pitch bend 的完整轉換峰值 292 MiB（約每分鐘 75 MiB，主要是逐幀觀測機率表與音訊的 float64 副本），耗時 52.8 秒；更長的錄音仍隨長度線性成長
- [純 Python Viterbi 速度不足] → 轉移矩陣用局部帶狀（依 librosa 公式，44.1 kHz 時每幀最多跳約 ±11 格音高狀態）並以 numpy 向量化。實測（2026-10-23，本機 Python 3.13 / numpy 2.5）：10 秒 44.1 kHz 合成人聲旋律的完整轉換（音高偵測、切分、MIDI、CSV、PNG）耗時 1.12–1.56 秒（3 次），約每 1 秒音訊 0.11–0.16 秒，符合「1 秒音訊 < 2 秒」
- [±2 半音 pitch bend 截斷大滑音] → 截斷時警告數量，使用者可用 `--bend-range` 放寬
- [v1 core API 一次處理整段音訊，改 VST 時需要串流版] → `yin_candidates` 為獨立單幀函式，Viterbi 為另一個階段，串流版可重用前者
