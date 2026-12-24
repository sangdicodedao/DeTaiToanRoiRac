import ViSearch.SetOps
import ViSearch.Query
import ViSearch.BKTree
import ViSearch.Audit

/-!
# ViSearch: chứng minh hình thức bằng Lean 4 (yêu cầu M6)

* `ViSearch.SetOps` (T1): ba phép trộn giao, hợp, hiệu cho kết quả đúng và lặp không quá |A| + |B|
  lần.
* `ViSearch.Query` (T3): bộ tối ưu truy vấn Boole bảo toàn ngữ nghĩa; thứ tự giao không ảnh hưởng
  tới kết quả.
* `ViSearch.BKTree` (T6): tìm trên cây BK trả về mọi từ trong bán kính r, không sót và không thừa.
* `ViSearch.Audit`: ví dụ chạy thử và danh sách tiên đề mà các định lý chính dựa vào.
-/
