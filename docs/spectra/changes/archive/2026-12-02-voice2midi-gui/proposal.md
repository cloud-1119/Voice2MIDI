## Why

Voice2MIDI 目前只有命令列介面，調整音高偵測與切音參數時必須反覆執行指令、開啟 PNG 檢查結果，迭代成本高。上一版設計已預留「轉換核心可被桌面程式重用」，現在加入一個桌面視窗，讓使用者在同一個畫面中調參數、轉換、互動檢視結果，滿意後再存檔。

## What Changes

- 新增 PySide6（Qt）桌面視窗，以 `python -m voice2midi.gui` 或 `voice2midi-gui` 指令啟動：選擇音檔與輸出資料夾、調整與命令列相同的 7 個參數、在背景執行轉換、預覽結果、儲存 `.mid`／`.csv`／`.png`。
- 新增互動式音高預覽：以 Qt 繪製音符方塊與音高曲線，支援滾輪縮放時間軸、拖曳平移、滑鼠停留顯示時間、音名與 Hz。
- 視窗使用北歐十色主題（啞光黑 #1A1A1A、石板深灰 #333D42、森林深綠 #1E352F、青苔煙綠 #3A5040、霧藍綠 #4A6B6C、煙燻藍灰 #5C7A89、灰濛松石 #83A6A5、苔原灰綠 #A3B19B、冷霧灰色 #D0D7D7、北歐極地白 #F4F7F6），以 QSS 統一套用。
- 將命令列 `main()` 中的轉換流程與「全部替換或全部不動」的寫檔邏輯抽成命令列與視窗共用的模組；命令列行為不變。
- 將 PNG 圖表的版面計算（音高範圍、時間長度、時間刻度間隔、音名）公開為 core 函式，供 Pillow 與 Qt 兩種繪製共用；存出的 PNG 外觀不變（白底）。
- PySide6 列為選用相依套件 `[gui]`（`pip install -e .[gui]`），放寬上一版「不安裝新套件」的限制；僅使用命令列者不需安裝。

## Non-Goals (optional)

（見 design.md 的 Goals / Non-Goals）

## Capabilities

### New Capabilities

- `desktop-gui`: PySide6 桌面視窗的轉換流程、參數輸入、互動音高預覽、存檔、錯誤與警告顯示、配色主題與啟動方式

### Modified Capabilities

（無；命令列介面與輸出檔案的規格行為不變）

## Impact

- 新增程式碼：voice2midi/gui/（視窗、預覽元件、主題、背景轉換）、voice2midi/pipeline.py（共用轉換流程與寫檔）
- 修改程式碼：voice2midi/cli.py（改用共用模組）、voice2midi/core/png.py 與 voice2midi/core/__init__.py（公開版面計算函式）
- 相依套件：pyproject.toml 新增選用相依 `gui = ["PySide6"]` 與指令 `voice2midi-gui`
- 測試：新增 tests/test_pipeline.py、tests/test_chart_layout.py、tests/test_gui.py（Qt 以 offscreen 平台執行；未安裝 PySide6 時略過）
