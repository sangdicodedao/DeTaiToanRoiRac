import ViSearch.SetOps

/-!
# T2: xâu bit

Tệp này viết lại `visearch/core/bitset.py`. Một tập con của {0, …, n - 1} được lưu bằng ⌈n/64⌉ từ
máy 64 bit: số `x` thuộc tập khi bit thứ `x mod 64` của từ thứ `x / 64` bằng 1.

Tệp này chứng minh Mệnh đề 2.1:

1. đọc xâu bit ra thì được danh sách tăng ngặt gồm đúng các số có bit bằng 1 (`toSorted_correct`),
   nên ghi một danh sách vào xâu bit rồi đọc ra thì được lại chính nó (`toSorted_ofSorted`);
2. ba phép tính trên từng cặp từ máy cho cùng kết quả với ba phép trộn của T1
   (`inter_eq_merge`, `union_eq_merge`, `diff_eq_merge`);
3. mỗi phép cần đúng ⌈n/64⌉ phép tính từ máy, dù hai tập lớn hay nhỏ (`length_combine`).

Vòng lặp đọc xâu bit dựa vào hai mẹo trên từ máy khác 0: `x & (x - 1)` xóa bit 1 thấp nhất, còn
`~x & (x - 1)` có số bit 1 bằng vị trí của bit ấy. Cả hai được chứng minh ở đây, không coi là đã
biết.
-/

namespace ViSearch.BitSet

open SetOps

/-- Từ máy 64 bit. -/
abbrev Word := BitVec 64

/-! ## Hai mẹo trên từ máy -/

/-- Nếu bit 1 thấp nhất của `x` ở vị trí `c` thì trừ 1 làm bit ấy thành 0, mọi bit thấp hơn thành 1
và giữ nguyên các bit cao hơn. -/
theorem testBit_sub_one {x c : Nat} (hc : x.testBit c = true) (low : ∀ i < c, x.testBit i = false)
    (i : Nat) : (x - 1).testBit i = (decide (i < c) || (decide (c < i) && x.testBit i)) := by
  -- Viết x = 2^c · (2m + 1), khi đó x - 1 = 2^c · 2m + (2^c - 1).
  have hmod : x % 2 ^ c = 0 := Nat.eq_of_testBit_eq fun j => by
    rw [Nat.testBit_mod_two_pow, Nat.zero_testBit]
    by_cases hj : j < c <;> simp [hj, low]
  have hodd : x / 2 ^ c % 2 = 1 := by simpa [Nat.testBit_to_div_mod] using hc
  obtain ⟨m, hm⟩ : ∃ m, x / 2 ^ c = 2 * m + 1 := ⟨x / 2 ^ c / 2, by omega⟩
  have hx : x = 2 ^ c * (2 * m + 1) + 0 := by
    have := Nat.div_add_mod x (2 ^ c)
    rw [hmod, hm] at this
    exact this.symm
  have hpos := Nat.two_pow_pos c
  have hpred : x - 1 = 2 ^ c * (2 * m) + (2 ^ c - 1) := by
    rw [hx, Nat.mul_add]
    omega
  rw [hpred, Nat.testBit_mul_pow_two_add _ (by omega)]
  conv => rhs; rw [hx, Nat.testBit_mul_pow_two_add _ hpos]
  rcases Nat.lt_trichotomy i c with h | rfl | h
  · simp [h]
  · simp
  · obtain ⟨k, hk⟩ : ∃ k, i - c = k + 1 := ⟨i - c - 1, by omega⟩
    have h₁ : 2 * m / 2 = m := by omega
    have h₂ : (2 * m + 1) / 2 = m := by omega
    simp [h, Nat.lt_asymm h, hk, Nat.testBit_succ, h₁, h₂]

