import ViSearch.SetOps
import ViSearch.Gallop
import ViSearch.BitSet
import ViSearch.Query
import ViSearch.Phrase
import ViSearch.Compression
import ViSearch.Wand
import ViSearch.BKTree
import ViSearch.EditDistance
import ViSearch.FMIndex
import ViSearch.Audit

/-!
# ViSearch: chứng minh hình thức bằng Lean 4 (yêu cầu M6)

* `ViSearch.SetOps` (T1): ba phép trộn giao, hợp, hiệu cho kết quả đúng và lặp không quá |A| + |B|
  lần.
* `ViSearch.Gallop` (T1): giao nhảy cho kết quả đúng; mỗi lần nhảy tới phần tử cách chỗ đang đứng g
  phần tử tốn không quá 2⌈log₂(g + 1)⌉ + 1 phép so sánh, cả lượt giao tốn O(|A| log(1 + |B|/|A|)).
* `ViSearch.BitSet` (T2): giao, hợp, hiệu trên từ máy 64 bit cho cùng kết quả với ba phép trộn, mỗi
  phép cần đúng ⌈n/64⌉ phép tính từ máy.
* `ViSearch.Phrase` (T2): giao các danh sách địa chỉ đã dời chỗ cho đúng những chỗ cụm từ xuất hiện,
  không bao giờ vắt qua hai tài liệu.
* `ViSearch.Query` (T3): bộ tối ưu truy vấn Boole bảo toàn ngữ nghĩa; thứ tự giao không ảnh hưởng
  tới kết quả.
* `ViSearch.Compression` (T4): Elias–Fano dùng không quá 2n + n⌈log₂(u/n)⌉ - 1 bit, giải nén đúng,
  tìm đúng trên dữ liệu nén; VByte giải nén đúng.
* `ViSearch.Wand` (T5): WAND trả về cùng danh sách kết quả với vét cạn.
* `ViSearch.BKTree` (T6): tìm trên cây BK trả về mọi từ trong bán kính r, không sót và không thừa.
* `ViSearch.EditDistance` (T6): khoảng cách Levenshtein có trọng số, tính bằng quy hoạch động nhớ
  một hàng, là một mêtric; vì vậy cây BK dùng được khoảng cách ấy.
* `ViSearch.FMIndex` (phần mở rộng): tìm theo mẫu có dấu `*` trên biến đổi Burrows–Wheeler của từ
  điển trả về đúng những từ khớp mẫu.
* `ViSearch.Audit`: ví dụ chạy thử và danh sách tiên đề mà các định lý chính dựa vào.
-/
