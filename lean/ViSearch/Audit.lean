import ViSearch.Gallop
import ViSearch.BitSet
import ViSearch.Phrase
import ViSearch.Compression
import ViSearch.Wand
import ViSearch.EditDistance
import ViSearch.FMIndex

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

-- T1: giao nhảy trên dãy 0, 3, 6, …, 297. Số 150 đứng thứ 50; tìm nó từ đầu dãy tốn 12 phép so
-- sánh, không quá 2⌈log₂ 51⌉ + 1 = 13.
#guard Gallop.intersect (3 * ·) 100 [5, 6, 150, 298] 0 = [6, 150]
#guard Gallop.gallop (3 * · < 150) 100 0 = (50, 12)
-- Cả lượt giao ấy tốn 30 phép so sánh, không quá 4 (2⌈log₂(1 + 100/4)⌉ + 4) = 56.
#guard Gallop.comparisons (3 * ·) 100 [5, 6, 150, 298] 0 = 30

-- T2: bit 1 thấp nhất của 101000 ở vị trí 3. Tập {0, 63, 64, 130} trong 131 số cần ba từ máy.
#guard BitSet.ctz 0b101000#64 = 3
#guard (BitSet.ofList 131 [0, 63, 64, 130]).map BitVec.toNat = [2 ^ 63 + 1, 1, 4]
#guard
  let a := BitSet.ofList 131 [0, 63, 64, 130]
  let b := BitSet.ofList 131 [1, 63, 130]
  BitSet.toSorted (BitSet.combine (· &&& ·) a b) = [63, 130] ∧
    BitSet.toSorted (BitSet.combine (· ||| ·) a b) = [0, 1, 63, 64, 130] ∧
    BitSet.toSorted (BitSet.combine (· &&& ~~~·) a b) = [0, 64]
#guard BitSet.unionMany 131 [[5, 70], [], [1, 5, 130]] = [1, 5, 70, 130]

-- T2: cụm "quốc gia". Tài liệu 0 kết thúc bằng "quốc", tài liệu 1 bắt đầu bằng "gia": không khớp.
-- Chỗ nào nhận cả "gia" lẫn "già" thì tài liệu 2 khớp tại hai vị trí.
#guard
  let docs := [["đại", "học", "quốc"], ["gia", "đình"], ["quốc", "gia", "và", "quốc", "già"]]
  Phrase.search docs [(· == "quốc"), (· == "gia")] = [(2, 0)] ∧
    Phrase.search docs [(· == "quốc"), fun w => w == "gia" || w == "già"] = [(2, 0), (2, 3)]

/-- (T3) Chỉ mục nhỏ để chạy thử, gồm ba từ trên các tài liệu 1..7. -/
def post : String → List Int
  | "hà" => [1, 2, 4, 6]
  | "nội" => [2, 4, 5]
  | "mưa" => [4, 6, 7]
  | _ => []

-- T3: (hà AND NOT nội) OR NOT mưa. Bộ tối ưu cho kế hoạch mưa \ (hà \ nội) với dấu `−`.
#guard Query.search post [1, 2, 3, 4, 5, 6, 7]
  (.or (.and (.term "hà") (.not (.term "nội"))) (.not (.term "mưa"))) = [1, 2, 3, 5, 6]

-- T4: tám số nhỏ hơn 44 cần 34 bit. Phần tử nhỏ nhất không nhỏ hơn 19 là phần tử thứ 4 (đếm từ 0).
#guard EliasFano.bits 8 44 = 34
#guard
  let xs := [1, 4, 7, 18, 24, 26, 30, 31]
  let high := EliasFano.unary 2 0 xs
  EliasFano.decode 2 0 high (EliasFano.lows 2 xs) = xs ∧
    EliasFano.nextGeq 2 high (EliasFano.lows 2 xs) 19 = 4
-- Khoảng cách 300 viết bằng hai byte: 300 = 44 + 2 · 128.
#guard VByte.encode 0 [300, 301] = [44 + 128, 2, 0]

