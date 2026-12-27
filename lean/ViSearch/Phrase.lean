import ViSearch.Query

/-!
# T2: tìm cụm từ là một phép giao

Tệp này chứng minh Mệnh đề 2.2, cơ sở của `Resolver._phrase_in`. Các tài liệu được xếp nối tiếp trên
một trục số, sau mỗi tài liệu chừa một ô trống. Gọi A_r là tập địa chỉ của những từ được chấp nhận ở
chỗ thứ r của cụm từ, và A_r - r là tập ấy dời về trước r ô. Khi đó giao của mọi A_r - r gồm đúng
địa chỉ của những chỗ cụm từ bắt đầu.

Định lý chính, `mem_search`, nói về phép tìm trọn vẹn: lập các danh sách địa chỉ, dời chỗ, giao
chúng bằng `intersect_merge` của T1, rồi đổi mỗi địa chỉ về số thứ tự tài liệu và vị trí trong tài
liệu.

Mã Python còn đi tắt hai chỗ: bắt đầu từ âm tiết hiếm nhất, và chỉ đọc địa chỉ trong những tài liệu
còn khả năng khớp. `search_perm` và `intersectAll_filter` cho biết hai cách ấy không làm đổi kết
quả.
-/

namespace ViSearch.Phrase

open SetOps

variable {α : Type}

/-! ## Trục địa chỉ -/

/-- (T2) Các ô trên trục địa chỉ: từng từ của tài liệu đầu, một ô trống, rồi tới tài liệu sau. -/
def cells : List (List α) → List (Option α)
  | [] => []
  | doc :: docs => doc.map some ++ none :: cells docs

/-- (T2) σ(d): địa chỉ của ô đầu tiên thuộc tài liệu thứ `d`, bằng tổng của (độ dài + 1) trên các
tài liệu đứng trước. -/
def start : List (List α) → Nat → Nat
  | [], _ => 0
  | _ :: _, 0 => 0
  | doc :: docs, d + 1 => doc.length + 1 + start docs d

/-- (T2) Đổi địa chỉ về số thứ tự tài liệu và vị trí trong tài liệu, ứng với `_docs_at` và `_locate`
của Python. -/
def locate : List (List α) → Nat → Nat × Nat
  | [], p => (0, p)
  | doc :: docs, p =>
    if p ≤ doc.length then (0, p)
    else ((locate docs (p - (doc.length + 1))).1 + 1, (locate docs (p - (doc.length + 1))).2)

/-- (T2) Địa chỉ của mọi từ thỏa `accept`, theo thứ tự tăng, khi ô đầu tiên có địa chỉ `p`. -/
def addresses (accept : α → Bool) : List (Option α) → (p : Nat := 0) → List Int
  | [], _ => []
  | some t :: rest, p =>
    if accept t then (p : Int) :: addresses accept rest (p + 1) else addresses accept rest (p + 1)
  | none :: rest, p => addresses accept rest (p + 1)

/-- (T2) `A_r - r`: dời mọi địa chỉ về trước `r` ô, bỏ những địa chỉ nhỏ hơn `r` vì cụm từ không bắt
đầu trước địa chỉ 0. -/
def shift (r : Nat) (A : List Int) : List Int := (A.filter fun a => (r : Int) ≤ a).map (· - r)

/-- (T2) Các danh sách `A_r - r` của một cụm từ. `V r` là điều kiện nhận từ ở chỗ thứ `r`; nó cho
phép một chỗ nhận nhiều biến thể, chẳng hạn khi gõ không dấu. -/
def shifted (docs : List (List α)) (r : Nat) : List (α → Bool) → List (List Int)
  | [] => []
  | V :: rest => shift r (addresses V (cells docs)) :: shifted docs (r + 1) rest

/-- (T2) Tìm cụm từ: giao mọi danh sách đã dời chỗ, rồi đổi từng địa chỉ thành cặp gồm số thứ tự tài
liệu và vị trí. -/
def search (docs : List (List α)) (phrase : List (α → Bool)) : List (Nat × Nat) :=
  (intersectAll (shifted docs 0 phrase)).map fun p => locate docs p.toNat

/-! ## Địa chỉ và ô -/

