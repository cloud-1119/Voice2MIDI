## Why

需要一個能把單聲道人聲錄音轉成 MIDI 音符的工具，並同時把連續的人聲音高曲線呈現出來，方便檢查轉換準確度。先以命令列工具驗證轉換核心的準確度，再決定是否投資桌面程式或 VST 外掛介面。

## What Changes

- 新增 Python 套件 `voice2midi`，使用本機既有的 Python 3.13 環境，不安裝新套件：
  - `voice2midi.core`：純計算子套件（取樣資料 → 音高曲線 → 音符 → MIDI/CSV/PNG 位元組），不做檔案 I/O，演算法可被未來的桌面程式重用或移植
  - `voice2midi.cli` 與 `voice2midi/__main__.py`：命令列入口 `python -m voice2midi`，負責讀取音檔、呼叫核心、寫出結果
- 讀取 WAV / FLAC / MP3 音檔（soundfile），多聲道自動混為單聲道
- 以 pYIN 演算法（numpy + scipy 自行實作，不依賴神經網路）偵測每 10 ms 一筆的基頻（f0）、信心值與有聲判定
- 將音高曲線切分為量化後的 MIDI 音符（中位數音高四捨五入到半音），依音量換算力度
- 每次轉換輸出三個檔案：`.mid`（MIDI 音符）、`.csv`（音高曲線數據）、`.png`（音高曲線與音符方塊對照圖）
- 選用 `--pitch-bend` 時，在 MIDI 中加入 pitch bend 事件以保留滑音與顫音，預設範圍 ±2 半音並寫入 RPN，可用 `--bend-range` 調整；超出範圍時截斷並顯示警告

## Non-Goals (optional)

（見 design.md 的 Goals / Non-Goals）

## Capabilities

### New Capabilities

- `pitch-tracking`: 從音訊取樣資料估計逐幀基頻曲線（f0、cents、信心值、有聲判定），含單聲道混音
- `note-transcription`: 將音高曲線切分成量化的 MIDI 音符（起訖時間、音高、力度），含可調整的切分參數
- `transcription-output`: 將轉換結果寫出為 MIDI 檔（含選用的 pitch bend）、CSV 音高曲線檔與 PNG 對照圖
- `cli-interface`: `python -m voice2midi` 命令列介面的參數、輸出檔命名、錯誤處理與結束碼

### Modified Capabilities

（無）

## Impact

- 新增程式碼：voice2midi/（含 voice2midi/core/）、tests/、pyproject.toml（僅記錄相依套件與 Python 版本，不需安裝）
- 使用既有相依套件：numpy、scipy、soundfile、pillow；命令列解析與測試使用標準庫 argparse、unittest；MIDI 檔以標準庫自行編碼
- 無既有程式碼受影響（專案目前沒有原始碼）
