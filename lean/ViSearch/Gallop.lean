import ViSearch.SetOps

/-!
# T1: tìm nhị phân, tìm bằng bước nhảy và giao nhảy

Tệp này viết lại bằng Lean hai hàm `gallop_geq` và `intersect_gallop` trong
`visearch/core/setops.py`. Khác với `SetOps.lean`, ở đây giữ nguyên các chỉ số `low`, `high`, `mid`
của mã Python; mảng được mô tả bằng hàm `b` từ chỉ số tới giá trị, cùng số phần tử `m`.

Mỗi hàm tìm trả về thêm số phép so sánh với phần tử của mảng. Nhờ vậy chứng minh được cả tính đúng
lẫn hai cận: với g là khoảng cách từ chỗ bắt đầu tới đáp án, một lần tìm bằng bước nhảy tốn không
quá 2⌈log₂(g + 1)⌉ + 1 phép so sánh (Bổ đề 1.4a); cả lượt giao tốn không quá
|A| (2⌈log₂(1 + |B|/|A|)⌉ + 4) phép so sánh (Định lý 1.4).
-/

namespace ViSearch.Gallop

/-- `j` là chỉ số đầu tiên trong [low, high) mà `less` sai, hoặc bằng `high` nếu không có. -/
structure IsFirst (less : Nat → Bool) (low high j : Nat) : Prop where
  low_le : low ≤ j
  le_high : j ≤ high
  before : ∀ i, low ≤ i → i < j → less i = true
  after : j < high → less j = false

/-! ## Tìm nhị phân -/

/-- Tìm nhị phân trên [low, high); trả về chỉ số tìm được và số lần gọi `less`. -/
def bisect (less : Nat → Bool) (low high : Nat) : Nat × Nat :=
  if low < high then
    let mid := (low + high) / 2
    let (j, count) := if less mid then bisect less (mid + 1) high else bisect less low mid
    (j, count + 1)
  else (low, 0)
termination_by high - low

/-- `less` đúng ở một đoạn đầu rồi sai từ đó trở đi. -/
def Falling (less : Nat → Bool) (low high : Nat) : Prop :=
  ∀ i j, low ≤ i → i < j → j < high → less j = true → less i = true

theorem bisect_correct {less : Nat → Bool} {low high : Nat} (h : low ≤ high)
    (hf : Falling less low high) : IsFirst less low high (bisect less low high).1 := by
  rw [bisect]
  split
  · next hlt =>
    dsimp only
    split
    · next hmid =>
      have ih := bisect_correct (less := less) (low := (low + high) / 2 + 1) (high := high)
        (by omega) fun i j hi hij hj => hf i j (by omega) hij hj
      refine ⟨by have := ih.low_le; omega, ih.le_high, fun i hi hij => ?_, ih.after⟩
      rcases Nat.lt_trichotomy i ((low + high) / 2) with h | rfl | h
      · exact hf i _ hi h (by omega) hmid
      · exact hmid
      · exact ih.before i h hij
    · next hmid =>
      have hmid : less ((low + high) / 2) = false := by simpa using hmid
      have ih := bisect_correct (less := less) (low := low) (high := (low + high) / 2)
        (by omega) fun i j hi hij hj => hf i j hi hij (by omega)
      refine ⟨ih.low_le, by have := ih.le_high; omega, ih.before, fun _ => ?_⟩
      rcases Nat.lt_or_ge (bisect less low ((low + high) / 2)).1 ((low + high) / 2) with h | h
      · exact ih.after h
      · rw [Nat.le_antisymm ih.le_high h]; exact hmid
  · next hge => exact ⟨Nat.le_refl _, h, fun i hi hij => by omega, fun h => absurd h hge⟩
termination_by high - low

/-- Đoạn có ít hơn 2^s phần tử thì tìm nhị phân gọi `less` không quá s lần. -/
theorem bisect_count {less : Nat → Bool} {low high s : Nat} (h : high < low + 2 ^ s) :
    (bisect less low high).2 ≤ s := by
  rw [bisect]
  split
  · next hlt =>
    cases s with
    | zero => simp at h; omega
    | succ s =>
      rw [Nat.pow_succ] at h
      dsimp only
      split
      · exact Nat.succ_le_succ (bisect_count (by omega))
      · exact Nat.succ_le_succ (bisect_count (by omega))
  · exact Nat.zero_le _
termination_by high - low

/-! ## Bước nhảy tăng gấp đôi -/

