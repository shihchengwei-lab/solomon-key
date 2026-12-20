# 召喚報告：index_cache

- AI 來源：信箱模式（題目寫到 index_cache_framed/，由外部 AI 回答）
- 嘗試次數：1
- 結果：通過

## 契約規則

- R1 一開始在 init，快取、等刪除的、開著的索引、待刪檔都是空的
- R2 還原：只能在 init。成功就把鍵載入（已在快取就移到最近用過），超過容量就淘汰最久沒用的，被淘汰的排刪除工作、檔案改名待刪；失敗就變成 failed，快取和等刪除的清空，待刪檔留著。其他階段丟出 ValueError，什麼都不變
- R3 結束啟動：只能在 init，變成 running，其他都不變；其他階段丟出 ValueError，什麼都不變
- R4 取用：只能在 running。在快取裡就移到最近用過、回傳 True；不在就載入（照樣可能淘汰）、回傳 False。其他階段丟出 ValueError，什麼都不變
- R5 清理器跑一輪：在 init 或 running 時做完所有排好的刪除工作，回傳做了幾個，那些待刪檔刪掉、快取不變；在 failed 或 closed 時什麼都不做，回傳 0
- R6 關機：在 init 或 running 時變成 closed，快取和等刪除的清空，待刪檔留著；在 failed 或 closed 時什麼都不做
- R7 開關帳要對：做完每一步，開著的索引剛好是快取裡的條目加上等著刪除的條目，一個不多一個不少（所以 failed 和 closed 之後沒有開著的索引）；快取裡同一個鍵只有一個；還在 init 或 running 時，每個待刪檔都有排好的刪除工作

## 每次嘗試

### 第 1 次：通過
- 全部通過

## 邊界漏洞報告

工匠一路上踩到的反例。這些是這個問題最容易出錯的地方：

- 沒有

## 精煉

- 大小 35 → 35，保留原版

## 最終程式碼

```python
def over_capacity(count: int, capacity: int) -> bool:
    return count > capacity


def victim(order: list[str]) -> str:
    return order[0]
```