/-- Danh sách địa chỉ tăng ngặt và gồm đúng các ô có từ được chấp nhận. -/
theorem addresses_correct (accept : α → Bool) (l : List (Option α)) (p : Nat) :
    Increasing (addresses accept l p) ∧
      ∀ a : Int, a ∈ addresses accept l p ↔
        ∃ j t, l[j]? = some (some t) ∧ accept t = true ∧ a = ((p + j : Nat) : Int) := by
  induction l generalizing p with
  | nil => simp [addresses, Increasing]
  | cons cell rest ih =>
    have ⟨hinc, hmem⟩ := ih (p + 1)
    -- Ô đầu tiên có địa chỉ `p`; mọi địa chỉ của phần còn lại lớn hơn `p`.
    have later : ∀ a ∈ addresses accept rest (p + 1), (p : Int) < a := fun a ha => by
      obtain ⟨j, _, _, _, rfl⟩ := (hmem a).mp ha
      omega
    have step : ∀ a : Int, (∃ j t, (cell :: rest)[j]? = some (some t) ∧ accept t = true ∧
        a = ((p + j : Nat) : Int)) ↔
        (∃ t, cell = some t ∧ accept t = true ∧ a = p) ∨ a ∈ addresses accept rest (p + 1) := by
      intro a
      rw [hmem]
      constructor
      · rintro ⟨_ | j, t, hj, ht, rfl⟩
        · exact .inl ⟨t, by simpa using hj, ht, by simp⟩
        · exact .inr ⟨j, t, by simpa using hj, ht, by omega⟩
      · rintro (⟨t, rfl, ht, rfl⟩ | ⟨j, t, hj, ht, rfl⟩)
        · exact ⟨0, t, by simp, ht, by simp⟩
        · exact ⟨j + 1, t, by simpa using hj, ht, by omega⟩
    refine ⟨?_, fun a => .trans ?_ (step a).symm⟩
    · cases cell with
      | none => exact hinc
      | some t =>
        rw [addresses]
        split
        · exact List.pairwise_cons.mpr ⟨later, hinc⟩
        · exact hinc
    · cases cell with
      | none => simp [addresses]
      | some t =>
        rw [addresses]
        split
        · next h => simp [h]
        · next h => simp [h]

/-- Dời chỗ giữ thứ tự tăng ngặt; `p` thuộc danh sách đã dời khi và chỉ khi `p + r` thuộc danh sách
ban đầu và `p` không âm. -/
theorem shift_correct {r : Nat} {A : List Int} (hA : Increasing A) :
    Increasing (shift r A) ∧ ∀ p, p ∈ shift r A ↔ 0 ≤ p ∧ p + r ∈ A := by
  refine ⟨List.pairwise_map.mpr ((hA.filter _).imp fun h => by omega), fun p => ?_⟩
  simp only [shift, List.mem_map, List.mem_filter, decide_eq_true_eq]
  constructor
  · rintro ⟨a, ⟨ha, hr⟩, rfl⟩
    exact ⟨by omega, by rwa [Int.sub_add_cancel]⟩
  · exact fun ⟨h₀, h⟩ => ⟨p + r, ⟨h, by omega⟩, by omega⟩

/-- Các danh sách đã dời chỗ đều tăng ngặt; `p` thuộc mọi danh sách ấy khi và chỉ khi ô `p + r` có
từ được chấp nhận ở chỗ thứ `r`, với mọi chỗ của cụm từ. -/
theorem shifted_correct (docs : List (List α)) (r : Nat) (phrase : List (α → Bool)) :
    (∀ A ∈ shifted docs r phrase, Increasing A) ∧
      ∀ p : Nat, (∀ A ∈ shifted docs r phrase, (p : Int) ∈ A) ↔
        ∀ k V, phrase[k]? = some V →
          ∃ t, (cells docs)[p + r + k]? = some (some t) ∧ V t = true := by
  induction phrase generalizing r with
  | nil => simp [shifted]
  | cons V rest ih =>
    have ⟨hA, memA⟩ := addresses_correct V (cells docs) 0
    have ⟨hS, memS⟩ := shift_correct (r := r) hA
    have ⟨hrest, memrest⟩ := ih (r + 1)
    refine ⟨List.forall_mem_cons.mpr ⟨hS, hrest⟩, fun p => ?_⟩
    have here : (p : Int) ∈ shift r (addresses V (cells docs)) ↔
        ∃ t, (cells docs)[p + r]? = some (some t) ∧ V t = true := by
      rw [memS, memA]
      constructor
      · rintro ⟨_, j, t, hj, ht, e⟩
        have : j = p + r := by omega
        exact ⟨t, this ▸ hj, ht⟩
      · rintro ⟨t, hj, ht⟩
        exact ⟨by omega, p + r, t, hj, ht, by omega⟩
    rw [shifted, List.forall_mem_cons, here, memrest]
    constructor
    · rintro ⟨h₀, h⟩ (_ | k) W hW
      · rw [List.getElem?_cons_zero, Option.some.injEq] at hW
        exact hW ▸ h₀
      · have := h k W (by simpa using hW)
        rwa [show p + (r + 1) + k = p + r + (k + 1) by omega] at this
    · intro h
      refine ⟨h 0 V (by simp), fun k W hW => ?_⟩
      have := h (k + 1) W (by simpa using hW)
      rwa [show p + r + (k + 1) = p + (r + 1) + k by omega] at this

