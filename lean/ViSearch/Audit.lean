import ViSearch.SetOps
import ViSearch.Query
import ViSearch.BKTree

/-!
# Kiểm tra cuối

Phần đầu chạy thử các hàm trên ví dụ nhỏ; ví dụ sai thì `lake build` báo lỗi. Phần sau in ra các
tiên đề mà mỗi định lý chính dựa vào, kể cả gián tiếp. Chỉ chấp nhận ba tiên đề chuẩn của Lean là
`propext`, `Classical.choice` và `Quot.sound`; nếu còn chứng minh bỏ dở thì `sorryAx` sẽ hiện ra.
-/

namespace ViSearch.Audit

open SetOps

/-! ## Ví dụ chạy thử -/

-- T1: ba phép trộn.
#guard intersectMerge [1, 3, 5, 7] [3, 4, 7, 9] = [3, 7]
#guard unionMerge [1, 3, 5, 7] [3, 4, 7, 9] = [1, 3, 4, 5, 7, 9]
#guard differenceMerge [1, 3, 5, 7] [3, 4, 7, 9] = [1, 5]
-- Có số âm, như khi tìm cụm từ.
#guard intersectMerge [0, 2] [-1, 1, 2] = [2]

/-- (T3) Chỉ mục nhỏ để chạy thử, gồm ba từ trên các tài liệu 1..7. -/
def post : String → List Int
  | "hà" => [1, 2, 4, 6]
  | "nội" => [2, 4, 5]
  | "mưa" => [4, 6, 7]
  | _ => []

-- T3: (hà AND NOT nội) OR NOT mưa. Bộ tối ưu cho kế hoạch mưa \ (hà \ nội) với dấu `−`.
#guard Query.search post [1, 2, 3, 4, 5, 6, 7]
  (.or (.and (.term "hà") (.not (.term "nội"))) (.not (.term "mưa"))) = [1, 2, 3, 5, 6]

/-- (T6) Khoảng cách |x - y| trên số tự nhiên, một ví dụ đơn giản thỏa ba tiên đề của `Metric`. -/
def absDiff : Metric Nat where
  dist x y := (x - y) + (y - x)
  eq_zero_iff _ _ := by dsimp only; omega
  symm _ _ := by dsimp only; omega
  triangle _ _ _ := by dsimp only; omega

-- T6: các số cách 10 không quá 1 trong tập đã chèn.
#guard BKTree.searchAll absDiff 10 1 (BKTree.build absDiff [5, 9, 12, 20, 11, 9]) = [9, 11]

/-! ## Tiên đề của các định lý chính -/

-- T1
#print axioms intersectMerge_correct
#print axioms intersectSteps_le
#print axioms unionMerge_correct
#print axioms unionSteps_le
#print axioms differenceMerge_correct
#print axioms differenceSteps_le

-- T3
#print axioms optimize_correct
#print axioms optimize_sign
#print axioms search_correct
#print axioms interAll_perm
#print axioms intersectAll_perm
#print axioms intersectAll_sort

-- T6
#print axioms BKTree.search_build

end ViSearch.Audit
