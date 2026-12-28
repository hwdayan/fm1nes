# FM-1 NES 雲端編譯 & 安全上機完整指南

本專案已整合：
1. **網頁工具 (`web/`)**：iNES 嚴格驗證、NES 2.0 無害標記一鍵轉 iNES 1.0、60 FPS 離線模擬試玩、FM-1 27 鍵互動圖、WebSerial 安全傳檔。
2. **改版韌體 (`fm1-nes/`)**：新增 64 KiB 純 RAM 動態卡帶槽（`ROMBEGIN` / `ROMDATA` / `ROMEND` / `ROMCLEAR` / `ROMSTATUS`），**零 Flash 寫入**，拔掉 USB 線後仍可電池供電遊玩。
3. **GitHub Actions 雲端編譯 (`.github/workflows/build-fm1-nes-fwsc.yml`)**：免在 Mac 安裝 Docker 或編譯工具鏈，自動下載杰理 Linux `pi32v2` 工具鏈、編譯、做靜態安全稽核、打包成標準 `.fwsc` 並執行來回解包校驗。

---

## 第一步：上傳到你的 GitHub 並執行雲端編譯

1. 到 [github.com/new](https://github.com/new) 建立一個新的**空白倉庫**（例如命名為 `fm1-nes-web`，設成 Private 或 Public 都可以，**不要**勾選 Add a README）。
2. 在你的終端機（或直接把你的新倉庫網址貼給我，我幫你執行）：
   ```bash
   cd ~/Desktop/ＮＥＳ
   rm -rf fm1-nes/.git
   git init -b main
   git add .
   git commit -m "FM-1 NES Web Workbench + 64KB RAM-ROM firmware + cloud build"
   git remote add origin https://github.com/<你的帳號>/<你的倉庫名>.git
   git push -u origin main
   ```
3. 打開你的 GitHub 倉庫頁面 → 點上方分頁 **Actions** → 點左側 **Build FM-1 NES RAM-ROM Firmware (.fwsc)** → 點右側 **Run workflow** → 保持預設 `cdc-only` 再按一次綠色 **Run workflow**。
4. 等大約 2～3 分鐘亮起綠勾 ✅ 後，點進該次執行紀錄，在最下方 **Artifacts** 下載 `fm1-nes-ramrom-cdc-only.zip` 並解壓縮，裡面就會有 **`fm1-nes-ramrom.fwsc`**！

---

## 第二步：上實機前，先在 `fm1-emu` 網頁模擬器實測！

1. 打開 [https://joakimeriksson.github.io/fm1-emu/](https://joakimeriksson.github.io/fm1-emu/)。
2. 把剛剛下載解壓縮出來的 **`fm1-nes-ramrom.fwsc`** 直接拖進 `fm1-emu` 畫面中。
3. 確認模擬器能正常開機、出現藍紅白棋盤格診斷畫面、不會當機或重開。

---

## 第三步：透過 `M-Flasher` 刷進你的 FM-1（已裝 `m-bootloader`）

1. FM-1 關機 → **按住 `REC` 鍵開機**（全黑畫面＝已進入安全下載模式）。
2. 打開 macOS 上的 **`M-Flasher`**，確認已偵測到 FM-1。
3. 選擇 **`fm1-nes-ramrom.fwsc`** 刷入（M-Flasher 會保留你的 `m-bootloader` 與出廠校準資料）。
4. 刷完正常開機（不按鍵）→ 會看到棋盤格診斷畫面。

---

## 第四步：開網頁把《Super Mario》送進 FM-1 開玩！

1. 插上 USB 線連接 FM-1，打開本機網頁 [http://127.0.0.1:8765/](http://127.0.0.1:8765/)（Chrome / Edge）。
2. 拖入你的 1985 瑪利歐 `.nes` 檔（若是 No-Intro NES 2.0 標頭，點一下「轉為標準 iNES 1.0 副本」）。
3. 右側點 **🔌 連接 FM-1 (WebSerial)** → 確認狀態顯示「偵測到 Plan A 動態 RAM 載入韌體」。
4. 點 **🚀 傳送到 FM-1 RAM 並立即開玩（零 Flash 寫入）** → 傳完立刻啟動瑪利歐！
5. **此時可直接拔掉 USB 線拿著玩**！想還原成原本的合成器，只要按住 `REC` 開機用 `M-Flasher` 刷回你的原廠備份即可。
