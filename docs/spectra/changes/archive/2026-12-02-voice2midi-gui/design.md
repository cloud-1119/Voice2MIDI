## Context

Voice2MIDI 目前只有命令列介面（`python -m voice2midi`）。`voice2midi.core` 是不碰檔案系統的純計算層：`track_pitch` → `transcribe` → `encode_midi`／`write_csv`／`render_png`，輸出 bytes 或寫入文字串流。命令列的 `main()` 自己串接這條流程，並以 `_write_all` 實作「先寫暫存檔、全部成功才替換」的寫檔方式。

上一版設計（voice2midi-cli）把圖形介面列為範圍外，並限制「不安裝新套件」。這次使用者決定加入桌面視窗，選擇 PySide6（Qt），並同意放寬安裝限制。本機 Python 3.13 尚未安裝 PySide6；PyPI 上最新版 6.12.1 支援 Python 3.13。

使用者指定的十色配色：啞光黑 #1A1A1A、石板深灰 #333D42、森林深綠 #1E352F、青苔煙綠 #3A5040、霧藍綠 #4A6B6C、煙燻藍灰 #5C7A89、灰濛松石 #83A6A5、苔原灰綠 #A3B19B、冷霧灰色 #D0D7D7、北歐極地白 #F4F7F6。

## Goals / Non-Goals

**Goals:**

- 在一個視窗中完成：選擇音檔 → 調整參數 → 轉換 → 互動預覽 → 儲存 `.mid`／`.csv`／`.png`
- 轉換期間視窗保持可操作（不出現「沒有回應」）
- 互動預覽：滾輪縮放時間軸、拖曳平移、雙擊還原、滑鼠停留顯示時間／音名／Hz
- 視窗套用十色北歐主題
- 命令列行為、輸出檔案格式與既有規格完全不變
- 只用命令列的人不需要安裝 PySide6

**Non-Goals:**

- 手動編輯音符、音訊播放、即時錄音或串流轉換
- 批次處理多個檔案、拖放檔案到視窗
- 存出的 PNG 套用北歐配色（維持白底，與命令列一致）
- 亮色／深色主題切換、多語系介面（介面文字固定為繁體中文）
- 打包成單一執行檔
- 引入 pytest-qt 或其他測試相依套件

## Decisions

### 共用轉換流程模組

新增 `voice2midi/pipeline.py`（不在 core 內，因為它會寫檔），提供 `convert()` 與 `write_outputs()`，命令列與視窗都呼叫它。命令列 `main()` 中原本的轉換串接與 `_write_all`／`_check_replaceable` 移到這裡，命令列只保留參數解析、訊息輸出與結束碼。

替代方案：視窗直接複製命令列的串接程式碼。否決原因：兩份流程容易各自演變，例如日後新增參數時只改到一邊。

### 圖表版面計算公開於 core

新增 `voice2midi/core/chart.py`，公開 `pitch_range(curve, notes)`、`chart_duration(curve, notes)`、`time_step(duration)`、`note_name(pitch)`。`render_png` 改為呼叫這些函式，PNG 輸出的像素結果不變；Qt 預覽也呼叫同一組函式決定音高範圍、刻度與音名。原本 `png.py` 中的 `_pitch_range`、`_duration`、`note_name` 移除，`tests/test_png.py` 改為從 `voice2midi.core` 匯入公開名稱。

替代方案：Qt 預覽自行計算版面。否決原因：兩種繪製的座標軸與音名可能不一致。

### PySide6 列為選用相依套件

`pyproject.toml` 新增 `[project.optional-dependencies] gui = ["PySide6>=6.8"]` 與 `[project.scripts] voice2midi-gui = "voice2midi.gui.app:main"`。`voice2midi.gui` 套件的 `__init__.py` 不匯入 PySide6；只有 `app.py`、`window.py`、`preview.py` 匯入 Qt。

這放寬了 voice2midi-cli 的 Context 與 Non-Goals 中「不安裝任何新套件」的限制，僅適用於選用的 `gui` 相依；core 與命令列仍只依賴 numpy、scipy、soundfile、pillow。voice2midi-cli 的「Python 套件拆成 core 與 cli 兩層」決定維持不變，視窗成為第二個使用 core 的程式。

替代方案：tkinter（免安裝，但外觀可塑性低）、本機網頁（需多寫伺服器）。使用者在討論中選擇 PySide6。

### 預覽視窗座標與縮放邏輯不依賴 Qt

新增 `voice2midi/gui/viewport.py`：純 Python 類別 `Viewport`，持有可見時間範圍 `(t0, t1)`、總長度與音高範圍，提供 `time_to_x`／`x_to_time`／`pitch_to_y`／`y_to_pitch`、`zoom(factor, anchor_time)`、`pan(delta_s)`、`reset()`，以及 `hover_info(curve, time_s)`。Qt 的預覽元件只負責把事件轉給 `Viewport` 並用 `QPainter` 畫圖。

