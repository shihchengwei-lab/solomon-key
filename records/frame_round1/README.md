# 框架迴圈第 1 圈（2026-12-20）

想法：裁判追不上的錯，交給 AI 提議成框架規則，負責人封印後那類錯就寫不出來。

- A_independent：沒看過現行框架的 AI，只看原契約和第 1 圈 10 個漏抓的錯提出的框架（stage_index + may_switch）。
  正確小函式過封印契約；10 個錯一般寫法寫不出來。它說小函式能靠 os 偷記，正式檢查擋 import os，這點說錯。
- B_extend：往前推，讓框架版下要靠裁判抓的 7 個小函式錯寫不出來。全收版工匠沒東西寫；建議版只留 reached，
  剩 2 個寫得出（大於），範例抓到。建議版做成 examples/devotion_reached/contract.py（草稿）。
- 紅隊 1：只給 scan_pure，硬寫 57 份。55 份靠 scan_pure 單獨擋不住的手法，正式完整檢查（scan_machine + scan_pure）全擋；
  2 份一般寫法被裁判抓。紅隊 2（給完整檢查）被安全過濾擋下，沒跑完。
- 自己查到的漏洞：用 dict、type 等內建名稱當名字會蓋掉框架用的內建，完整檢查原本擋不到（shadow_builtin_demo.py
  在新框架下寫出「14 天循環」的錯，裁判 3 個種子都沒抓到）。已在 scan_pure 補上。
- strict_whitelist_draft.py：改用白名單的純函式檢查草稿，沒換上。