/-! ## Ô trống giữa hai tài liệu -/

/-- `locate` là phép ngược của `start`: ô thứ `i` của tài liệu `d` nằm ở địa chỉ σ(d) + i. -/
theorem locate_start {docs : List (List α)} {d i : Nat} {doc : List α} (hd : docs[d]? = some doc)
    (hi : i ≤ doc.length) : locate docs (start docs d + i) = (d, i) := by
  induction docs generalizing d with
  | nil => simp at hd
  | cons first docs ih =>
    cases d with
    | zero =>
      have : first = doc := by simpa using hd
      rw [start, locate, if_pos (by rw [this]; omega), Nat.zero_add]
    | succ d =>
      rw [start, locate, if_neg (by omega),
        show first.length + 1 + start docs d + i - (first.length + 1) = start docs d + i by omega,
        ih (by simpa using hd)]

/-- (T2, định lý chính) `m + 1` ô liền nhau kể từ ô `p` đều có từ khi và chỉ khi chúng nằm gọn trong
một tài liệu, kể từ vị trí mà `locate` trả về. Vì vậy cụm từ không bao giờ khớp vắt qua hai tài
liệu. -/
theorem cells_iff (docs : List (List α)) (p : Nat) (P : Nat → α → Prop) (m : Nat) :
    (∀ k ≤ m, ∃ t, (cells docs)[p + k]? = some (some t) ∧ P k t) ↔
      ∃ doc, docs[(locate docs p).1]? = some doc ∧
        ∀ k ≤ m, ∃ t, doc[(locate docs p).2 + k]? = some t ∧ P k t := by
  induction docs generalizing p with
  | nil =>
    refine ⟨fun h => ?_, fun ⟨_, h, _⟩ => by simp at h⟩
    obtain ⟨t, ht, _⟩ := h 0 (Nat.zero_le m)
    simp [cells] at ht
  | cons doc docs ih =>
    -- Ba loại ô: trong tài liệu đầu, ô trống ngay sau nó, và các ô của những tài liệu còn lại.
    have inside : ∀ j < doc.length, (cells (doc :: docs))[j]? = doc[j]?.map some := fun j hj => by
      rw [cells, List.getElem?_append_left (by simpa using hj), List.getElem?_map]
    have gap : (cells (doc :: docs))[doc.length]? = some none := by
      rw [cells, List.getElem?_append_right (by simp)]
      simp
    have beyond : ∀ j, (cells (doc :: docs))[doc.length + 1 + j]? = (cells docs)[j]? := fun j => by
      rw [cells, List.getElem?_append_right (by simp; omega), List.length_map,
        show doc.length + 1 + j - doc.length = j + 1 by omega, List.getElem?_cons_succ]
    rw [locate]
    split
    · next hp =>
      simp only [List.getElem?_cons_zero, Option.some.injEq, exists_eq_left']
      constructor
      · intro h
        -- Nếu có ô nằm ngoài tài liệu đầu thì ô trống cũng nằm trong dãy, mà ô trống không có từ.
        have short : ∀ k ≤ m, p + k < doc.length := fun k hk => Nat.lt_of_not_le fun hge => by
          obtain ⟨t, ht, _⟩ := h (doc.length - p) (by omega)
          rw [show p + (doc.length - p) = doc.length by omega, gap] at ht
          cases ht
        intro k hk
        obtain ⟨t, ht, hP⟩ := h k hk
        rw [inside _ (short k hk)] at ht
        exact ⟨t, by simpa using ht, hP⟩
      · intro h k hk
        obtain ⟨t, ht, hP⟩ := h k hk
        have hlt := (List.getElem?_eq_some_iff.mp ht).1
        exact ⟨t, by rw [inside _ hlt, ht]; rfl, hP⟩
    · next hp =>
      simp only [List.getElem?_cons_succ]
      rw [← ih]
      have same : ∀ k, (cells (doc :: docs))[p + k]? = (cells docs)[p - (doc.length + 1) + k]? :=
        fun k => by
          rw [← beyond, show doc.length + 1 + (p - (doc.length + 1) + k) = p + k by omega]
      simp only [same]

/-! ## Phép tìm trọn vẹn -/

/-- Hai cách nói "mọi chỗ của cụm từ": theo từng điều kiện của cụm từ, và theo chỉ số từ 0 tới độ
dài trừ 1. `R k t` nghĩa là ở chỗ thứ `k` có từ `t`. -/
theorem every_place (V : α → Bool) (rest : List (α → Bool)) (R : Nat → α → Prop) :
    (∀ k W, (V :: rest)[k]? = some W → ∃ t, R k t ∧ W t = true) ↔
      ∀ k ≤ rest.length, ∃ t, R k t ∧ ∀ W, (V :: rest)[k]? = some W → W t = true := by
  constructor
  · intro h k hk
    have hk : k < (V :: rest).length := by simpa using Nat.lt_succ_of_le hk
    obtain ⟨t, ht, hW⟩ := h k _ (List.getElem?_eq_getElem hk)
    refine ⟨t, ht, fun W hW' => ?_⟩
    rw [List.getElem?_eq_getElem hk, Option.some.injEq] at hW'
    exact hW' ▸ hW
  · intro h k W hW
    obtain ⟨hk, _⟩ := List.getElem?_eq_some_iff.mp hW
    obtain ⟨t, ht, hall⟩ := h k (by simpa using Nat.le_of_lt_succ hk)
    exact ⟨t, ht, hall W hW⟩

/-- Địa chỉ `p` thuộc giao của các danh sách đã dời chỗ khi và chỉ khi cụm từ khớp trong tài liệu và
tại vị trí mà `locate` trả về. -/
theorem mem_intersect (docs : List (List α)) (V : α → Bool) (rest : List (α → Bool)) :
    Increasing (intersectAll (shifted docs 0 (V :: rest))) ∧
      ∀ p : Int, p ∈ intersectAll (shifted docs 0 (V :: rest)) ↔ 0 ≤ p ∧
        ∃ doc, docs[(locate docs p.toNat).1]? = some doc ∧
          ∀ k W, (V :: rest)[k]? = some W →
            ∃ t, doc[(locate docs p.toNat).2 + k]? = some t ∧ W t = true := by
  have ⟨hinc, hmem⟩ := shifted_correct docs 0 (V :: rest)
  have ⟨hI, memI⟩ := intersectAll_correct _ _ hinc
  have key : ∀ n : Nat, (n : Int) ∈ intersectAll (shifted docs 0 (V :: rest)) ↔
      ∃ doc, docs[(locate docs n).1]? = some doc ∧ ∀ k W, (V :: rest)[k]? = some W →
        ∃ t, doc[(locate docs n).2 + k]? = some t ∧ W t = true := fun n => by
    refine (memI n).trans ((hmem n).trans ?_)
    rw [every_place, Nat.add_zero, cells_iff]
    exact exists_congr fun doc => and_congr_right fun _ => (every_place V rest _).symm
  refine ⟨hI, fun p => ⟨fun h => ?_, fun ⟨h₀, h⟩ => ?_⟩⟩
  · -- Danh sách đầu tiên chỉ có địa chỉ không âm.
    have h₀ : 0 ≤ p := (((shift_correct (addresses_correct V (cells docs) 0).1).2 p).mp
      ((memI p).mp h _ (List.mem_cons_self _ _))).1
    exact ⟨h₀, (key p.toNat).mp (by rwa [Int.toNat_of_nonneg h₀])⟩
  · have := (key p.toNat).mpr h
    rwa [Int.toNat_of_nonneg h₀] at this

/-- (T2, định lý chính) Cặp (tài liệu `d`, vị trí `i`) thuộc kết quả khi và chỉ khi từ thứ `i + k`
của tài liệu `d` được chấp nhận ở chỗ thứ `k`, với mọi chỗ của cụm từ. -/
theorem mem_search (docs : List (List α)) {phrase : List (α → Bool)} (hne : phrase ≠ [])
    (d i : Nat) :
    (d, i) ∈ search docs phrase ↔ ∃ doc, docs[d]? = some doc ∧
      ∀ k V, phrase[k]? = some V → ∃ t, doc[i + k]? = some t ∧ V t = true := by
  match phrase, hne with
  | V :: rest, _ =>
    have ⟨_, hmem⟩ := mem_intersect docs V rest
    simp only [search, List.mem_map, hmem]
    constructor
    · rintro ⟨p, ⟨_, h⟩, e⟩
      rwa [e] at h
    · rintro ⟨doc, hd, h⟩
      obtain ⟨t, ht, _⟩ := h 0 V (by simp)
      have hi := (List.getElem?_eq_some_iff.mp ht).1
      have e := locate_start hd (i := i) (by omega)
      refine ⟨((start docs d + i : Nat) : Int), ⟨by omega, ?_⟩, ?_⟩
      · rw [Int.toNat_ofNat, e]; exact ⟨doc, hd, h⟩
      · rw [Int.toNat_ofNat, e]

/-- `locate` giữ thứ tự: địa chỉ lớn hơn thì ở tài liệu sau, hoặc cùng tài liệu nhưng vị trí sau. -/
theorem locate_lt (docs : List (List α)) {p q : Nat} (h : p < q) :
    (locate docs p).1 < (locate docs q).1 ∨
      (locate docs p).1 = (locate docs q).1 ∧ (locate docs p).2 < (locate docs q).2 := by
  induction docs generalizing p q with
  | nil => exact .inr ⟨rfl, h⟩
  | cons doc docs ih =>
    rw [locate, locate]
    split <;> split
    · exact .inr ⟨rfl, h⟩
    · exact .inl (Nat.succ_pos _)
    · omega
    · have := ih (p := p - (doc.length + 1)) (q := q - (doc.length + 1)) (by omega)
      simp only
      omega

/-- (T2) Kết quả xếp theo tài liệu rồi theo vị trí, mỗi chỗ khớp xuất hiện đúng một lần. Vì vậy
`_docs_at` đếm số chỗ khớp của từng tài liệu mà chỉ cần so với tài liệu liền trước. -/
theorem search_sorted (docs : List (List α)) (phrase : List (α → Bool)) :
    (search docs phrase).Pairwise fun a b => a.1 < b.1 ∨ a.1 = b.1 ∧ a.2 < b.2 := by
  match phrase with
  | [] => simp [search, shifted, intersectAll]
  | V :: rest =>
    have ⟨hinc, hmem⟩ := mem_intersect docs V rest
    refine List.pairwise_map.mpr (hinc.imp_of_mem fun hp hq h => locate_lt docs ?_)
    have := ((hmem _).mp hp).1
    have := ((hmem _).mp hq).1
    omega

/-- (T2) Giao các danh sách theo thứ tự nào cũng được cùng kết quả, nên `_phrase_in` được phép bắt
đầu từ âm tiết hiếm nhất. -/
theorem search_perm (docs : List (List α)) (phrase : List (α → Bool)) {lists : List (List Int)}
    (h : lists.Perm (shifted docs 0 phrase)) :
    (intersectAll lists).map (fun p => locate docs p.toNat) = search docs phrase := by
  rw [search, intersectAll_perm h.symm (shifted_correct docs 0 phrase).1]

/-- (T2) Bỏ bớt phần tử trước khi giao không làm đổi kết quả, miễn là mọi phần tử chung được giữ
lại. `_phrase_in` dùng điều này khi chỉ đọc địa chỉ trong những tài liệu còn khả năng khớp. Mỗi danh
sách đi kèm điều kiện giữ lại của nó. -/
theorem intersectAll_filter (lists : List (List Int × (Int → Bool)))
    (hinc : ∀ x ∈ lists, Increasing x.1)
    (keep : ∀ p, (∀ x ∈ lists, p ∈ x.1) → ∀ x ∈ lists, x.2 p = true) :
    intersectAll (lists.map fun x => x.1.filter x.2) = intersectAll (lists.map (·.1)) := by
  match lists with
  | [] => rfl
  | x :: rest =>
    have ⟨hx, hrest⟩ := List.forall_mem_cons.mp hinc
    have h₁ : ∀ m ∈ x.1.filter x.2 :: rest.map (fun y => y.1.filter y.2), Increasing m := by
      simp only [List.forall_mem_cons, List.forall_mem_map]
      exact ⟨hx.filter _, fun y hy => (hrest y hy).filter _⟩
    have h₂ : ∀ m ∈ x.1 :: rest.map (fun y => y.1), Increasing m := by
      simp only [List.forall_mem_cons, List.forall_mem_map]
      exact ⟨hx, hrest⟩
    have ⟨inc₁, mem₁⟩ := intersectAll_correct _ _ h₁
    have ⟨inc₂, mem₂⟩ := intersectAll_correct _ _ h₂
    refine inc₁.ext inc₂ fun p => (mem₁ p).trans (.trans ?_ (mem₂ p).symm)
    simp only [List.forall_mem_cons, List.forall_mem_map, List.mem_filter]
    refine ⟨fun h => ⟨h.1.1, fun y hy => (h.2 y hy).1⟩, fun h => ?_⟩
    have k := List.forall_mem_cons.mp (keep p (List.forall_mem_cons.mpr h))
    exact ⟨⟨h.1, k.1⟩, fun y hy => ⟨h.2 y hy, k.2 y hy⟩⟩

end ViSearch.Phrase