這樣縮放、平移與滑鼠提示的計算可以在沒有安裝 PySide6 的環境下直接用 unittest 測試。

### 背景執行緒轉換

按下「轉換」後，以 `QThread` 加 worker 物件在背景執行 `load_mono` 與 `pipeline.convert`，完成或失敗時以 signal 回到主執行緒更新畫面。執行期間「轉換」與「儲存」按鈕停用，同一時間只會有一個轉換。轉換時使用的參數在按下按鈕時就固定下來。

### 互動預覽以 QPainter 繪製

`PitchPreview(QWidget)` 以 `QPainter` 繪製：背景石板深灰、格線與音名、音符方塊（苔原灰綠）、音高曲線（灰濛松石，在無聲幀處斷開）。滾輪以游標所在時間為中心縮放；左鍵拖曳平移；雙擊還原為完整長度；滑鼠停留以 `QToolTip` 顯示提示。

替代方案：顯示 `render_png` 產生的圖片。使用者選擇互動預覽。

### 北歐主題以 QSS 套用

新增 `voice2midi/gui/theme.py`：`PALETTE` 字典保存十個顏色，`stylesheet()` 回傳整份 QSS 字串，在 `QApplication` 上套用一次。顏色角色對應如下：

| 角色 | 顏色 |
| --- | --- |
| 視窗背景 | 啞光黑 #1A1A1A |
| 面板、輸入框、預覽背景 | 石板深灰 #333D42 |
| 選取或按下狀態 | 森林深綠 #1E352F |
| 輸入框邊框、預覽格線 | 青苔煙綠 #3A5040 |
| 主要按鈕 | 霧藍綠 #4A6B6C |
| 停用元件、次要文字 | 煙燻藍灰 #5C7A89 |
| 強調色、焦點框、音高曲線 | 灰濛松石 #83A6A5 |
| 音符方塊、警告文字 | 苔原灰綠 #A3B19B |
| 一般文字、座標軸文字 | 冷霧灰色 #D0D7D7 |
| 標題、主要按鈕文字 | 北歐極地白 #F4F7F6 |

### 錯誤與警告顯示在狀態列

解碼失敗、核心拒絕參數、寫檔失敗與警告（音符數為 0、pitch bend 被截斷）都顯示在視窗底部狀態列，不跳出對話框。轉換失敗時保留上一次成功的預覽。唯一的對話框是「儲存時覆蓋既有檔案」的確認。

## Implementation Contract

**行為**

- `python -m voice2midi.gui` 或 `voice2midi-gui` 開啟標題為「Voice2MIDI」的視窗。
- 左側面板：音檔欄位與「選擇…」按鈕（檔案篩選 `*.wav *.flac *.mp3`）、輸出資料夾欄位與「選擇…」按鈕（未選擇時顯示「與音檔相同」）、參數輸入、「轉換」與「儲存」按鈕。右側為預覽，底部為狀態列。
- 參數輸入與命令列相同，預設值與範圍相同：最低音 Hz（> 0，預設 65）、最高音 Hz（> 0，預設 1000）、有聲門檻（0–1，預設 0.5）、切音音分（> 0，預設 50）、最短音符 ms（> 0，預設 60）、Pitch bend 勾選（預設不勾）、Bend 範圍（1–24，預設 2，僅在勾選時可編輯）。
- 未選擇音檔時「轉換」停用；尚無轉換結果時「儲存」停用。
- 轉換成功：預覽顯示完整時間範圍，狀態列顯示「音符數：N」與警告。參數在轉換後被修改時，狀態列附加「參數已變更，尚未重新轉換」，「儲存」仍儲存目前顯示的結果。
- 儲存：寫入 `<輸出資料夾>/<音檔檔名>.mid`、`.csv`、`.png`；若任一檔案已存在，先跳出確認對話框列出這些檔案，取消則不寫入。成功後狀態列顯示寫入的資料夾。

**介面與資料形狀**

