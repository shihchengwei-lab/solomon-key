# 遠端索引快取的開關帳（草稿，未封印）

來源：apache/kafka PR #24292（KAFKA-21569，RemoteIndexCache）。用自己的話縮成 Python 模型，驗的是這個縮版，不是 Kafka 的 Java。
真實的錯：`bench/gate__cleaner_after_restore.py`（清理器在還原後才啟動）、`bench/gate__fail_leaks_pending.py`（使用者審查抓到的「還原失敗後被淘汰的條目沒人關」）。
契約把「還原失敗」和「關機」做成指令，讓裁判排得出出錯之後的路徑。

## 裁判量測（每條規則 200 組，種子 0/1/2，含現行出題器 v1）
- 含範例：錯誤版本 15/15 三個種子都抓到；正確版本 2/2 沒被誤擋。
- 拿掉範例只靠裁判：公開 9 個裡 8 個三個種子都抓到（兩個真實錯都抓到），evict_newest 只抓到 1 個種子；
  保留 6 個（另一個 AI 盲寫）5 個抓到，tick_closes_all_copies（同一個鍵被淘汰又載回，清理器把兩份都關掉）三個種子都沒抓到。