/-- Vòng lặp nhảy của `gallop_geq`, với bước hiện tại là `2 ^ e`. Trả về đoạn [low, high) còn phải
tìm và số lần gọi `less`. -/
def jump (less : Nat → Bool) (m low high e : Nat) : (Nat × Nat) × Nat :=
  if high < m then
    if less high then
      let (range, count) := jump less m (high + 1) (high + 2 ^ e) (e + 1)
      (range, count + 1)
    else ((low, high), 1)
  else ((low, m), 0)
termination_by m - high
decreasing_by have := Nat.two_pow_pos e; omega

/-- `gallop_geq`: chỉ số đầu tiên không trước `start` mà `less` sai, và số lần gọi `less`. -/
def gallop (less : Nat → Bool) (m start : Nat) : Nat × Nat :=
  let range := jump less m start start 0
  let found := bisect less range.1.1 range.1.2
  (found.1, range.2 + found.2)

/-- Kết quả của vòng lặp nhảy khi bắt đầu từ `start` và đã nhảy `e` bước: đáp án nằm trong đoạn
[low, high], mà đoạn ấy hẹp hơn quãng đường đã nhảy. `t` là số bước nhảy cho tới lúc dừng. -/
structure Jumped (less : Nat → Bool) (m start e : Nat) (r : (Nat × Nat) × Nat) : Prop where
  low_le : start ≤ r.1.1
  le : r.1.1 ≤ r.1.2
  high_le : r.1.2 ≤ m
  before : ∀ i, start ≤ i → i < r.1.1 → less i = true
  after : r.1.2 < m → less r.1.2 = false
  cost : ∃ t, r.2 + e ≤ t + 1 ∧
    (t = 0 ∧ r.1.1 = start ∧ r.1.2 = start ∨
      ∃ d, t = d + 1 ∧ r.1.1 = start + 2 ^ d ∧ r.1.2 < r.1.1 + 2 ^ d)

/-- Bất biến của vòng lặp nhảy: sau `e` bước, `high = start + 2^e - 1` và mọi phần tử trước `low`
đều nhỏ hơn giá trị cần tìm. -/
theorem jump_spec {less : Nat → Bool} {m start low high e : Nat} (hf : Falling less start m)
    (hstart : start ≤ m) (hhigh : high + 1 = start + 2 ^ e)
    (hlow : e = 0 ∧ low = start ∨ ∃ d, e = d + 1 ∧ low = start + 2 ^ d) (hle : low ≤ m)
    (hbefore : ∀ i, start ≤ i → i < low → less i = true) :
    Jumped less m start e (jump less m low high e) := by
  have hpos := Nat.two_pow_pos e
  -- Hai trường hợp dừng có chung phần lớn lập luận.
  have stop (h count : Nat) (h₁ : low ≤ h) (h₂ : h ≤ m) (h₃ : h ≤ high) (h₄ : count ≤ 1)
      (h₅ : h < m → less h = false) : Jumped less m start e ((low, h), count) := by
    refine ⟨?_, h₁, h₂, hbefore, h₅, e, by dsimp only; omega, ?_⟩
    · rcases hlow with ⟨_, rfl⟩ | ⟨d, _, rfl⟩
      · exact Nat.le_refl _
      · exact Nat.le_add_right ..
    · rcases hlow with ⟨rfl, rfl⟩ | ⟨d, rfl, rfl⟩
      · exact .inl ⟨rfl, rfl, by dsimp only at *; simp at hhigh; omega⟩
      · rw [Nat.pow_succ] at hhigh
        exact .inr ⟨d, rfl, rfl, by dsimp only; omega⟩
  have hlh : low ≤ high := by
    rcases hlow with ⟨rfl, rfl⟩ | ⟨d, rfl, rfl⟩
    · simp at hhigh; omega
    · have := Nat.two_pow_pos d; rw [Nat.pow_succ] at hhigh; omega
  rw [jump]
  split
  · next hm =>
    split
    · next hless =>
      have ih := jump_spec (low := high + 1) (high := high + 2 ^ e) (e := e + 1) hf hstart
        (by rw [Nat.pow_succ]; omega) (.inr ⟨e, rfl, hhigh⟩) hm fun i hi hij => by
          rcases Nat.lt_or_eq_of_le (Nat.le_of_lt_succ hij) with h | rfl
          · exact hf i high hi h hm hless
          · exact hless
      obtain ⟨t, h₁, h₂⟩ := ih.cost
      exact ⟨ih.low_le, ih.le, ih.high_le, ih.before, ih.after, t, by dsimp only; omega, h₂⟩
    · next hless =>
      exact stop high 1 hlh (Nat.le_of_lt hm) (Nat.le_refl _) (Nat.le_refl _)
        fun _ => by simpa using hless
  · next hm =>
    exact stop m 0 hle (Nat.le_refl _) (Nat.le_of_not_lt hm) (Nat.zero_le _)
      fun h => absurd h (Nat.lt_irrefl _)