- `voice2midi.pipeline.ConversionResult`（frozen dataclass）：`curve: PitchCurve`、`notes: list[Note]`、`midi_bytes: bytes`、`csv_text: str`、`png_bytes: bytes`、`report: MidiReport`。
- `voice2midi.pipeline.convert(mono, sample_rate, pitch: PitchConfig, note: NoteConfig, midi: MidiOptions) -> ConversionResult`；核心錯誤以 `CoreError` 原樣拋出。
- `voice2midi.pipeline.output_paths(output_dir: Path, stem: str) -> list[Path]`：依序為 `.mid`、`.csv`、`.png`。
- `voice2midi.pipeline.write_outputs(output_dir: Path, stem: str, result: ConversionResult) -> list[Path]`：全部替換或全部不動；失敗時拋出 `OutputWriteError`，其屬性 `path` 為出錯的檔案，`reason` 為原因字串。
- `voice2midi.core.chart`：`pitch_range(curve, notes) -> tuple[int, int]`、`chart_duration(curve, notes) -> float`、`time_step(duration) -> float`、`note_name(pitch) -> str`，皆由 `voice2midi.core` 匯出。
- `voice2midi.gui.viewport.Viewport(duration_s, pitch_lo, pitch_hi, width_px, height_px)`：`visible`（`(t0, t1)`）、`zoom(factor, anchor_time)`、`pan(delta_s)`、`reset()`、`resize(width_px, height_px)`、座標換算函式、`hover_info(curve, time_s) -> str`。
  - 可見範圍永遠落在 `[0, duration]` 內；最小可見寬度為 `min(0.1 s, duration)`，最大為 `duration`。
  - `hover_info` 取最接近 `time_s` 的幀：有聲時回傳 `"{time:.3f} s　{音名}{±cents} 　{f0:.1f} Hz"`，例如 `1.234 s　A4 +12¢　443.1 Hz`；無聲時回傳 `"{time:.3f} s　無聲"`。
- `voice2midi.gui.theme.PALETTE`：十個鍵 `matte_black`、`slate_gray`、`forest_green`、`mossy_sage`、`muted_teal`、`smoky_blue`、`dusty_turquoise`、`tundra_green`、`cool_gray`、`arctic_white`，值為上表的 hex 字串。

**失敗模式**

- 未安裝 PySide6 時執行 `voice2midi-gui`：stderr 印出 `error: PySide6 is not installed; run: pip install -e .[gui]`，結束碼 1，不顯示 traceback。
- 解碼失敗：狀態列顯示「無法解碼音檔：<檔名>（<原因>）」，保留上一次的預覽。
- `CoreError`（例如最低音 ≥ 最高音）：狀態列顯示核心訊息，保留上一次的預覽。
- 寫檔失敗：狀態列顯示「無法寫入：<檔名>（<原因>）」，既有檔案不變、不留暫存檔。
- 輸出資料夾不存在：狀態列顯示「輸出資料夾不存在：<路徑>」。

**驗收標準**

- `python -m unittest discover -s tests` 全部通過；未安裝 PySide6 時 `tests/test_gui.py` 被略過而非失敗。
- 既有 `tests/test_cli.py`、`tests/test_e2e.py` 與命令列輸出完全不變；`render_png` 對同一輸入產生的 PNG 位元組與重構前相同。
- 安裝 PySide6 後，在 `QT_QPA_PLATFORM=offscreen` 下，`tests/test_gui.py` 透過程式操作視窗完成「載入測試音檔 → 轉換 → 儲存」並檢查三個輸出檔。
- 手動驗證：在實際桌面開啟視窗，確認配色、縮放、平移、滑鼠提示與轉換期間視窗不卡住。

**範圍**

- 範圍內：pipeline 抽取、chart 函式公開、`voice2midi.gui` 套件、pyproject 設定、上述測試。
- 範圍外：Non-Goals 所列項目；core 的演算法與輸出格式不做任何修改。

## Risks / Trade-offs

- [PySide6 安裝後約 655 MB（實測於 Python 3.13、PySide6 6.12.1；`pip install PySide6` 會連帶安裝 PySide6_Addons 與 PySide6_WebEngine，後者最大）] → 列為選用相依，命令列使用者不受影響。若要縮小，可改依賴 `PySide6-Essentials` 並評估是否需要 WebEngine，這會影響 `[gui]` 的相依設定，需另行決定。
- [Qt 測試在沒有顯示器的環境可能無法啟動] → 測試固定設定 `QT_QPA_PLATFORM=offscreen`；未安裝 PySide6 時略過。
- [抽出 pipeline 可能意外改變命令列行為] → 既有 `tests/test_cli.py` 以子行程執行命令列並檢查輸出與結束碼，重構後必須原樣通過；先完成重構並跑過測試，再開始寫視窗。
- [長錄音的預覽繪製可能變慢（一分鐘錄音約 6000 幀，估計值，以 10 ms hop 換算）] → 只繪製可見時間範圍內的幀；若實測拖曳時明顯延遲，再加入降採樣。
- [背景執行緒在轉換中途關閉視窗] → 關閉視窗時等待 worker 結束後再結束程式，避免 Qt 在執行緒仍在跑時被銷毀。
