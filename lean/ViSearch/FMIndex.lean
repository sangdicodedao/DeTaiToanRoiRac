import ViSearch.SetOps

/-!
# Phần mở rộng: tìm từ theo mẫu có dấu `*` bằng chỉ mục FM

Tệp này viết lại bằng Lean cách tìm trong `visearch/core/fm_index.py` rồi chứng minh nó trả về đúng
những từ khớp mẫu. Các bước:

1. bảng hậu tố của một văn bản `X` bất kỳ, và tính chất mà biến đổi Burrows–Wheeler dựa vào: các
   hàng bắt đầu bằng ký hiệu `c` xếp theo đúng thứ tự của danh sách A_c (`table_split`);
2. tìm lùi: ghép thêm một ký hiệu vào đầu chuỗi đang tìm thì hai đầu mút của khoảng hàng đổi theo
   công thức C_c + |{j ∈ A_c : j < i}| (`extend_correct`, `search_correct`);
3. văn bản của một từ điển đã xếp: dấu `$` đứng trước từ thứ `k` nằm ở hàng `k` (`row_text`). Nhờ
   vậy tìm được từ theo phần đầu, theo cả phần đầu lẫn phần đuôi, theo một mảnh ở giữa, và từ một
   hàng đi ngược về được từ chứa nó;
4. phép lọc lại: khớp tham lam các mảnh ở giữa cho đúng câu trả lời của định nghĩa (`test_iff`);
5. ghép lại: cả phép tìm trả về đúng những từ khớp mẫu (`mem_find`).

Ký hiệu là số tự nhiên: dấu `$` là 0, dấu `#` là `hash`, chữ nằm giữa hai số ấy. Cách nén các danh
sách A_c và cách sắp hậu tố nhanh không nằm trong mô hình.
-/

namespace ViSearch

namespace FMIndex

/-! ## Thứ tự từ điển và bảng hậu tố -/

/-- Thứ tự từ điển trên các dãy ký hiệu. Dãy là phần đầu của một dãy khác thì đứng trước dãy ấy. -/
def Less : List Nat → List Nat → Prop
  | _, [] => False
  | [], _ :: _ => True
  | x :: s, y :: t => x < y ∨ x = y ∧ Less s t

/-- Phép so sánh dừng ở chữ đầu tiên khác nhau. -/
instance decLess : ∀ s t, Decidable (Less s t)
  | [], [] => isFalse id
  | _ :: _, [] => isFalse id
  | [], _ :: _ => isTrue trivial
  | x :: s, y :: t =>
    if h : x < y then isTrue (.inl h)
    else if e : x = y then
      match decLess s t with
      | isTrue hs => isTrue (.inr ⟨e, hs⟩)
      | isFalse hs => isFalse fun h' => h'.elim h fun h' => hs h'.2
    else isFalse fun h' => h'.elim h fun h' => e h'.1

theorem not_less_nil (s : List Nat) : ¬ Less s [] := by
  cases s <;> exact id

theorem Less.irrefl : ∀ s, ¬ Less s s
  | [] => id
  | x :: s => fun h => h.elim (Nat.lt_irrefl x) fun h => Less.irrefl s h.2

theorem Less.trans : ∀ {s t u : List Nat}, Less s t → Less t u → Less s u
  | _, [], _, h, _ => (not_less_nil _ h).elim
  | _, _ :: _, [], _, h => h.elim
  | [], _ :: _, _ :: _, _, _ => trivial
  | x :: s, y :: t, z :: u, h₁, h₂ => by
    rcases h₁ with h₁ | ⟨rfl, h₁⟩ <;> rcases h₂ with h₂ | ⟨rfl, h₂⟩
    · exact .inl (Nat.lt_trans h₁ h₂)
    · exact .inl h₁
    · exact .inl h₂
    · exact .inr ⟨rfl, h₁.trans h₂⟩

theorem Less.total : ∀ {s t : List Nat}, s ≠ t → ¬ Less s t → Less t s
  | [], [], h, _ => absurd rfl h
  | [], _ :: _, _, h => absurd trivial h
  | _ :: _, [], _, _ => trivial
  | x :: s, y :: t, h, h' => by
    rcases Nat.lt_trichotomy x y with hxy | rfl | hxy
    · exact absurd (.inl hxy) h'
    · exact .inr ⟨rfl, Less.total (fun e => h (e ▸ rfl)) fun hs => h' (.inr ⟨rfl, hs⟩)⟩
    · exact .inl hxy

/-- Mọi hậu tố khác rỗng của một dãy. -/
def suffixes : List Nat → List (List Nat)
  | [] => []
  | x :: s => (x :: s) :: suffixes s