/-- Từ máy khác 0 có bit 1 thấp nhất. -/
theorem exists_lowest {x : Word} (hx : x ≠ 0#64) :
    ∃ c < 64, x.getLsbD c = true ∧ ∀ i < c, x.getLsbD i = false := by
  have some : ∃ i < 64, x.getLsbD i = true := by
    refine Classical.byContradiction fun h => hx (BitVec.eq_of_getLsbD_eq fun i => ?_)
    cases hi : x.getLsbD i with
    | false => simp
    | true => exact absurd ⟨i, i.isLt, hi⟩ h
  obtain ⟨i, hi, hbit⟩ := some
  induction i using Nat.strongRecOn with
  | ind i ih =>
    by_cases h : ∃ j < i, x.getLsbD j = true
    · obtain ⟨j, hj, hb⟩ := h
      exact ih j hj (by omega) hb
    · refine ⟨i, hi, hbit, fun j hj => ?_⟩
      cases hb : x.getLsbD j with
      | false => rfl
      | true => exact absurd ⟨j, hj, hb⟩ h

/-- Với từ máy khác 0, phép trừ 1 không tràn. -/
theorem toNat_sub_one {x : Word} (hx : x ≠ 0#64) : (x - 1#64).toNat = x.toNat - 1 := by
  have hpos : x.toNat ≠ 0 := fun h => hx (BitVec.eq_of_toNat_eq h)
  have := x.isLt
  rw [BitVec.toNat_sub]
  simp only [BitVec.toNat_ofNat, Nat.reducePow, Nat.reduceMod] at *
  omega

/-- Các bit của `x - 1` khi bit 1 thấp nhất của từ máy `x` ở vị trí `c`. -/
theorem getLsbD_sub_one {x : Word} {c : Nat} (hc : x.getLsbD c = true)
    (low : ∀ i < c, x.getLsbD i = false) (i : Nat) :
    (x - 1#64).getLsbD i = (decide (i < c) || (decide (c < i) && x.getLsbD i)) := by
  have hx : x ≠ 0#64 := fun h => by simp [h] at hc
  rw [← BitVec.testBit_toNat, toNat_sub_one hx, testBit_sub_one hc low]
  rfl

/-- (T2) Số bit 1 của một từ máy, ứng với lệnh đếm bit `popcount64`. -/
def popcount (x : Word) : Nat := (List.range 64).countP x.getLsbD

/-- (T2) Vị trí của bit 1 thấp nhất, tính như `ctz64`: đếm bit của `~x & (x - 1)`. -/
def ctz (x : Word) : Nat := popcount (~~~x &&& (x - 1#64))

/-- Trong `n` số đầu tiên có đúng `min c n` số nhỏ hơn `c`. -/
theorem countP_range_lt (c n : Nat) : (List.range n).countP (· < c) = min c n := by
  induction n with
  | zero => simp
  | succ n ih =>
    rw [List.range_succ, List.countP_append, ih]
    by_cases h : n < c <;> simp [h] <;> omega

/-- (T2) `ctz64` đúng: nó trả về vị trí của bit 1 thấp nhất. -/
theorem ctz_eq {x : Word} {c : Nat} (h64 : c < 64) (hc : x.getLsbD c = true)
    (low : ∀ i < c, x.getLsbD i = false) : ctz x = c := by
  have : ∀ i ∈ List.range 64, (~~~x &&& (x - 1#64)).getLsbD i = decide (i < c) := fun i hi => by
    rw [BitVec.getLsbD_and, BitVec.getLsbD_not, getLsbD_sub_one hc low]
    rcases Nat.lt_trichotomy i c with h | rfl | h
    · simp [h, low i h, List.mem_range.mp hi]
    · simp
    · cases hb : x.getLsbD i <;> simp [Nat.lt_asymm h, h]
  rw [ctz, popcount, List.countP_congr fun i hi => by rw [this i hi], countP_range_lt]
  omega

/-! ## Đọc xâu bit ra danh sách -/

/-- (T2) Vòng `while word != 0` của `_to_sorted`: ghi vị trí của bit 1 thấp nhất rồi xóa bit ấy.
`base` là số ứng với bit 0 của từ máy đang đọc. -/
def readWord (base : Nat) (x : Word) : List Int :=
  if x = 0#64 then [] else ((base + ctz x : Nat) : Int) :: readWord base (x &&& (x - 1#64))
termination_by x.toNat
decreasing_by
  next h =>
  have hpos : x.toNat ≠ 0 := fun e => h (BitVec.eq_of_toNat_eq e)
  have hle : (x &&& (x - 1#64)).toNat ≤ (x - 1#64).toNat := by
    rw [BitVec.toNat_and]; exact Nat.and_le_right
  rw [toNat_sub_one h] at hle
  omega

/-- (T2) Đọc một từ máy: được danh sách tăng ngặt gồm đúng các vị trí có bit 1. -/
theorem readWord_correct (base : Nat) (x : Word) :
    Increasing (readWord base x) ∧
      ∀ v : Int, v ∈ readWord base x ↔ ∃ i, x.getLsbD i = true ∧ v = ((base + i : Nat) : Int) := by
  induction x using readWord.induct base with
  | case1 => rw [readWord]; simp [Increasing]
  | case2 x hx ih =>
    obtain ⟨c, h64, hc, low⟩ := exists_lowest hx
    -- Xóa bit 1 thấp nhất: còn lại đúng những bit 1 ở vị trí khác `c`, và chúng đều cao hơn `c`.
    have clear : ∀ i, (x &&& (x - 1#64)).getLsbD i = (decide (c < i) && x.getLsbD i) := fun i => by
      rw [BitVec.getLsbD_and, getLsbD_sub_one hc low]
      rcases Nat.lt_trichotomy i c with h | rfl | h
      · simp [h, Nat.lt_asymm h, low i h]
      · simp
      · simp [h, Nat.lt_asymm h]
    rw [readWord, if_neg hx, ctz_eq h64 hc low]
    refine ⟨List.pairwise_cons.mpr ⟨fun v hv => ?_, ih.1⟩, fun v => ?_⟩
    · obtain ⟨i, hi, rfl⟩ := (ih.2 v).mp hv
      rw [clear, Bool.and_eq_true, decide_eq_true_eq] at hi
      omega
    · rw [List.mem_cons, ih.2]
      constructor
      · rintro (rfl | ⟨i, hi, rfl⟩)
        · exact ⟨c, hc, rfl⟩
        · rw [clear, Bool.and_eq_true] at hi
          exact ⟨i, hi.2, rfl⟩
      · rintro ⟨i, hi, rfl⟩
        by_cases h : i = c
        · exact .inl (by rw [h])
        · have : c < i := (Nat.lt_or_ge i c).elim (fun h' => by simp [low i h'] at hi) (by omega)
          exact .inr ⟨i, by simp [clear, this, hi], rfl⟩

/-- (T2) Phép hỏi `x in s`: xem bit thứ `x mod 64` của từ thứ `x / 64`. -/
def has (words : List Word) (x : Nat) : Bool := (words.getD (x / 64) 0#64).getLsbD (x % 64)

/-- (T2) `_to_sorted`: đọc lần lượt từng từ máy; từ thứ `k` ứng với 64 số kể từ `64k`. -/
def toSorted (words : List Word) (k : Nat := 0) : List Int :=
  match words with
  | [] => []
  | x :: rest => readWord (64 * k) x ++ toSorted rest (k + 1)

/-- Hỏi trên xâu bit có từ máy đầu tiên là `w`. -/
theorem has_cons (w : Word) (rest : List Word) (x : Nat) :
    has (w :: rest) x = if x < 64 then w.getLsbD x else has rest (x - 64) := by
  unfold has
  split
  · next h => rw [Nat.div_eq_of_lt h, Nat.mod_eq_of_lt h]; rfl
  · next h =>
    have h₁ : x / 64 = (x - 64) / 64 + 1 := by omega
    have h₂ : x % 64 = (x - 64) % 64 := by omega
    rw [h₁, h₂, List.getD_cons_succ]

/-- Bước quy nạp của `toSorted_correct`, khi từ máy đầu tiên của `words` là từ thứ `k` của xâu. -/
theorem toSorted_from (words : List Word) (k : Nat) :
    Increasing (toSorted words k) ∧
      ∀ v : Int, v ∈ toSorted words k ↔
        ∃ x, has words x = true ∧ v = ((64 * k + x : Nat) : Int) := by
  induction words generalizing k with
  | nil => simp [toSorted, has, Increasing]
  | cons w rest ih =>
    have ⟨hw, memw⟩ := readWord_correct (64 * k) w
    have ⟨hr, memr⟩ := ih (k + 1)
    have small : ∀ {i}, w.getLsbD i = true → i < 64 := fun {i} hi =>
      Nat.lt_of_not_le fun h => by simp [BitVec.getLsbD_ge w i h] at hi
    refine ⟨List.pairwise_append.mpr ⟨hw, hr, fun u hu v hv => ?_⟩, fun v => ?_⟩
    · obtain ⟨i, hi, rfl⟩ := (memw u).mp hu
      obtain ⟨x, _, rfl⟩ := (memr v).mp hv
      have := small hi
      omega
    · rw [toSorted, List.mem_append, memw, memr]
      constructor
      · rintro (⟨i, hi, rfl⟩ | ⟨x, hx, rfl⟩)
        · exact ⟨i, by rw [has_cons, if_pos (small hi), hi], rfl⟩
        · refine ⟨x + 64, by rw [has_cons, if_neg (by omega), Nat.add_sub_cancel, hx], ?_⟩
          omega
      · rintro ⟨x, hx, rfl⟩
        rw [has_cons] at hx
        split at hx
        · exact .inl ⟨x, hx, rfl⟩
        · exact .inr ⟨x - 64, hx, by omega⟩

/-- (T2, định lý chính) Đọc xâu bit ra thì được danh sách tăng ngặt gồm đúng những số thuộc tập. -/
theorem toSorted_correct (words : List Word) :
    Increasing (toSorted words) ∧ ∀ v, v ∈ toSorted words ↔ 0 ≤ v ∧ has words v.toNat = true := by
  have ⟨hinc, hmem⟩ := toSorted_from words 0
  refine ⟨hinc, fun v => (hmem v).trans ⟨?_, fun ⟨h₀, hv⟩ => ⟨v.toNat, hv, by omega⟩⟩⟩
  rintro ⟨x, hx, rfl⟩
  exact ⟨by omega, by simpa using hx⟩

/-! ## Ghi danh sách vào xâu bit -/

/-- (T2) `words[v >> 6] |= 1 << (v & 63)`: thêm `v` vào tập. -/
def add (words : List Word) (v : Int) : List Word :=
  words.modify (· ||| 1#64 <<< (v.toNat % 64)) (v.toNat / 64)

/-- (T2) Xâu bit của tập rỗng: ⌈n/64⌉ từ máy bằng 0. -/
def empty (n : Nat) : List Word := List.replicate ((n + 63) / 64) 0#64

/-- (T2) `BitSet.from_sorted`: thêm lần lượt từng số của danh sách vào tập rỗng. -/
def ofList (n : Nat) (values : List Int) : List Word := values.foldl add (empty n)

/-- Thêm `v` thì chỉ câu trả lời cho `v` thay đổi. -/
theorem has_add {words : List Word} {v : Int} (h : v.toNat / 64 < words.length) (x : Nat) :
    has (add words v) x = (decide (x = v.toNat) || has words x) := by
  unfold has add
  rw [List.getD_eq_getElem?_getD, List.getD_eq_getElem?_getD, List.getElem?_modify]
  by_cases hw : v.toNat / 64 = x / 64
  · rw [← hw, List.getElem?_eq_getElem h]
    have h64 : x % 64 < 64 := Nat.mod_lt _ (by omega)
    by_cases hx : x = v.toNat
    · simp [hx, Nat.mod_lt]
    · have : x % 64 ≠ v.toNat % 64 := by omega
      have : x % 64 < v.toNat % 64 ∨ x % 64 - v.toNat % 64 ≠ 0 := by omega
      rcases this with h | h <;> simp [hx, h]
  · have hx : x ≠ v.toNat := fun e => hw (by rw [e])
    simp [hw, hx]

/-- Thêm nhiều số vào một xâu bit có sẵn. -/
theorem has_foldl_add {values : List Int} {words : List Word}
    (h : ∀ v ∈ values, v.toNat / 64 < words.length) (x : Nat) :
    has (values.foldl add words) x = true ↔ (∃ v ∈ values, v.toNat = x) ∨ has words x = true := by
  induction values generalizing words with
  | nil => simp
  | cons v rest ih =>
    have ⟨hv, hrest⟩ := List.forall_mem_cons.mp h
    rw [List.foldl_cons, ih (by simpa [add] using hrest), has_add hv]
    simp only [Bool.or_eq_true, decide_eq_true_eq, List.mem_cons, exists_eq_or_imp,
      eq_comm (a := x)]
    exact or_left_comm.trans or_assoc.symm

/-- Số từ máy không đổi khi thêm phần tử. -/
theorem length_foldl_add (values : List Int) (words : List Word) :
    (values.foldl add words).length = words.length := by
  induction values generalizing words with
  | nil => rfl
  | cons v rest ih => rw [List.foldl_cons, ih, add, List.length_modify]

/-- (T2) `A` là tập con của {0, …, n - 1} viết thành danh sách tăng ngặt. -/
structure Subset (n : Nat) (A : List Int) : Prop where
  increasing : Increasing A
  within : ∀ v ∈ A, 0 ≤ v ∧ v < n

/-- (T2) Hỏi trên xâu bit cho cùng câu trả lời với tìm trong danh sách. -/
theorem has_ofList {n : Nat} {values : List Int} (h : ∀ v ∈ values, 0 ≤ v ∧ v < n) (v : Int) :
    (0 ≤ v ∧ has (ofList n values) v.toNat = true) ↔ v ∈ values := by
  have fits : ∀ v ∈ values, v.toNat / 64 < (empty n).length := fun v hv => by
    have := h v hv
    simp only [empty, List.length_replicate]
    omega
  have none : has (empty n) v.toNat = false := by
    simp only [has, empty, List.getD_eq_getElem?_getD, List.getElem?_replicate]
    split <;> simp
  rw [ofList, has_foldl_add fits, none]
  constructor
  · rintro ⟨h₀, ⟨u, hu, e⟩ | hf⟩
    · have := h u hu
      have : u = v := by omega
      exact this ▸ hu
    · cases hf
  · exact fun hv => ⟨(h v hv).1, .inl ⟨v, hv, rfl⟩⟩

/-- (T2, định lý chính) Ghi một danh sách tăng ngặt vào xâu bit rồi đọc ra thì được lại chính nó. Vì
vậy hai cách biểu diễn tương đương. -/
theorem toSorted_ofSorted {n : Nat} {A : List Int} (h : Subset n A) : toSorted (ofList n A) = A :=
  have ⟨hinc, hmem⟩ := toSorted_correct (ofList n A)
  hinc.ext h.increasing fun v => (hmem v).trans (has_ofList h.within v)

/-! ## Giao, hợp, hiệu trên từng cặp từ máy -/

/-- (T2) `_combine`: mỗi vòng lặp tính một từ máy của kết quả từ hai từ máy cùng chỗ. -/
def combine (op : Word → Word → Word) (a b : List Word) : List Word := List.zipWith op a b

/-- Phép tính `op` làm việc trên từng bit theo hàm `f` thì kết quả của `combine` cũng vậy. -/
theorem has_combine {op : Word → Word → Word} {f : Bool → Bool → Bool}
    (hop : ∀ u v i, i < 64 → (op u v).getLsbD i = f (u.getLsbD i) (v.getLsbD i))
    (hf : f false false = false) {a b : List Word} (hlen : a.length = b.length) (x : Nat) :
    has (combine op a b) x = f (has a x) (has b x) := by
  have h64 : x % 64 < 64 := Nat.mod_lt _ (by omega)
  unfold has combine
  simp only [List.getD_eq_getElem?_getD, List.getElem?_zipWith]
  by_cases h : x / 64 < a.length
  · rw [List.getElem?_eq_getElem h, List.getElem?_eq_getElem (hlen ▸ h)]
    exact hop _ _ _ h64
  · rw [List.getElem?_eq_none (by omega), List.getElem?_eq_none (by omega)]
    simp [hf]

/-- (T2, định lý chính) Phép tính trên hai xâu bit tạo ra đúng ⌈n/64⌉ từ máy, mỗi từ bằng một phép
tính; con số này không phụ thuộc hai tập có bao nhiêu phần tử. -/
theorem length_combine (op : Word → Word → Word) (n : Nat) (A B : List Int) :
    (combine op (ofList n A) (ofList n B)).length = (n + 63) / 64 := by
  simp [combine, ofList, length_foldl_add, empty]

section
variable {n : Nat} {A B : List Int} (hA : Subset n A) (hB : Subset n B)
include hA hB

/-- Đọc kết quả của `combine` ra danh sách rồi hỏi một số có thuộc danh sách ấy không. -/
theorem mem_combine {op : Word → Word → Word} {f : Bool → Bool → Bool}
    (hop : ∀ u v i, i < 64 → (op u v).getLsbD i = f (u.getLsbD i) (v.getLsbD i))
    (hf : f false false = false) (v : Int) :
    v ∈ toSorted (combine op (ofList n A) (ofList n B)) ↔
      f (decide (v ∈ A)) (decide (v ∈ B)) = true := by
  rw [(toSorted_correct _).2, has_combine hop hf (by simp [ofList, length_foldl_add])]
  by_cases h₀ : 0 ≤ v
  · have ha := has_ofList hA.within v
    have hb := has_ofList hB.within v
    simp only [h₀, true_and] at ha hb ⊢
    rw [← Bool.decide_eq_true (b := has (ofList n A) v.toNat), decide_eq_decide.mpr ha,
      ← Bool.decide_eq_true (b := has (ofList n B) v.toNat), decide_eq_decide.mpr hb]
  · have ha : v ∉ A := fun h => h₀ (hA.within v h).1
    have hb : v ∉ B := fun h => h₀ (hB.within v h).1
    simp [h₀, ha, hb, hf]

/-- (T2, định lý chính) Giao trên xâu bit (`&`) cho cùng danh sách với giao trộn. -/
theorem inter_eq_merge :
    toSorted (combine (· &&& ·) (ofList n A) (ofList n B)) = intersectMerge A B :=
  have ⟨hinc, hmem⟩ := intersectMerge_correct hA.increasing hB.increasing
  (toSorted_correct _).1.ext hinc fun v => by
    rw [hmem, mem_combine hA hB (f := (· && ·)) (fun _ _ _ _ => BitVec.getLsbD_and) rfl]
    simp

/-- (T2, định lý chính) Hợp trên xâu bit (`|`) cho cùng danh sách với hợp trộn. -/
theorem union_eq_merge :
    toSorted (combine (· ||| ·) (ofList n A) (ofList n B)) = unionMerge A B :=
  have ⟨hinc, hmem⟩ := unionMerge_correct hA.increasing hB.increasing
  (toSorted_correct _).1.ext hinc fun v => by
    rw [hmem, mem_combine hA hB (f := (· || ·)) (fun _ _ _ _ => BitVec.getLsbD_or) rfl]
    simp

/-- (T2, định lý chính) Hiệu trên xâu bit (`& ~`) cho cùng danh sách với hiệu trộn. Phần bù ở gốc kế
hoạch của T3 là phép này, với `A` là tập tài liệu còn sống. -/
theorem diff_eq_merge :
    toSorted (combine (· &&& ~~~·) (ofList n A) (ofList n B)) = differenceMerge A B :=
  have ⟨hinc, hmem⟩ := differenceMerge_correct hA.increasing hB.increasing
  (toSorted_correct _).1.ext hinc fun v => by
    rw [hmem, mem_combine hA hB (f := fun a b => a && !b)
      (fun _ _ i hi => by simp [BitVec.getLsbD_and, BitVec.getLsbD_not, hi]) rfl]
    simp

end

/-! ## Hợp nhiều danh sách -/

/-- (T2) `union_many`: đánh dấu mọi danh sách lên cùng một xâu bit rồi đọc ra. -/
def unionMany (n : Nat) (lists : List (List Int)) : List Int :=
  toSorted (lists.foldl (fun marks values => values.foldl add marks) (empty n))

/-- (T2, định lý chính) `union_many` cho danh sách tăng ngặt gồm đúng những số có trong ít nhất một
danh sách. -/
theorem unionMany_correct {n : Nat} {lists : List (List Int)}
    (h : ∀ l ∈ lists, ∀ v ∈ l, 0 ≤ v ∧ v < n) :
    Increasing (unionMany n lists) ∧ ∀ v, v ∈ unionMany n lists ↔ ∃ l ∈ lists, v ∈ l := by
  have flat : unionMany n lists = toSorted (ofList n lists.flatten) := by
    rw [unionMany, ofList, List.foldl_flatten]
  have within : ∀ v ∈ lists.flatten, 0 ≤ v ∧ v < n := fun v hv =>
    have ⟨l, hl, hvl⟩ := List.mem_flatten.mp hv
    h l hl v hvl
  have ⟨hinc, hmem⟩ := toSorted_correct (ofList n lists.flatten)
  rw [flat]
  exact ⟨hinc, fun v => (hmem v).trans ((has_ofList within v).trans List.mem_flatten)⟩

end ViSearch.BitSet