-- T5: hai từ, cửa sổ 4 tài liệu. Tài liệu 5 chứa cả hai từ nên đứng đầu; tài liệu 1 đã bị xóa.
#guard
  let terms : List Wand.Term := [⟨[(1, 9), (5, 2), (6, 1)], fun w => if w = 0 then 9 else 2⟩,
    ⟨[(0, 3), (5, 4)], fun w => if w = 0 then 3 else 4⟩]
  Wand.search 2 (· ≠ 1) (· / 4) terms [1, 0] = [(6, 5), (3, 0)]

/-- (T6) Khoảng cách |x - y| trên số tự nhiên, một ví dụ đơn giản thỏa ba tiên đề của `Metric`. -/
def absDiff : Metric Nat where
  dist x y := (x - y) + (y - x)
  eq_zero_iff _ _ := by dsimp only; omega
  symm _ _ := by dsimp only; omega
  triangle _ _ _ := by dsimp only; omega

-- T6: các số cách 10 không quá 1 trong tập đã chèn.
#guard BKTree.searchAll absDiff 10 1 (BKTree.build absDiff [5, 9, 12, 20, 11, 9]) = [9, 11]

-- T6: tính theo nửa đơn vị, đổi dấu thanh của một chữ tốn 1 (8 và 9 cùng chữ, khác dấu), đổi chữ
-- tốn 2, thêm một chữ tốn 2.
#guard EditDistance.words.dist [8, 16] [9, 16] = 1
#guard EditDistance.words.dist [8, 16] [24, 16, 32] = 4

-- Phần mở rộng: từ điển an, ba, ban, lan với a = 1, b = 2, l = 3, n = 4; mẫu *an, ba* và b*n.
#guard
  let find := FMIndex.find 5 [[1, 4], [2, 1], [2, 1, 4], [3, 1, 4]]
  (find [] [] [1, 4]).toArray.qsort (· < ·) = #[0, 2, 3] ∧ find [2, 1] [] [] = [1, 2] ∧
    find [2] [] [4] = [2]

/-! ## Tiên đề của các định lý chính -/

-- T1
#print axioms intersectMerge_correct
#print axioms intersectSteps_le
#print axioms unionMerge_correct
#print axioms unionSteps_le
#print axioms differenceMerge_correct
#print axioms differenceSteps_le
#print axioms Gallop.gallop_correct
#print axioms Gallop.gallop_count
#print axioms Gallop.intersect_correct
#print axioms Gallop.intersect_count

-- T2
#print axioms BitSet.toSorted_correct
#print axioms BitSet.toSorted_ofSorted
#print axioms BitSet.inter_eq_merge
#print axioms BitSet.union_eq_merge
#print axioms BitSet.diff_eq_merge
#print axioms BitSet.length_combine
#print axioms BitSet.unionMany_correct
#print axioms Phrase.cells_iff
#print axioms Phrase.mem_search
#print axioms Phrase.search_sorted
#print axioms Phrase.intersectAll_filter

-- T3
#print axioms optimize_correct
#print axioms optimize_sign
#print axioms search_correct
#print axioms interAll_perm
#print axioms intersectAll_perm
#print axioms intersectAll_sort

-- T4
#print axioms EliasFano.bits_le
#print axioms EliasFano.length_unary_le
#print axioms EliasFano.decode_encode
#print axioms EliasFano.nextGeq_correct
#print axioms VByte.decode_encode
#print axioms VByte.length_write_le_iff

-- T5
#print axioms Wand.search_correct
#print axioms Wand.search_eq_exhaustive

-- T6
#print axioms BKTree.search_build
#print axioms EditDistance.lev_eq_zero_iff
#print axioms EditDistance.lev_symm
#print axioms EditDistance.lev_triangle
#print axioms EditDistance.program_eq_lev
#print axioms EditDistance.search_words

-- Phần mở rộng
#print axioms FMIndex.search_correct
#print axioms FMIndex.mem_find

end ViSearch.Audit