termination_by m - high

/-- (Bổ đề 1.4a, tính đúng) Tìm bằng bước nhảy trả về chỉ số đầu tiên không trước `start` mà phần tử
ở đó không nhỏ hơn giá trị cần tìm. -/
theorem gallop_correct {less : Nat → Bool} {m start : Nat} (hf : Falling less start m)
    (hstart : start ≤ m) : IsFirst less start m (gallop less m start).1 := by
  have h := jump_spec (e := 0) hf hstart rfl (.inl ⟨rfl, rfl⟩) hstart fun i h₁ h₂ => by omega
  have hb := bisect_correct h.le fun i j hi hij hj =>
    hf i j (Nat.le_trans h.low_le hi) hij (Nat.lt_of_lt_of_le hj h.high_le)
  unfold gallop
  dsimp only
  refine ⟨Nat.le_trans h.low_le hb.low_le, Nat.le_trans hb.le_high h.high_le,
    fun i hi hij => ?_, ?_⟩
  · rcases Nat.lt_or_ge i (jump less m start start 0).1.1 with h' | h'
    · exact h.before i hi h'
    · exact hb.before i h' hij
  · intro hm
    rcases Nat.lt_or_eq_of_le hb.le_high with h' | h'
    · exact hb.after h'
    · rw [h'] at hm ⊢; exact h.after hm

/-- (Bổ đề 1.4a, chi phí) Gọi g là khoảng cách từ `start` tới đáp án. Với mọi `c` thỏa g + 1 ≤ 2^c,
tức là c ≥ ⌈log₂(g + 1)⌉, số phép so sánh không quá 2c + 1. -/
theorem gallop_count {less : Nat → Bool} {m start c : Nat} (hf : Falling less start m)
    (hstart : start ≤ m) (hc : (gallop less m start).1 - start + 1 ≤ 2 ^ c) :
    (gallop less m start).2 ≤ 2 * c + 1 := by
  have h := jump_spec (e := 0) hf hstart rfl (.inl ⟨rfl, rfl⟩) hstart fun i h₁ h₂ => by omega
  have hb := bisect_correct h.le fun i j hi hij hj =>
    hf i j (Nat.le_trans h.low_le hi) hij (Nat.lt_of_lt_of_le hj h.high_le)
  have hlow := hb.low_le
  have hcost := h.cost
  unfold gallop at hc ⊢
  dsimp only at hc ⊢
  generalize jump less m start start 0 = range at *
  obtain ⟨t, h₁, ⟨rfl, h₂, h₃⟩ | ⟨d, rfl, h₂, h₃⟩⟩ := hcost
  · have : (bisect less range.1.1 range.1.2).2 ≤ 0 := bisect_count (by rw [h₂, h₃]; simp)
    omega
  · have hcount := bisect_count (less := less) h₃
    generalize bisect less range.1.1 range.1.2 = found at *
    have : 2 ^ d < 2 ^ c := by omega
    have := (Nat.pow_lt_pow_iff_right (by decide)).mp this
    omega

/-! ## Giao nhảy -/

/-- `intersect_gallop`: với từng phần tử của `a`, tìm tiếp trên B từ chỗ đang đứng. -/
def intersect (b : Nat → Int) (m : Nat) : List Int → Nat → List Int
  | [], _ => []
  | x :: a, j =>
    let j := (gallop (b · < x) m j).1
    if j = m then []
    else if b j = x then x :: intersect b m a (j + 1)
    else intersect b m a j

/-- (Định lý 1.4, tính đúng) Giao nhảy từ vị trí `start` cho một dãy tăng ngặt gồm đúng những phần
tử của `a` có mặt trong B từ vị trí ấy trở đi. -/
theorem intersect_correct {b : Nat → Int} {m : Nat} (hb : ∀ i j, i < j → j < m → b i < b j)
    {a : List Int} (ha : SetOps.Increasing a) {start : Nat} (hstart : start ≤ m) :
    SetOps.Increasing (intersect b m a start) ∧
      ∀ x, x ∈ intersect b m a start ↔ x ∈ a ∧ ∃ i, start ≤ i ∧ i < m ∧ b i = x := by
  induction a generalizing start with
  | nil => exact ⟨.nil, by simp [intersect]⟩
  | cons x a ih =>
    have ⟨hx, ha⟩ := List.pairwise_cons.mp ha
    have hj := gallop_correct (less := (b · < x)) (start := start) (m := m)
      (fun i j _ hij hj h => by
        have := hb i j hij hj
        simp only [decide_eq_true_eq] at h ⊢; omega) hstart
    rw [intersect]
    generalize (gallop (b · < x) m start).1 = j at hj
    have hbefore : ∀ i, start ≤ i → i < j → b i < x := fun i h₁ h₂ => by
      simpa using hj.before i h₁ h₂
    split
    · next hjm =>
      -- Cả phần còn lại của B nhỏ hơn `x`, nên nhỏ hơn mọi phần tử còn lại của `a`.
      refine ⟨.nil, fun y => ⟨fun h => absurd h (List.not_mem_nil _), ?_⟩⟩
      rintro ⟨hy, i, h₁, h₂, rfl⟩
      have := hbefore i h₁ (by omega)
      rcases List.mem_cons.mp hy with h | h
      · omega
      · have := hx _ h; omega
    · next hjm =>
      have hjm : j < m := Nat.lt_of_le_of_ne hj.le_high hjm
      have hge : x ≤ b j := Int.not_lt.mp (by simpa using hj.after hjm)
      split
      · next heq =>
        have ih := ih ha (start := j + 1) hjm
        refine ⟨List.pairwise_cons.mpr ⟨fun y hy => hx y ((ih.2 y).mp hy).1, ih.1⟩, fun y => ?_⟩
        rw [List.mem_cons, ih.2, List.mem_cons]
        constructor
        · rintro (rfl | ⟨hy, i, h₁, h₂, h₃⟩)
          · exact ⟨.inl rfl, j, hj.low_le, hjm, heq⟩
          · exact ⟨.inr hy, i, by have := hj.low_le; omega, h₂, h₃⟩
        · rintro ⟨rfl | hy, i, h₁, h₂, rfl⟩
          · exact .inl rfl
          · refine .inr ⟨hy, i, ?_, h₂, rfl⟩
            have hxi := hx _ hy
            rcases Nat.lt_trichotomy i j with h | rfl | h
            · have := hbefore i h₁ h; omega
            · omega
            · exact h
      · next hne =>
        have ih := ih ha (start := j) (Nat.le_of_lt hjm)
        refine ⟨ih.1, fun y => ?_⟩
        rw [ih.2, List.mem_cons]
        constructor
        · rintro ⟨hy, i, h₁, h₂, h₃⟩
          exact ⟨.inr hy, i, Nat.le_trans hj.low_le h₁, h₂, h₃⟩
        · rintro ⟨rfl | hy, i, h₁, h₂, rfl⟩
          · rcases Nat.lt_trichotomy i j with h | rfl | h
            · have := hbefore i h₁ h; omega
            · exact absurd rfl hne
            · have := hb j i h h₂; omega
          · refine ⟨hy, i, ?_, h₂, rfl⟩
            have hxi := hx _ hy
            rcases Nat.lt_or_ge i j with h | h
            · have := hbefore i h₁ h; omega
            · exact h

/-! ## Chi phí của cả lượt giao -/

/-- Số phép so sánh với phần tử của B trong cả lượt `intersect_gallop`: các phép so sánh của từng
lần nhảy, thêm một phép thử bằng nếu lần nhảy ấy chưa đi hết B. -/
def comparisons (b : Nat → Int) (m : Nat) : List Int → Nat → Nat
  | [], _ => 0
  | x :: a, j =>
    let found := gallop (b · < x) m j
    if found.1 = m then found.2
    else if b found.1 = x then found.2 + 1 + comparisons b m a (found.1 + 1)
    else found.2 + 1 + comparisons b m a found.1

/-- Có số mũ `l` đủ để y ≤ 2^l mà chỉ vượt `c` không quá y / 2^c. -/
theorem exists_exponent (c : Nat) {y : Nat} (hy : 0 < y) :
    ∃ l, y ≤ 2 ^ l ∧ 2 ^ c * l ≤ 2 ^ c * c + y := by
  by_cases h : y ≤ 2 ^ c
  · exact ⟨c, h, Nat.le_add_right _ _⟩
  · have hpos := Nat.two_pow_pos c
    have hlow := Nat.log2_self_le (n := y - 1) (by omega)
    have hhigh := Nat.lt_log2_self (n := y - 1)
    generalize Nat.log2 (y - 1) = k at hlow hhigh
    have hck : c < k + 1 := (Nat.pow_lt_pow_iff_right (a := 2) (by decide)).mp (by omega)
    obtain ⟨t, rfl⟩ : ∃ t, k = c + t := ⟨k - c, by omega⟩
    refine ⟨c + t + 1, by omega, ?_⟩
    have ht : 2 ^ c * (t + 1) ≤ 2 ^ (c + t) := by
      rw [Nat.pow_add]
      exact Nat.mul_le_mul_left _ Nat.lt_two_pow_self
    rw [Nat.add_assoc, Nat.mul_add]
    omega

/-- Bước quy nạp của `intersect_count`. Mỗi phần tử của `a` tốn không quá 2c + 2 phép so sánh, cộng
thêm 2(g + 1) / 2^c; tổng các quãng nhảy g không vượt quá số phần tử còn lại của B. -/
theorem comparisons_le {b : Nat → Int} {m : Nat} (hb : ∀ i j, i < j → j < m → b i < b j) (c : Nat)
    (a : List Int) {start : Nat} (hstart : start ≤ m) :
    2 ^ c * comparisons b m a start ≤
      a.length * (2 ^ c * (2 * c + 2)) + 2 * (a.length + (m - start)) := by
  induction a generalizing start with
  | nil => simp [comparisons]
  | cons x a ih =>
    have hf : Falling (b · < x) start m := fun i j _ hij hj h => by
      have := hb i j hij hj
      simp only [decide_eq_true_eq] at h ⊢; omega
    have hj := gallop_correct hf hstart
    have hcount := fun l => gallop_count (c := l) hf hstart
    rw [comparisons]
    generalize gallop (b · < x) m start = found at *
    obtain ⟨l, hl, hcl⟩ := exists_exponent c (y := found.1 - start + 1) (Nat.succ_pos _)
    have hlow := hj.low_le
    have hhigh := hj.le_high
    -- Một lần nhảy cùng phép thử bằng, nhân với 2^c.
    have once : 2 ^ c * (found.2 + 1) ≤ 2 ^ c * (2 * c + 2) + 2 * (found.1 - start + 1) := by
      have := Nat.mul_le_mul_left (2 ^ c) (Nat.succ_le_succ (hcount l hl))
      simp only [Nat.mul_add, Nat.succ_eq_add_one, Nat.mul_left_comm (2 ^ c) 2] at this hcl ⊢
      omega
    have rest : ∀ next, found.1 ≤ next → next ≤ m →
        2 ^ c * (found.2 + 1 + comparisons b m a next) ≤
          (x :: a).length * (2 ^ c * (2 * c + 2)) + 2 * ((x :: a).length + (m - start)) := by
      intro next h₁ h₂
      have := ih h₂
      rw [Nat.mul_add, List.length_cons, Nat.succ_mul]
      omega
    split
    · next h =>
      refine Nat.le_trans (Nat.mul_le_mul_left _ ?_) (rest m hhigh (Nat.le_refl _))
      omega
    · next h =>
      have : found.1 < m := Nat.lt_of_le_of_ne hhigh h
      split
      · exact rest _ (Nat.le_succ _) this
      · exact rest _ (Nat.le_refl _) hhigh

/-- (Định lý 1.4, chi phí) Với mọi `c` thỏa 1 + |B|/|A| ≤ 2^c, tức là c ≥ ⌈log₂(1 + |B|/|A|)⌉, cả
lượt giao nhảy tốn không quá |A| (2c + 4) phép so sánh. -/
theorem intersect_count {b : Nat → Int} {m : Nat} (hb : ∀ i j, i < j → j < m → b i < b j)
    (a : List Int) {c : Nat} (hc : a.length + m ≤ a.length * 2 ^ c) :
    comparisons b m a 0 ≤ a.length * (2 * c + 4) := by
  refine Nat.le_of_mul_le_mul_left ?_ (Nat.two_pow_pos c)
  have := comparisons_le hb c a (Nat.zero_le m)
  rw [show 2 * c + 4 = 2 * c + 2 + 2 from rfl, Nat.mul_add a.length, Nat.mul_add,
    Nat.mul_left_comm (2 ^ c), Nat.mul_left_comm (2 ^ c) a.length 2, Nat.mul_comm (2 ^ c) 2,
    Nat.mul_left_comm a.length 2]
  omega

end ViSearch.Gallop