theorem mem_suffixes {s X : List Nat} : s ∈ suffixes X ↔ s ≠ [] ∧ s <:+ X := by
  induction X with
  | nil => simp [suffixes]
  | cons x X ih =>
    rw [suffixes, List.mem_cons, ih, List.suffix_cons_iff]
    constructor
    · rintro (rfl | ⟨h, h'⟩)
      · exact ⟨nofun, .inl rfl⟩
      · exact ⟨h, .inr h'⟩
    · rintro ⟨h, rfl | h'⟩
      · exact .inl rfl
      · exact .inr ⟨h, h'⟩

theorem length_suffixes (X : List Nat) : (suffixes X).length = X.length := by
  induction X <;> simp_all [suffixes]

/-- Chèn một dãy vào bảng đã xếp tăng. -/
def place (s : List Nat) : List (List Nat) → List (List Nat)
  | [] => [s]
  | t :: T => if Less s t then s :: t :: T else t :: place s T

theorem mem_place {s u : List Nat} {T : List (List Nat)} : u ∈ place s T ↔ u = s ∨ u ∈ T := by
  induction T with
  | nil => simp [place]
  | cons t T ih =>
    rw [place]; split
    · simp
    · simp only [List.mem_cons, ih]; exact or_left_comm

theorem length_place (s : List Nat) (T : List (List Nat)) : (place s T).length = T.length + 1 := by
  induction T with
  | nil => rfl
  | cons t T ih => rw [place]; split <;> simp [ih]

theorem sorted_place {s : List Nat} {T : List (List Nat)} (hT : T.Pairwise Less) (hs : s ∉ T) :
    (place s T).Pairwise Less := by
  induction T with
  | nil => simp [place]
  | cons t T ih =>
    have ⟨ht, hT'⟩ := List.pairwise_cons.mp hT
    rw [place]; split
    · next h =>
      refine List.pairwise_cons.mpr ⟨fun u hu => ?_, hT⟩
      rcases List.mem_cons.mp hu with rfl | hu
      · exact h
      · exact h.trans (ht u hu)
    · next h =>
      have hst : s ≠ t := fun e => hs (e ▸ .head _)
      refine List.pairwise_cons.mpr ⟨fun u hu => ?_, ih hT' fun h => hs (.tail _ h)⟩
      rcases mem_place.mp hu with rfl | hu
      · exact Less.total hst h
      · exact ht u hu

/-- Bảng hậu tố của `X`: mọi hậu tố khác rỗng, xếp tăng. Hậu tố đứng thứ `j` gọi là hàng `j`. -/
def table (X : List Nat) : List (List Nat) := (suffixes X).foldr place []

theorem mem_table {s X : List Nat} : s ∈ table X ↔ s ≠ [] ∧ s <:+ X := by
  rw [← mem_suffixes, table]
  induction suffixes X with
  | nil => simp
  | cons t T ih => rw [List.foldr_cons, mem_place, List.mem_cons, ih]

theorem length_table (X : List Nat) : (table X).length = X.length := by
  rw [← length_suffixes X, table]
  induction suffixes X with
  | nil => rfl
  | cons t T ih => rw [List.foldr_cons, length_place, ih, List.length_cons]

theorem sorted_table (X : List Nat) : (table X).Pairwise Less := by
  induction X with
  | nil => exact .nil
  | cons x X ih =>
    refine sorted_place ih fun h => ?_
    have := (mem_table.mp h).2.length_le
    simp at this; omega

/-! ## Danh sách A_c và một bước tìm lùi -/

/-- Hàng `j` của bảng. -/
def row (X : List Nat) (j : Nat) : List Nat := (table X).getD j []

theorem row_eq {X : List Nat} {j : Nat} (h : j < (table X).length) : row X j = (table X)[j] := by
  rw [row, List.getD_eq_getElem?_getD, List.getElem?_eq_getElem h, Option.getD_some]

theorem row_mem {X : List Nat} {j : Nat} (h : j < X.length) : row X j ∈ table X := by
  rw [← length_table] at h; rw [row_eq h]; exact List.getElem_mem h

theorem exists_row {X s : List Nat} (h : s ∈ table X) : ∃ j < X.length, row X j = s := by
  obtain ⟨j, hj, rfl⟩ := List.getElem_of_mem h
  exact ⟨j, length_table X ▸ hj, row_eq hj⟩

theorem row_less {X : List Nat} {i j : Nat} (hij : i < j) (hj : j < X.length) :
    Less (row X i) (row X j) := by
  rw [← length_table] at hj
  rw [row_eq hj, row_eq (Nat.lt_trans hij hj)]
  exact List.pairwise_iff_getElem.mp (sorted_table X) i j _ _ hij

/-- Hai hàng khác nhau là hai hậu tố khác nhau. -/
theorem row_inj {X : List Nat} {i j : Nat} (hi : i < X.length) (hj : j < X.length)
    (h : row X i = row X j) : i = j := by
  rcases Nat.lt_trichotomy i j with hij | hij | hij
  · exact absurd (h ▸ row_less hij hj) (Less.irrefl _)
  · exact hij
  · exact absurd (h ▸ row_less hij hi) (Less.irrefl _)

/-- C_c: số hàng bắt đầu bằng một ký hiệu nhỏ hơn `c`. -/
def start (X : List Nat) (c : Nat) : Nat := ((table X).filter (·.headD 0 < c)).length

/-- A_c: các hàng mà ký hiệu đứng ngay trước hậu tố ở hàng ấy là `c`, viết tăng dần. -/
def places (X : List Nat) (c : Nat) : List Nat :=
  let T := table X
  (List.range X.length).filter fun j => c :: T.getD j [] <:+ X

theorem mem_places {X : List Nat} {c j : Nat} :
    j ∈ places X c ↔ j < X.length ∧ c :: row X j <:+ X := by
  simp [places, row, List.mem_filter]

theorem sorted_places (X : List Nat) (c : Nat) : (places X c).Pairwise (· < ·) :=
  (List.pairwise_lt_range _).filter _

/-- Các hàng bắt đầu bằng `c`, theo thứ tự trong bảng, chính là `c` ghép trước các hàng trong A_c,
cũng theo thứ tự ấy. Đây là tính chất mà biến đổi Burrows–Wheeler dựa vào. -/
theorem table_split {X : List Nat} {c : Nat} (hc : ¬ [c] <:+ X) :
    table X = (table X).filter (·.headD 0 < c) ++
      ((places X c).map (c :: row X ·) ++ (table X).filter (c < ·.headD 0)) := by
  refine SetOps.sorted_ext Less.irrefl Less.trans (sorted_table X) ?_ fun s => ?_
  · refine List.pairwise_append.mpr ⟨(sorted_table X).filter _, List.pairwise_append.mpr
      ⟨List.pairwise_map.mpr ?_, (sorted_table X).filter _, ?_⟩, ?_⟩
    · exact (sorted_places X c).imp_of_mem fun _ hj hij =>
        .inr ⟨rfl, row_less hij (mem_places.mp hj).1⟩
    · intro s hs t ht
      obtain ⟨i, _, rfl⟩ := List.mem_map.mp hs
      cases t with
      | nil => simp at ht
      | cons y t => exact .inl (by simpa using (List.mem_filter.mp ht).2)
    · intro s hs t ht
      cases s with
      | nil => exact absurd rfl (mem_table.mp (List.mem_filter.mp hs).1).1
      | cons x s =>
        have hx : x < c := by simpa using (List.mem_filter.mp hs).2
        rcases List.mem_append.mp ht with ht | ht
        · obtain ⟨i, _, rfl⟩ := List.mem_map.mp ht
          exact .inl hx
        · cases t with
          | nil => simp at ht
          | cons y t => exact .inl (Nat.lt_trans hx (by simpa using (List.mem_filter.mp ht).2))
  · simp only [List.mem_append, List.mem_filter, List.mem_map, mem_places, decide_eq_true_eq]
    constructor
    · intro hs
      cases s with
      | nil => exact absurd rfl (mem_table.mp hs).1
      | cons x s =>
        rcases Nat.lt_trichotomy x c with hx | rfl | hx
        · exact .inl ⟨hs, hx⟩
        · have hsX := (mem_table.mp hs).2
          have hs' : s ≠ [] := fun e => hc (e ▸ hsX)
          obtain ⟨j, hj, rfl⟩ := exists_row (mem_table.mpr ⟨hs', (List.suffix_cons ..).trans hsX⟩)
          exact .inr (.inl ⟨j, ⟨hj, hsX⟩, rfl⟩)
        · exact .inr (.inr ⟨hs, hx⟩)
    · rintro (⟨h, _⟩ | ⟨j, ⟨_, h⟩, rfl⟩ | ⟨h, _⟩)
      · exact h
      · exact mem_table.mpr ⟨nofun, h⟩
      · exact h

/-- Một bước tìm lùi cho một đầu mút: C_c cộng số phần tử của A_c nhỏ hơn `i`. -/
def extend (X : List Nat) (c i : Nat) : Nat := start X c + (places X c).countP (· < i)

/-- Trên dãy tăng ngặt, phần tử thứ `k` không nhỏ hơn `a` khi và chỉ khi có không quá `k` phần tử
nhỏ hơn `a`. -/
theorem countP_lt_le_iff {A : List Nat} (hA : A.Pairwise (· < ·)) {k a : Nat} (hk : k < A.length) :
    A.countP (· < a) ≤ k ↔ a ≤ A[k] := by
  induction A generalizing k with
  | nil => simp at hk
  | cons x A ih =>
    have ⟨hx, hA'⟩ := List.pairwise_cons.mp hA
    by_cases h : x < a
    · rw [List.countP_cons_of_pos _ _ (by simpa using h)]
      cases k with
      | zero => simp; omega
      | succ k => simpa using ih hA' (by simpa using hk)
    · have h0 : A.countP (· < a) = 0 := by
        refine List.countP_eq_zero.mpr fun y hy => ?_
        have := hx y hy
        simp; omega
      rw [List.countP_cons_of_neg _ _ (by simpa using h), h0]
      cases k with
      | zero => simp; omega
      | succ k =>
        have := hx _ (List.getElem_mem (by simpa using hk : k < A.length))
        simp; omega

/-- Hàng thứ `k` trong số các hàng bắt đầu bằng `c` là `c` ghép trước hàng thứ `k` của A_c. -/
theorem row_start_add {X : List Nat} {c k : Nat} (hc : ¬ [c] <:+ X) (hk : k < (places X c).length) :
    start X c + k < X.length ∧ row X (start X c + k) = c :: row X (places X c)[k] := by
  have hlen := congrArg List.length (table_split hc)
  rw [length_table, List.length_append, List.length_append, List.length_map] at hlen
  have hj : start X c + k < X.length := by unfold start; omega
  refine ⟨hj, ?_⟩
  have : (table X)[start X c + k]? = some (c :: row X (places X c)[k]) := by
    rw [table_split hc]
    unfold start
    rw [List.getElem?_append_right (Nat.le_add_right ..), Nat.add_sub_cancel_left,
      List.getElem?_append_left (by simpa using hk), List.getElem?_map, List.getElem?_eq_getElem hk,
      Option.map_some']
  rw [row, List.getD_eq_getElem?_getD, this, Option.getD_some]

/-- (Định lý 8.1, một bước) Cho khoảng hàng [a, b). Các hàng thu được khi ghép `c` vào trước một
hàng của khoảng ấy cũng liền nhau, và chiếm đúng các hàng [extend c a, extend c b). -/
theorem extend_correct {X : List Nat} {c : Nat} (hc : ¬ [c] <:+ X) {a b j : Nat}
    (hj : j < X.length) :
    extend X c a ≤ j ∧ j < extend X c b ↔
      ∃ i < X.length, a ≤ i ∧ i < b ∧ row X j = c :: row X i := by
  constructor
  · rintro ⟨h₁, h₂⟩
    unfold extend at h₁ h₂
    have hcount := List.countP_le_length (p := (· < b)) (l := places X c)
    obtain ⟨k, rfl⟩ : ∃ k, j = start X c + k := ⟨j - start X c, by omega⟩
    have hk : k < (places X c).length := by omega
    refine ⟨(places X c)[k], (mem_places.mp (List.getElem_mem hk)).1, ?_, ?_,
      (row_start_add hc hk).2⟩
    · exact (countP_lt_le_iff (sorted_places X c) hk).mp (by omega)
    · refine Nat.lt_of_not_le fun h => ?_
      have := (countP_lt_le_iff (sorted_places X c) hk).mpr h
      omega
  · rintro ⟨i, hi, ha, hb, h⟩
    have hmem : i ∈ places X c := mem_places.mpr ⟨hi, h ▸ (mem_table.mp (row_mem hj)).2⟩
    obtain ⟨k, hk, rfl⟩ := List.getElem_of_mem hmem
    have ⟨hlt, hrow⟩ := row_start_add hc hk
    obtain rfl := row_inj hj hlt (h.trans hrow.symm)
    unfold extend
    have h₁ := (countP_lt_le_iff (sorted_places X c) hk).mpr ha
    have h₂ := mt (countP_lt_le_iff (sorted_places X c) hk).mp (Nat.not_le.mpr hb)
    omega

/-- Tìm lùi cả một mảnh, như `_extend` trong mã Python: đọc các chữ từ phải sang trái, mỗi chữ đổi
hai đầu mút của khoảng hàng. -/
def search (X : List Nat) : List Nat → Nat × Nat → Nat × Nat
  | [], rows => rows
  | c :: piece, rows =>
    let (first, last) := search X piece rows
    (extend X c first, extend X c last)

/-- (Định lý 8.1) Tìm lùi `piece` từ khoảng [a, b) cho đúng các hàng có dạng `piece` ghép trước một
hàng của khoảng ấy. Điều kiện `hpiece` nói rằng mảnh không chứa ký hiệu cuối cùng của văn bản, tức
dấu #. -/
theorem search_correct {X piece : List Nat} (hpiece : ∀ c ∈ piece, ¬ [c] <:+ X) {a b j : Nat}
    (hj : j < X.length) :
    (search X piece (a, b)).1 ≤ j ∧ j < (search X piece (a, b)).2 ↔
      ∃ i < X.length, a ≤ i ∧ i < b ∧ row X j = piece ++ row X i := by
  induction piece generalizing j with
  | nil =>
    refine ⟨fun h => ⟨j, hj, h.1, h.2, rfl⟩, ?_⟩
    rintro ⟨i, hi, ha, hb, h⟩
    obtain rfl := row_inj hj hi h
    exact ⟨ha, hb⟩
  | cons c piece ih =>
    have ih {j} (hj : j < X.length) := ih (fun d hd => hpiece d (.tail _ hd)) (j := j) hj
    rw [search, extend_correct (hpiece c (.head _)) hj]
    constructor
    · rintro ⟨k, hk, h₁, h₂, h⟩
      obtain ⟨i, hi, ha, hb, h'⟩ := (ih hk).mp ⟨h₁, h₂⟩
      exact ⟨i, hi, ha, hb, by rw [h, h']; rfl⟩
    · rintro ⟨i, hi, ha, hb, h⟩
      have hsuffix : piece ++ row X i <:+ X :=
        (List.suffix_cons ..).trans (h ▸ (mem_table.mp (row_mem hj)).2)
      have hne : piece ++ row X i ≠ [] := by
        simpa using fun _ => (mem_table.mp (row_mem hi)).1
      obtain ⟨k, hk, h'⟩ := exists_row (mem_table.mpr ⟨hne, hsuffix⟩)
      have ⟨h₁, h₂⟩ := (ih hk).mpr ⟨i, hi, ha, hb, h'⟩
      exact ⟨k, hk, h₁, h₂, by rw [h, h']; rfl⟩

/-- Trường hợp quen thuộc: nếu [a, b) là các hàng bắt đầu bằng `P` thì tìm lùi `piece` cho các hàng
bắt đầu bằng `piece ++ P`. -/
theorem search_prefix {X piece P : List Nat} (hpiece : ∀ c ∈ piece, ¬ [c] <:+ X) {a b : Nat}
    (hP : ∀ i < X.length, a ≤ i ∧ i < b ↔ P <+: row X i) {j : Nat} (hj : j < X.length) :
    (search X piece (a, b)).1 ≤ j ∧ j < (search X piece (a, b)).2 ↔ piece ++ P <+: row X j := by
  rw [search_correct hpiece hj]
  constructor
  · rintro ⟨i, hi, ha, hb, h⟩
    rw [h]
    exact (List.prefix_append_right_inj _).mpr ((hP i hi).mp ⟨ha, hb⟩)
  · rintro ⟨u, hu⟩
    have hsuffix := (mem_table.mp (row_mem hj)).2
    rw [← hu, List.append_assoc] at hsuffix
    have hne : P ++ u ≠ [] := by
      -- Nếu không thì `piece` là cả hàng `j`, nên chữ cuối của nó là chữ cuối của văn bản.
      intro h
      rw [List.append_assoc, h, List.append_nil] at hu
      rw [h, List.append_nil] at hsuffix
      rcases List.eq_nil_or_concat piece with rfl | ⟨p, c, rfl⟩
      · exact (mem_table.mp (row_mem hj)).1 hu.symm
      · rw [List.concat_eq_append] at hpiece hsuffix
        exact hpiece c (by simp) ((List.suffix_append ..).trans hsuffix)
    obtain ⟨i, hi, h⟩ := exists_row (mem_table.mpr ⟨hne, (List.suffix_append ..).trans hsuffix⟩)
    have ⟨ha, hb⟩ := (hP i hi).mpr (h ▸ List.prefix_append ..)
    exact ⟨i, hi, ha, hb, by rw [h, ← hu, List.append_assoc]⟩

/-! ## Từ điển -/

/-- Văn bản của một từ điển: `$ w₀ $ w₁ $ … $ w_{m-1} $ #`. Dấu `$` là số 0, dấu `#` là số
`hash`. -/
def text (hash : Nat) : List (List Nat) → List Nat
  | [] => [0, hash]
  | w :: ws => 0 :: (w ++ text hash ws)

/-- Từ điển hợp lệ: mọi chữ nằm giữa `$` và `#`, các từ xếp không giảm. -/
structure Dictionary (hash : Nat) (ws : List (List Nat)) : Prop where
  letters : ∀ w ∈ ws, ∀ x ∈ w, 0 < x ∧ x < hash
  sorted : ws.Pairwise fun v w => ¬ Less w v
  hash_pos : 0 < hash

theorem Dictionary.tail {hash : Nat} {w : List Nat} {ws : List (List Nat)}
    (h : Dictionary hash (w :: ws)) : Dictionary hash ws :=
  ⟨fun v hv => h.letters v (.tail _ hv), (List.pairwise_cons.mp h.sorted).2, h.hash_pos⟩

theorem text_eq_cons (hash : Nat) : ∀ ws, ∃ rest, text hash ws = 0 :: rest
  | [] => ⟨_, rfl⟩
  | _ :: _ => ⟨_, rfl⟩

/-- Hai từ không giảm, theo sau là hai dãy tăng cùng mở đầu bằng `$`, thì cả dãy vẫn tăng. -/
theorem less_append {v w r s : List Nat} (hv : ∀ x ∈ v, 0 < x) (h : ¬ Less v w)
    (hrs : Less (0 :: r) (0 :: s)) : Less (w ++ 0 :: r) (v ++ 0 :: s) := by
  induction w generalizing v with
  | nil =>
    cases v with
    | nil => exact hrs
    | cons y v => exact .inl (hv y (.head _))
  | cons x w ih =>
    cases v with
    | nil => exact absurd trivial h
    | cons y v =>
      rcases Nat.lt_trichotomy x y with hxy | rfl | hxy
      · exact .inl hxy
      · exact .inr ⟨rfl, ih (fun x hx => hv x (.tail _ hx)) fun h' => h (.inr ⟨rfl, h'⟩)⟩
      · exact absurd (.inl hxy) h

/-- Bỏ từ đầu tiên thì được một văn bản lớn hơn. -/
theorem text_less {hash : Nat} {w : List Nat} {ws : List (List Nat)}
    (h : Dictionary hash (w :: ws)) : Less (text hash (w :: ws)) (text hash ws) := by
  induction ws generalizing w with
  | nil =>
    refine .inr ⟨rfl, ?_⟩
    cases w with
    | nil => exact .inl h.hash_pos
    | cons x w => exact .inl (h.letters _ (.head _) x (.head _)).2
  | cons v ws ih =>
    have hvw := (List.pairwise_cons.mp h.sorted).1 v (.head _)
    obtain ⟨r, hr⟩ := text_eq_cons hash (v :: ws)
    obtain ⟨s, hs⟩ := text_eq_cons hash ws
    have hrs := ih h.tail
    rw [hr, hs] at hrs
    refine .inr ⟨rfl, ?_⟩
    show Less (w ++ text hash (v :: ws)) (v ++ text hash ws)
    rw [hr, hs]
    exact less_append (fun x hx => (h.letters v (by simp) x hx).1) hvw hrs

/-- Các hậu tố mở đầu bằng `$`, từ dài tới ngắn. -/
def starts (hash : Nat) : List (List Nat) → List (List Nat)
  | [] => [text hash []]
  | w :: ws => text hash (w :: ws) :: starts hash ws

theorem length_starts (hash : Nat) (ws : List (List Nat)) :
    (starts hash ws).length = ws.length + 1 := by
  induction ws <;> simp_all [starts]

theorem getElem?_starts {hash : Nat} {ws : List (List Nat)} {k : Nat} (hk : k ≤ ws.length) :
    (starts hash ws)[k]? = some (text hash (ws.drop k)) := by
  induction ws generalizing k with
  | nil => obtain rfl := Nat.le_zero.mp hk; rfl
  | cons w ws ih =>
    cases k with
    | zero => simp [starts]
    | succ k => simpa [starts] using ih (Nat.le_of_succ_le_succ hk)

theorem text_less_starts {hash : Nat} {w : List Nat} {ws : List (List Nat)}
    (h : Dictionary hash (w :: ws)) : ∀ s ∈ starts hash ws, Less (text hash (w :: ws)) s := by
  induction ws generalizing w with
  | nil => intro s hs; rw [List.mem_singleton.mp hs]; exact text_less h
  | cons v ws ih =>
    intro s hs
    rcases List.mem_cons.mp hs with rfl | hs
    · exact text_less h
    · exact (text_less h).trans (ih h.tail s hs)

theorem sorted_starts {hash : Nat} {ws : List (List Nat)} (h : Dictionary hash ws) :
    (starts hash ws).Pairwise Less := by
  induction ws with
  | nil => simp [starts]
  | cons w ws ih => exact List.pairwise_cons.mpr ⟨text_less_starts h, ih h.tail⟩

/-- Hậu tố của `u ++ r` hoặc là hậu tố của `r`, hoặc có dạng `v ++ r` với `v` là hậu tố khác rỗng
của `u`. -/
theorem suffix_append_iff {s u r : List Nat} :
    s <:+ u ++ r ↔ s <:+ r ∨ ∃ v, v ≠ [] ∧ v <:+ u ∧ s = v ++ r := by
  induction u with
  | nil => exact ⟨.inl, fun h => h.resolve_right fun ⟨_, hv, hv', _⟩ => hv (List.suffix_nil.mp hv')⟩
  | cons x u ih =>
    rw [List.cons_append, List.suffix_cons_iff, ih]
    constructor
    · rintro (rfl | h | ⟨v, hv, hvu, rfl⟩)
      · exact .inr ⟨x :: u, nofun, List.suffix_rfl, rfl⟩
      · exact .inl h
      · exact .inr ⟨v, hv, hvu.trans (List.suffix_cons ..), rfl⟩
    · rintro (h | ⟨v, hv, hvu, rfl⟩)
      · exact .inr (.inl h)
      · rcases List.suffix_cons_iff.mp hvu with rfl | hvu
        · exact .inl rfl
        · exact .inr (.inr ⟨v, hv, hvu, rfl⟩)

theorem mem_starts {hash : Nat} {ws : List (List Nat)} (h : Dictionary hash ws) {s : List Nat} :
    s ∈ starts hash ws ↔ s <:+ text hash ws ∧ s.head? = some 0 := by
  induction ws with
  | nil =>
    have := h.hash_pos
    simp only [starts, text, List.mem_singleton, List.suffix_cons_iff]
    constructor
    · rintro rfl; exact ⟨.inl rfl, rfl⟩
    · rintro ⟨rfl | rfl | h, h'⟩
      · rfl
      · simp at h'; omega
      · simp at h; subst h; simp at h'
  | cons w ws ih =>
    rw [starts, List.mem_cons, ih h.tail, text, List.suffix_cons_iff, suffix_append_iff]
    constructor
    · rintro (rfl | ⟨h₁, h₂⟩)
      · exact ⟨.inl rfl, rfl⟩
      · exact ⟨.inr (.inl h₁), h₂⟩
    · rintro ⟨rfl | h₁ | ⟨v, hv, hvw, rfl⟩, h₂⟩
      · exact .inl rfl
      · exact .inr ⟨h₁, h₂⟩
      · cases v with
        | nil => exact absurd rfl hv
        | cons x v =>
          have := (h.letters w (.head _) x (hvw.subset (.head _))).1
          simp at h₂; omega

/-- Dấu `$` đứng ngay trước từ thứ `k` nằm ở hàng `k`; dấu `$` cuối cùng nằm ở hàng `m`. -/
theorem row_text {hash : Nat} {ws : List (List Nat)} (h : Dictionary hash ws) {k : Nat}
    (hk : k ≤ ws.length) : row (text hash ws) k = text hash (ws.drop k) := by
  have split : table (text hash ws) =
      starts hash ws ++ (table (text hash ws)).filter (0 < ·.headD 0) := by
    refine SetOps.sorted_ext Less.irrefl Less.trans (sorted_table _) ?_ fun s => ?_
    · refine List.pairwise_append.mpr
        ⟨sorted_starts h, (sorted_table _).filter _, fun s hs t ht => ?_⟩
      have hs := ((mem_starts h).mp hs).2
      have ht := (List.mem_filter.mp ht).2
      cases s <;> cases t <;> simp at hs ht
      exact .inl (hs ▸ ht)
    · rw [List.mem_append, mem_starts h, List.mem_filter, mem_table]
      cases s with
      | nil => simp
      | cons x s =>
        simp only [ne_eq, reduceCtorEq, not_false_eq_true, true_and, List.head?_cons,
          Option.some.injEq, List.headD_cons, decide_eq_true_eq]
        have : x = 0 ∨ 0 < x := by omega
        constructor
        · intro h; exact this.imp (⟨h, ·⟩) (⟨h, ·⟩)
        · rintro (h | h) <;> exact h.1
  rw [row, split, List.getD_eq_getElem?_getD,
    List.getElem?_append_left (by rw [length_starts]; omega), getElem?_starts hk, Option.getD_some]

/-! ## Tìm từ khớp mẫu -/

section

variable {hash : Nat} {ws : List (List Nat)}

/-- Các chữ được phép có trong một mảnh của mẫu, tức là khác `$` và `#`. -/
def Plain (hash : Nat) (piece : List Nat) : Prop := ∀ x ∈ piece, 0 < x ∧ x < hash

theorem hash_suffix (hash : Nat) : ∀ ws, [hash] <:+ text hash ws
  | [] => List.suffix_cons ..
  | _ :: ws => (hash_suffix hash ws).trans ((List.suffix_append ..).trans (List.suffix_cons ..))

/-- Ký hiệu cuối của văn bản là `#`. -/
theorem not_last {c : Nat} (hc : c ≠ hash) : ¬ [c] <:+ text hash ws := by
  intro h
  have := List.suffix_of_suffix_length_le h (hash_suffix hash ws) (Nat.le_refl 1)
  have := this.eq_of_length rfl
  simp at this; exact hc this

theorem Plain.not_last {piece : List Nat} (h : Plain hash piece) :
    ∀ c ∈ piece, ¬ [c] <:+ text hash ws :=
  fun c hc => FMIndex.not_last (Nat.ne_of_lt (h c hc).2)

theorem text_ne_nil (hash : Nat) (ws : List (List Nat)) : text hash ws ≠ [] := by
  cases ws <;> nofun

/-- Hàng không mở đầu bằng `#` thì không phải hàng cuối. -/
theorem lt_last {i : Nat} (hi : i < (text hash ws).length)
    (h : (row (text hash ws) i).headD 0 < hash) : i < (text hash ws).length - 1 := by
  obtain ⟨l, hl, hrow⟩ := exists_row (mem_table.mpr ⟨by nofun, hash_suffix hash ws⟩)
  refine Nat.lt_of_le_of_ne (Nat.le_sub_one_of_lt hi) fun e => ?_
  rcases Nat.lt_or_ge l i with hli | hli
  · have := row_less hli hi
    rw [hrow] at this
    cases hs : row (text hash ws) i with
    | nil => rw [hs] at this; exact this.elim
    | cons y s =>
      rw [hs] at this h
      simp at h
      rcases this with h' | ⟨h', _⟩ <;> omega
  · obtain rfl : l = i := by omega
    rw [hrow] at h; simp at h

theorem prefix_of_append {p w r : List Nat} (hp : 0 ∉ p) (h : p <+: w ++ 0 :: r) : p <+: w := by
  induction p generalizing w with
  | nil => exact List.nil_prefix
  | cons x p ih =>
    cases w with
    | nil =>
      have := (List.cons_prefix_cons.mp h).1
      exact absurd (this ▸ .head _) hp
    | cons y w =>
      have ⟨hxy, h⟩ := List.cons_prefix_cons.mp h
      exact List.cons_prefix_cons.mpr ⟨hxy, ih (fun h => hp (.tail _ h)) h⟩

theorem suffix_of_append {t p w : List Nat} (ht : 0 ∉ t) (h : t <:+ p ++ 0 :: w) : t <:+ w := by
  rcases suffix_append_iff.mp h with h | ⟨v, _, _, rfl⟩
  · rcases List.suffix_cons_iff.mp h with rfl | h
    · exact absurd (.head _) ht
    · exact h
  · exact absurd (by simp) ht

theorem Plain.zero_not_mem {piece : List Nat} (h : Plain hash piece) : 0 ∉ piece :=
  fun h0 => Nat.lt_irrefl 0 (h 0 h0).1

theorem text_drop {k : Nat} (hk : k < ws.length) :
    text hash (ws.drop k) = 0 :: (ws[k] ++ text hash (ws.drop (k + 1))) := by
  rw [List.drop_eq_getElem_cons hk, text]

theorem text_drop_suffix (h : Dictionary hash ws) {k : Nat} (hk : k ≤ ws.length) :
    text hash (ws.drop k) <:+ text hash ws :=
  ((mem_starts h).mp (List.mem_iff_getElem?.mpr ⟨k, getElem?_starts hk⟩)).1

theorem length_text_gt (h : Dictionary hash ws) : ws.length + 1 < (text hash ws).length := by
  induction ws with
  | nil => simp [text]
  | cons w ws ih => have := ih h.tail; simp only [text, List.length_cons, List.length_append]; omega

/-- Hàng mở đầu bằng `$` là hàng 0, 1, …, m. -/
theorem le_of_zero_row (h : Dictionary hash ws) {k : Nat} (hk : k < (text hash ws).length)
    (h0 : (row (text hash ws) k).head? = some 0) : k ≤ ws.length := by
  have := (mem_starts h).mpr ⟨(mem_table.mp (row_mem hk)).2, h0⟩
  obtain ⟨l, hl⟩ := List.mem_iff_getElem?.mp this
  have hlt := (List.getElem?_eq_some_iff.mp hl).1
  rw [length_starts] at hlt
  rw [getElem?_starts (by omega), Option.some.injEq, ← row_text h (by omega)] at hl
  have := row_inj (by have := length_text_gt h; omega) hk hl
  omega

theorem extend_le {X : List Nat} {c i : Nat} (hc : ¬ [c] <:+ X) : extend X c i ≤ X.length := by
  have hlen := congrArg List.length (table_split hc)
  rw [length_table, List.length_append, List.length_append, List.length_map] at hlen
  have := List.countP_le_length (p := (· < i)) (l := places X c)
  unfold extend start; omega

theorem search_le {X piece : List Nat} (hpiece : ∀ c ∈ piece, ¬ [c] <:+ X) {a b : Nat}
    (hb : b ≤ X.length) : (search X piece (a, b)).2 ≤ X.length := by
  cases piece with
  | nil => exact hb
  | cons c piece => exact extend_le (hpiece c (.head _))

/-- Số thứ tự của các từ bắt đầu bằng `head`, dưới dạng một khoảng. Đó cũng là các hàng bắt đầu bằng
`$ head`. -/
def starting (X : List Nat) (m : Nat) (head : List Nat) : Nat × Nat :=
  if head = [] then (0, m) else search X (0 :: head) (0, X.length - 1)

theorem starting_correct (h : Dictionary hash ws) {head : List Nat} (hhead : Plain hash head)
    (k : Nat) :
    (starting (text hash ws) ws.length head).1 ≤ k ∧
        k < (starting (text hash ws) ws.length head).2 ↔
      ∃ hk : k < ws.length, head <+: ws[k] := by
  unfold starting
  split
  · next e => subst e; simp
  · next hne =>
    have hlast : ∀ c ∈ 0 :: head, ¬ [c] <:+ text hash ws := by
      intro c hc
      rcases List.mem_cons.mp hc with rfl | hc
      · exact not_last (Nat.ne_of_lt h.hash_pos)
      · exact hhead.not_last c hc
    have hn := length_text_gt h
    constructor
    · intro hk
      have hkn : k < (text hash ws).length :=
        Nat.lt_of_lt_of_le hk.2 (search_le hlast (Nat.sub_le ..))
      obtain ⟨i, hi, _, _, hrow⟩ := (search_correct hlast hkn).mp hk
      have hkm := le_of_zero_row h hkn (by rw [hrow]; rfl)
      rw [row_text h hkm] at hrow
      rcases Nat.lt_or_eq_of_le hkm with hkm | rfl
      · refine ⟨hkm, ?_⟩
        rw [text_drop hkm, List.cons_append, List.cons.injEq] at hrow
        obtain ⟨r, hr⟩ := text_eq_cons hash (ws.drop (k + 1))
        refine prefix_of_append (r := r) hhead.zero_not_mem ?_
        rw [← hr, hrow.2]; exact List.prefix_append ..
      · -- Dấu `$` cuối cùng đứng trước `#`, không đứng trước từ nào.
        rw [List.drop_length, text] at hrow
        cases head with
        | nil => exact absurd rfl hne
        | cons x head =>
          have := (hhead x (.head _)).2
          simp at hrow; omega
    · rintro ⟨hkm, u, hu⟩
      have hkn : k < (text hash ws).length := by omega
      refine (search_correct hlast hkn).mpr ?_
      have hrow : row (text hash ws) k = 0 :: head ++ (u ++ text hash (ws.drop (k + 1))) := by
        rw [row_text h (Nat.le_of_lt hkm), text_drop hkm, ← hu]; simp
      have hsuffix : u ++ text hash (ws.drop (k + 1)) <:+ text hash ws :=
        (List.suffix_append ..).trans (hrow ▸ (mem_table.mp (row_mem hkn)).2)
      obtain ⟨i, hi, hrowi⟩ := exists_row (mem_table.mpr ⟨by simp [text_ne_nil], hsuffix⟩)
      refine ⟨i, hi, Nat.zero_le _, lt_last hi ?_, by rw [hrow, hrowi]⟩
      rw [hrowi]
      cases u with
      | nil => obtain ⟨r, hr⟩ := text_eq_cons hash (ws.drop (k + 1)); simpa [hr] using h.hash_pos
      | cons x u => simpa using (h.letters _ (List.getElem_mem hkm) x (hu ▸ by simp)).2

/-- Các hàng ứng với mẫu `head*tail`: dấu `$` đứng sau từ thứ `k` là dấu `$` đứng trước từ kế tiếp,
ở hàng `k + 1`, nên dịch khoảng thêm một rồi tìm lùi `tail`. -/
def ending (X : List Nat) (m : Nat) (head tail : List Nat) : Nat × Nat :=
  let (first, last) := starting X m head
  search X tail (first + 1, last + 1)

theorem ending_correct (h : Dictionary hash ws) {head tail : List Nat} (hhead : Plain hash head)
    (htail : Plain hash tail) {j : Nat} (hj : j < (text hash ws).length) :
    (ending (text hash ws) ws.length head tail).1 ≤ j ∧
        j < (ending (text hash ws) ws.length head tail).2 ↔
      ∃ k, ∃ hk : k < ws.length, (head <+: ws[k] ∧ tail <:+ ws[k]) ∧
        row (text hash ws) j = tail ++ row (text hash ws) (k + 1) := by
  have hn := length_text_gt h
  rw [ending, search_correct htail.not_last hj]
  constructor
  · rintro ⟨i, hi, ha, hb, hrow⟩
    obtain ⟨k, rfl⟩ : ∃ k, i = k + 1 := ⟨i - 1, by omega⟩
    obtain ⟨hk, hprefix⟩ := (starting_correct h hhead k).mp ⟨by omega, by omega⟩
    refine ⟨k, hk, ⟨hprefix, ?_⟩, hrow⟩
    have h₁ := (mem_table.mp (row_mem hj)).2
    rw [hrow, row_text h hk] at h₁
    have h₂ := text_drop_suffix h (Nat.le_of_lt hk)
    rw [text_drop hk] at h₂
    obtain ⟨p, hp⟩ := h₂
    obtain ⟨q, hq⟩ := h₁
    have : q ++ tail = p ++ 0 :: ws[k] := by
      refine List.append_cancel_right (bs := text hash (ws.drop (k + 1))) ?_
      rw [List.append_assoc, hq, ← hp]; simp
    exact suffix_of_append htail.zero_not_mem ⟨q, this⟩
  · rintro ⟨k, hk, ⟨hprefix, _⟩, hrow⟩
    have := (starting_correct h hhead k).mpr ⟨hk, hprefix⟩
    exact ⟨k + 1, by omega, by omega, by omega, hrow⟩

/-- Mỗi từ khớp phần đuôi ứng với một hàng. -/
theorem exists_ending_row (h : Dictionary hash ws) {k : Nat} (hk : k < ws.length) {tail : List Nat}
    (htail : tail <:+ ws[k]) :
    ∃ j < (text hash ws).length, row (text hash ws) j = tail ++ row (text hash ws) (k + 1) := by
  refine exists_row (mem_table.mpr ⟨?_, ?_⟩)
  · rw [row_text h hk]; simp [text_ne_nil]
  · obtain ⟨u, hu⟩ := htail
    refine List.IsSuffix.trans ⟨0 :: u, ?_⟩ (text_drop_suffix h (Nat.le_of_lt hk))
    rw [row_text h hk, text_drop hk, ← hu]; simp

/-! ## Từ hàng trở lại từ -/

/-- Từ chứa chữ đầu của hậu tố ở hàng `j`, như `_owners` trong mã Python: phần tử thứ `j - C_c` của
A_c là hàng của hậu tố còn lại khi bỏ chữ đầu `c`; bỏ dần tới khi gặp dấu `$` đứng sau từ. `fuel`
chỉ để Lean thấy hàm phải dừng. -/
def owner (X : List Nat) : Nat → Nat → Nat
  | 0, j => j - 1
  | fuel + 1, j =>
    let c := (row X j).headD 0
    if c = 0 then j - 1 else owner X fuel ((places X c).getD (j - start X c) 0)

theorem getD_places {X : List Nat} {c i j : Nat} (hc : ¬ [c] <:+ X) (hi : i < X.length)
    (hj : j < X.length) (h : row X j = c :: row X i) : (places X c).getD (j - start X c) 0 = i := by
  have hmem : i ∈ places X c := mem_places.mpr ⟨hi, h ▸ (mem_table.mp (row_mem hj)).2⟩
  obtain ⟨k, hk, rfl⟩ := List.getElem_of_mem hmem
  have ⟨hlt, hrow⟩ := row_start_add hc hk
  obtain rfl := row_inj hj hlt (h.trans hrow.symm)
  rw [Nat.add_sub_cancel_left, List.getD_eq_getElem?_getD, List.getElem?_eq_getElem hk,
    Option.getD_some]

theorem owner_correct (h : Dictionary hash ws) {k : Nat} (hk : k < ws.length) {u : List Nat}
    (hu : Plain hash u) {fuel j : Nat} (hfuel : u.length ≤ fuel) (hj : j < (text hash ws).length)
    (hrow : row (text hash ws) j = u ++ row (text hash ws) (k + 1)) :
    owner (text hash ws) fuel j = k := by
  have hn := length_text_gt h
  induction u generalizing j fuel with
  | nil =>
    obtain rfl := row_inj hj (by omega) hrow
    obtain ⟨r, hr⟩ := text_eq_cons hash (ws.drop (k + 1))
    cases fuel with
    | zero => rfl
    | succ fuel => rw [owner, row_text h hk, hr]; rfl
  | cons c u ih =>
    cases fuel with
    | zero => simp at hfuel
    | succ fuel =>
      have hc := hu c (.head _)
      have hsuffix : u ++ row (text hash ws) (k + 1) <:+ text hash ws :=
        (List.suffix_cons ..).trans (hrow ▸ (mem_table.mp (row_mem hj)).2)
      have hne : u ++ row (text hash ws) (k + 1) ≠ [] := by
        rw [row_text h hk]; simp [text_ne_nil]
      obtain ⟨i, hi, hrowi⟩ := exists_row (mem_table.mpr ⟨hne, hsuffix⟩)
      have hrow' : row (text hash ws) j = c :: row (text hash ws) i := by rw [hrow, hrowi]; rfl
      rw [owner, hrow', List.headD_cons, if_neg (by omega : ¬ c = 0),
        getD_places (not_last (Nat.ne_of_lt hc.2)) hi hj hrow']
      exact ih (fun x hx => hu x (.tail _ hx)) (by simpa using hfuel) hi hrowi

/-- Liệt kê từ ứng với từng hàng của một khoảng. -/
def owners (X : List Nat) (rows : Nat × Nat) : List Nat :=
  (List.range' rows.1 (rows.2 - rows.1)).map (owner X X.length)

theorem mem_owners {X : List Nat} {rows : Nat × Nat} {k : Nat} :
    k ∈ owners X rows ↔ ∃ j, (rows.1 ≤ j ∧ j < rows.2) ∧ owner X X.length j = k := by
  simp only [owners, List.mem_map, List.mem_range'_1]
  exact exists_congr fun j => and_congr_left fun _ => by omega

theorem plain_word (h : Dictionary hash ws) {k : Nat} (hk : k < ws.length) : Plain hash ws[k] :=
  h.letters _ (List.getElem_mem hk)

theorem lt_of_ending (h : Dictionary hash ws) {head tail : List Nat} (hhead : Plain hash head)
    (htail : Plain hash tail) {j : Nat} (hj : (ending (text hash ws) ws.length head tail).1 ≤ j ∧
      j < (ending (text hash ws) ws.length head tail).2) : j < (text hash ws).length := by
  cases tail with
  | nil =>
    have hn := length_text_gt h
    simp only [ending, search] at hj
    obtain ⟨hk, _⟩ := (starting_correct h hhead (j - 1)).mp (by omega)
    omega
  | cons c tail => exact Nat.lt_of_lt_of_le hj.2 (extend_le (htail.not_last c (.head _)))

theorem length_le_of_row {X u v : List Nat} {j : Nat} (hj : j < X.length) (h : row X j = u ++ v) :
    u.length ≤ X.length := by
  have := (h ▸ (mem_table.mp (row_mem hj)).2).length_le
  rw [List.length_append] at this; omega

/-- (Phần mở rộng) Trên một từ điển đã xếp, mẫu `head*tail` cho đúng những từ bắt đầu bằng `head` và
kết thúc bằng `tail`. -/
theorem mem_ending (h : Dictionary hash ws) {head tail : List Nat} (hhead : Plain hash head)
    (htail : Plain hash tail) (k : Nat) :
    k ∈ owners (text hash ws) (ending (text hash ws) ws.length head tail) ↔
      ∃ hk : k < ws.length, head <+: ws[k] ∧ tail <:+ ws[k] := by
  rw [mem_owners]
  constructor
  · rintro ⟨j, hj, rfl⟩
    have hjn := lt_of_ending h hhead htail hj
    obtain ⟨k, hk, hmatch, hrow⟩ := (ending_correct h hhead htail hjn).mp hj
    rw [owner_correct h hk htail (length_le_of_row hjn hrow) hjn hrow]
    exact ⟨hk, hmatch⟩
  · rintro ⟨hk, hmatch⟩
    obtain ⟨j, hj, hrow⟩ := exists_ending_row h hk hmatch.2
    exact ⟨j, (ending_correct h hhead htail hj).mpr ⟨k, hk, hmatch, hrow⟩,
      owner_correct h hk htail (length_le_of_row hj hrow) hj hrow⟩

/-- Mỗi từ khớp mẫu chỉ được kể một lần, nên độ dài khoảng hàng là số từ khớp mẫu. -/
theorem nodup_ending (h : Dictionary hash ws) {head tail : List Nat} (hhead : Plain hash head)
    (htail : Plain hash tail) :
    (owners (text hash ws) (ending (text hash ws) ws.length head tail)).Pairwise (· ≠ ·) := by
  refine List.pairwise_map.mpr ((List.pairwise_lt_range' ..).imp_of_mem fun {i j} hi hj hij e => ?_)
  have inside {a b j : Nat} (hj : j ∈ List.range' a (b - a)) : a ≤ j ∧ j < b := by
    have := List.mem_range'_1.mp hj; omega
  have hi := inside hi
  have hj := inside hj
  have hin := lt_of_ending h hhead htail hi
  have hjn := lt_of_ending h hhead htail hj
  obtain ⟨k, hk, _, hrow⟩ := (ending_correct h hhead htail hin).mp hi
  obtain ⟨l, hl, _, hrow'⟩ := (ending_correct h hhead htail hjn).mp hj
  rw [owner_correct h hk htail (length_le_of_row hin hrow) hin hrow,
    owner_correct h hl htail (length_le_of_row hjn hrow') hjn hrow'] at e
  subst e
  exact absurd (row_inj hin hjn (hrow.trans hrow'.symm)) (Nat.ne_of_lt hij)

/-! ## Mảnh ở giữa mẫu -/

/-- Hậu tố mở đầu bằng một chữ thì gồm phần cuối của một từ rồi tới văn bản của các từ đứng sau. -/
theorem letter_suffix {s : List Nat} (hs : s <:+ text hash ws) (h0 : 0 < s.headD 0)
    (hlast : s.headD 0 < hash) :
    ∃ k, ∃ hk : k < ws.length, ∃ u, u <:+ ws[k] ∧ s = u ++ text hash (ws.drop (k + 1)) := by
  induction ws with
  | nil =>
    rcases List.suffix_cons_iff.mp hs with rfl | hs
    · simp at h0
    · rcases List.suffix_cons_iff.mp hs with rfl | hs
      · simp at hlast
      · rw [List.suffix_nil.mp hs] at h0; simp at h0
  | cons w ws ih =>
    rcases List.suffix_cons_iff.mp hs with rfl | hs
    · simp at h0
    · rcases suffix_append_iff.mp hs with hs | ⟨u, _, hu, rfl⟩
      · obtain ⟨k, hk, u, hu, h⟩ := ih hs
        exact ⟨k + 1, Nat.succ_lt_succ hk, u, by simpa using hu, by simpa using h⟩
      · exact ⟨0, Nat.succ_pos _, u, hu, rfl⟩

/-- Các hàng bắt đầu bằng `piece`. -/
def containing (X : List Nat) (piece : List Nat) : Nat × Nat := search X piece (0, X.length - 1)

/-- Một mảnh ở giữa mẫu cho đúng những từ có chứa mảnh ấy. -/
theorem mem_containing (h : Dictionary hash ws) {piece : List Nat} (hne : piece ≠ [])
    (hpiece : Plain hash piece) (k : Nat) :
    k ∈ owners (text hash ws) (containing (text hash ws) piece) ↔
      ∃ hk : k < ws.length, piece <:+: ws[k] := by
  rw [mem_owners]
  obtain ⟨c, rest, rfl⟩ := List.exists_cons_of_ne_nil hne
  constructor
  · rintro ⟨j, hj, rfl⟩
    have hjn := Nat.lt_of_lt_of_le hj.2 (extend_le (hpiece.not_last c (.head _)))
    obtain ⟨i, hi, _, _, hrow⟩ := (search_correct hpiece.not_last hjn).mp hj
    have hc := hpiece c (.head _)
    obtain ⟨k, hk, u, hu, hsplit⟩ := letter_suffix (mem_table.mp (row_mem hjn)).2
      (by rw [hrow]; exact hc.1) (by rw [hrow]; exact hc.2)
    rw [← row_text h hk] at hsplit
    have hplain : Plain hash u := fun x hx => plain_word h hk x (hu.subset hx)
    rw [owner_correct h hk hplain (length_le_of_row hjn hsplit) hjn hsplit]
    obtain ⟨r, hr⟩ := text_eq_cons hash (ws.drop (k + 1))
    have : c :: rest <+: u := by
      refine prefix_of_append (r := r) hpiece.zero_not_mem ?_
      rw [← hr, ← row_text h hk, ← hsplit, hrow]; exact List.prefix_append ..
    exact ⟨hk, this.isInfix.trans hu.isInfix⟩
  · rintro ⟨hk, s, t, hst⟩
    have hsplit : text hash (ws.drop k) =
        0 :: s ++ (c :: rest ++ (t ++ text hash (ws.drop (k + 1)))) := by
      rw [text_drop hk, ← hst]; simp
    have hsuffix := List.IsSuffix.trans ⟨_, hsplit.symm⟩ (text_drop_suffix h (Nat.le_of_lt hk))
    obtain ⟨j, hj, hrow⟩ := exists_row (mem_table.mpr ⟨by nofun, hsuffix⟩)
    obtain ⟨i, hi, hrowi⟩ := exists_row
      (mem_table.mpr ⟨by simp [text_ne_nil], (List.suffix_append ..).trans hsuffix⟩)
    refine ⟨j, (search_correct hpiece.not_last hj).mpr
      ⟨i, hi, Nat.zero_le _, lt_last hi ?_, by rw [hrow, hrowi]⟩, ?_⟩
    · rw [hrowi]
      cases t with
      | nil => obtain ⟨r, hr⟩ := text_eq_cons hash (ws.drop (k + 1)); simpa [hr] using h.hash_pos
      | cons x t => simpa using (plain_word h hk x (hst ▸ by simp)).2
    · have hplain : Plain hash (c :: rest ++ t) := fun x hx => plain_word h hk x (hst ▸ by
        rcases List.mem_append.mp hx with hx | hx <;> simp only [List.mem_append] <;> simp [hx])
      have hrow' : row (text hash ws) j = c :: rest ++ t ++ row (text hash ws) (k + 1) := by
        rw [hrow, row_text h hk, List.append_assoc]
      exact owner_correct h hk hplain (length_le_of_row hj hrow') hj hrow'

end

/-! ## Lọc lại bằng cách khớp tham lam -/

/-- Phần còn lại của `s` sau chỗ xuất hiện sớm nhất của `piece`, như `word.find(piece, at, end)`
trong mã Python. -/
def after (piece : List Nat) : List Nat → Option (List Nat)
  | [] => if piece = [] then some [] else none
  | x :: s => if piece <+: x :: s then some ((x :: s).drop piece.length) else after piece s

/-- Các mảnh ở giữa mẫu có khớp `s` không: mảnh nào cũng lấy chỗ sớm nhất nằm sau mảnh trước nó. -/
def fits : List (List Nat) → List Nat → Bool
  | [], _ => true
  | piece :: pieces, s => match after piece s with
    | none => false
    | some rest => fits pieces rest

/-- Định nghĩa: `s` chứa lần lượt các mảnh, không chồng lên nhau, giữa chúng là những dãy chữ tùy
ý. -/
def Contains : List (List Nat) → List Nat → Prop
  | [], _ => True
  | piece :: pieces, s => ∃ gap rest, s = gap ++ (piece ++ rest) ∧ Contains pieces rest

/-- Phần còn lại càng dài thì càng dễ khớp tiếp. -/
theorem Contains.of_suffix {pieces : List (List Nat)} {r s : List Nat} (h : Contains pieces r)
    (hrs : r <:+ s) : Contains pieces s := by
  cases pieces with
  | nil => trivial
  | cons piece pieces =>
    obtain ⟨gap, rest, rfl, h⟩ := h
    obtain ⟨t, rfl⟩ := hrs
    exact ⟨t ++ gap, rest, by simp, h⟩

/-- `after` trả về một chỗ khớp thật, và để lại phần còn lại dài nhất. -/
theorem after_eq_some {piece s rest : List Nat} (h : after piece s = some rest) :
    ∃ gap, s = gap ++ (piece ++ rest) := by
  induction s with
  | nil =>
    rw [after] at h; split at h
    · next e => cases h; exact ⟨[], by simp [e]⟩
    · cases h
  | cons x s ih =>
    rw [after] at h; split at h
    · next hp =>
      cases h
      obtain ⟨t, ht⟩ := hp
      exact ⟨[], by rw [← ht, List.drop_left]; rfl⟩
    · obtain ⟨gap, rfl⟩ := ih h
      exact ⟨x :: gap, rfl⟩

theorem after_longest {piece s gap rest : List Nat} (h : s = gap ++ (piece ++ rest)) :
    ∃ r, after piece s = some r ∧ rest <:+ r := by
  induction s generalizing gap with
  | nil =>
    have := h.symm
    simp only [List.append_eq_nil] at this
    exact ⟨[], by simp [after, this.2.1], by simp [this.2.2]⟩
  | cons x s ih =>
    rw [after]
    split
    · next hp =>
      refine ⟨_, rfl, ?_⟩
      have hr : rest <:+ x :: s := h ▸ (List.suffix_append ..).trans (List.suffix_append ..)
      have hlen := congrArg List.length h
      refine List.suffix_of_suffix_length_le hr (List.drop_suffix ..) ?_
      simp only [List.length_append, List.length_drop] at hlen ⊢; omega
    · next hp =>
      cases gap with
      | nil => exact absurd ⟨rest, h.symm⟩ hp
      | cons y gap => exact ih (by simpa using (List.cons.inj h).2)

/-- (Bổ đề 8.3) Khớp tham lam cho đúng câu trả lời của định nghĩa. -/
theorem fits_iff (pieces : List (List Nat)) (s : List Nat) :
    fits pieces s = true ↔ Contains pieces s := by
  induction pieces generalizing s with
  | nil => simp [fits, Contains]
  | cons piece pieces ih =>
    rw [fits]
    constructor
    · intro h
      split at h
      · cases h
      · next rest hrest =>
        obtain ⟨gap, hs⟩ := after_eq_some hrest
        exact ⟨gap, rest, hs, (ih rest).mp h⟩
    · rintro ⟨gap, rest, hs, h⟩
      obtain ⟨r, hr, hrest⟩ := after_longest hs
      rw [hr]
      exact (ih r).mpr (h.of_suffix hrest)

/-- Từ `w` khớp mẫu `head * p₁ * … * p_r * tail`. -/
def Matches (head : List Nat) (inner : List (List Nat)) (tail w : List Nat) : Prop :=
  ∃ middle, w = head ++ (middle ++ tail) ∧ Contains inner middle

/-- Phép thử của chương trình, hàm `matches` trong mã Python: bỏ phần đầu và phần đuôi rồi khớp tham
lam ở giữa. -/
def test (head : List Nat) (inner : List (List Nat)) (tail w : List Nat) : Bool :=
  decide (head.length + tail.length ≤ w.length) && (decide (head <+: w) && decide (tail <:+ w)) &&
    fits inner ((w.drop head.length).take (w.length - tail.length - head.length))

theorem test_iff (head : List Nat) (inner : List (List Nat)) (tail w : List Nat) :
    test head inner tail w = true ↔ Matches head inner tail w := by
  simp only [test, Bool.and_eq_true, decide_eq_true_eq, fits_iff]
  constructor
  · rintro ⟨⟨hlen, ⟨u, rfl⟩, v, hv⟩, h⟩
    refine ⟨_, ?_, h⟩
    have hu : tail <:+ u := by
      refine List.suffix_of_suffix_length_le ⟨v, hv⟩ (List.suffix_append ..) ?_
      rw [List.length_append] at hlen; omega
    obtain ⟨m, rfl⟩ := hu
    have hm : (head ++ (m ++ tail)).length - tail.length - head.length = m.length := by
      simp only [List.length_append]; omega
    rw [List.drop_left, hm, List.take_left]
  · rintro ⟨m, rfl, h⟩
    refine ⟨⟨by simp only [List.length_append]; omega, List.prefix_append .., ?_⟩, ?_⟩
    · exact (List.suffix_append ..).trans (List.suffix_append ..)
    · have hm : (head ++ (m ++ tail)).length - tail.length - head.length = m.length := by
        simp only [List.length_append]; omega
      rw [List.drop_left, hm, List.take_left]; exact h

/-- Từ khớp mẫu thì chứa mọi mảnh của mẫu. -/
theorem Contains.infix {pieces : List (List Nat)} {s : List Nat} (h : Contains pieces s) :
    ∀ piece ∈ pieces, piece <:+: s := by
  induction pieces generalizing s with
  | nil => exact fun _ hp => absurd hp (List.not_mem_nil _)
  | cons p pieces ih =>
    obtain ⟨gap, rest, rfl, h⟩ := h
    intro piece hp
    rcases List.mem_cons.mp hp with rfl | hp
    · exact ⟨gap, rest, by simp⟩
    · exact (ih h piece hp).trans ((List.suffix_append ..).trans (List.suffix_append ..)).isInfix

theorem Matches.parts {head tail w : List Nat} {inner : List (List Nat)}
    (h : Matches head inner tail w) :
    head <+: w ∧ tail <:+ w ∧ ∀ piece ∈ inner, piece <:+: w := by
  obtain ⟨middle, rfl, h⟩ := h
  refine ⟨List.prefix_append .., (List.suffix_append ..).trans (List.suffix_append ..), ?_⟩
  exact fun piece hp => (h.infix piece hp).trans
    ((List.prefix_append ..).isInfix.trans (List.suffix_append ..).isInfix)

/-! ## Cả phép tìm -/

section

variable {hash : Nat} {ws : List (List Nat)}

/-- Mỗi mảnh của mẫu cho một nhóm từ, như trong hàm `candidates` của mã Python: nhóm theo phần đầu,
nhóm theo phần đầu và phần đuôi, và một nhóm cho mỗi mảnh khác rỗng ở giữa. -/
def groups (X : List Nat) (m : Nat) (head : List Nat) (inner : List (List Nat)) (tail : List Nat) :
    List (List Nat) :=
  let (first, last) := starting X m head
  List.range' first (last - first) :: owners X (ending X m head tail) ::
    (inner.filter (· ≠ [])).map fun piece => owners X (containing X piece)

/-- Nhóm nào cũng có đủ mọi từ khớp mẫu, và chỉ gồm số thứ tự của những từ có thật. -/
theorem groups_correct (h : Dictionary hash ws) {head tail : List Nat} {inner : List (List Nat)}
    (hhead : Plain hash head) (hinner : ∀ piece ∈ inner, Plain hash piece) (htail : Plain hash tail)
    {group : List Nat} (hgroup : group ∈ groups (text hash ws) ws.length head inner tail)
    (k : Nat) :
    (k ∈ group → k < ws.length) ∧
      ∀ hk : k < ws.length, Matches head inner tail ws[k] → k ∈ group := by
  simp only [groups, List.mem_cons, List.mem_map, List.mem_filter, decide_eq_true_eq] at hgroup
  rcases hgroup with rfl | rfl | ⟨piece, ⟨hp, hne⟩, rfl⟩
  · have hs := starting_correct h hhead k
    rw [List.mem_range'_1]
    refine ⟨fun hk => (hs.mp (by omega)).1, fun hk hm => ?_⟩
    have := hs.mpr ⟨hk, hm.parts.1⟩
    omega
  · have he := mem_ending h hhead htail k
    exact ⟨fun hk => (he.mp hk).1, fun hk hm => he.mpr ⟨hk, hm.parts.1, hm.parts.2.1⟩⟩
  · have hc := mem_containing h hne (hinner piece hp) k
    exact ⟨fun hk => (hc.mp hk).1, fun hk hm => hc.mpr ⟨hk, hm.parts.2.2 piece hp⟩⟩

/-- Nhóm có ít từ nhất. -/
def shortest : List (List Nat) → List Nat
  | [] => []
  | group :: rest =>
    if rest = [] ∨ group.length ≤ (shortest rest).length then group else shortest rest

theorem shortest_mem {l : List (List Nat)} (h : l ≠ []) : shortest l ∈ l := by
  induction l with
  | nil => exact absurd rfl h
  | cons group rest ih =>
    rw [shortest]; split
    · exact .head _
    · next hr => exact .tail _ (ih fun e => hr (.inl e))

/-- Cả phép tìm: chọn nhóm ít từ nhất rồi thử lại từng từ trong nhóm. -/
def find (hash : Nat) (ws : List (List Nat)) (head : List Nat) (inner : List (List Nat))
    (tail : List Nat) : List Nat :=
  (shortest (groups (text hash ws) ws.length head inner tail)).filter fun k =>
    test head inner tail (ws.getD k [])

/-- (Phần mở rộng, định lý chính) Trên một từ điển đã xếp, phép tìm trả về đúng số thứ tự của những
từ khớp mẫu `head * p₁ * … * p_r * tail`, không sót và không thừa từ nào. -/
theorem mem_find (h : Dictionary hash ws) {head tail : List Nat} {inner : List (List Nat)}
    (hhead : Plain hash head) (hinner : ∀ piece ∈ inner, Plain hash piece) (htail : Plain hash tail)
    (k : Nat) :
    k ∈ find hash ws head inner tail ↔ ∃ hk : k < ws.length, Matches head inner tail ws[k] := by
  have hg := groups_correct h hhead hinner htail (shortest_mem (by simp [groups])) k
  have hget (hk : k < ws.length) : ws.getD k [] = ws[k] := by
    rw [List.getD_eq_getElem?_getD, List.getElem?_eq_getElem hk, Option.getD_some]
  rw [find, List.mem_filter, test_iff]
  constructor
  · rintro ⟨hk, hm⟩
    exact ⟨hg.1 hk, hget (hg.1 hk) ▸ hm⟩
  · rintro ⟨hk, hm⟩
    exact ⟨hg.2 hk hm, (hget hk).symm ▸ hm⟩

end

end FMIndex

end ViSearch
