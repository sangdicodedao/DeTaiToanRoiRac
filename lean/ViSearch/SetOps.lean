/-!
# T1: giao, hợp, hiệu của hai danh sách tăng ngặt

Tệp này viết lại bằng Lean ba vòng lặp trộn trong `visearch/core/setops.py`
(`intersect_merge`, `union_merge`, `difference_merge`) rồi chứng minh chúng đúng.

Cách làm cho cả ba phép toán giống nhau:

1. mô tả vòng lặp bằng một *hàm bước* trên trạng thái gồm phần chưa đọc của A, phần chưa đọc của B
   và phần đã ghi ra;
2. phát biểu *bất biến vòng lặp*, đúng như chú thích trong mã Python;
3. chứng minh bất biến đúng lúc bắt đầu, được giữ nguyên sau mỗi lần lặp, và khi vòng lặp dừng thì
   suy ra điều cần chứng minh;
4. chứng minh số lần lặp không vượt quá |A| + |B|. Trong mã Python mỗi lần lặp tốn thời gian hằng
   số, nên thời gian chạy là O(|A| + |B|).

Phần tử của các dãy là số nguyên (`Int`) chứ không chỉ là số tự nhiên: mảng của Python có kiểu
int32, và khi tìm cụm từ, phép giao nhận cả số âm vì địa chỉ đã bị trừ đi vị trí của âm tiết trong
cụm. Vòng lặp chỉ so sánh và chép phần tử, không cộng trừ trên chúng, nên không thể tràn số.

Hàm `intersect_gallop` (giao bằng tìm kiếm nhảy) trong cùng tệp Python nằm ở `Gallop.lean`.
-/

namespace ViSearch.SetOps

/-! ## Danh sách tăng ngặt -/

/-- (T1) Danh sách tăng ngặt: phần tử đứng trước luôn nhỏ hơn mọi phần tử đứng sau. Đây là điều
kiện trên đầu vào và cũng là điều phải bảo đảm ở đầu ra của ba phép toán. -/
def Increasing (l : List Int) : Prop := l.Pairwise (· < ·)

/-- (T1) Ghi thêm vào cuối một phần tử lớn hơn mọi phần tử đã có thì danh sách vẫn tăng ngặt. -/
theorem Increasing.concat {l : List Int} {x : Int} (hl : Increasing l) (hx : ∀ y ∈ l, y < x) :
    Increasing (l ++ [x]) :=
  List.pairwise_append.mpr ⟨hl, List.pairwise_singleton _ _, by simpa using hx⟩

/-- (T1) Khi đọc một dãy tăng ngặt tới `x`, mọi phần tử đã đọc nhỏ hơn `x` và mọi phần tử đứng sau
`x` lớn hơn `x`. -/
theorem Increasing.around {read rest : List Int} {x : Int} (h : Increasing (read ++ x :: rest)) :
    (∀ y ∈ read, y < x) ∧ (∀ y ∈ rest, x < y) := by
  obtain ⟨_, htail, hcross⟩ := List.pairwise_append.mp h
  exact ⟨fun y hy => hcross y hy x (.head _), (List.pairwise_cons.mp htail).1⟩

/-- Hai danh sách cùng xếp tăng theo một thứ tự ngặt và có cùng tập phần tử thì bằng nhau. -/
theorem sorted_ext {β : Type} {R : β → β → Prop} (irrefl : ∀ x, ¬ R x x)
    (trans : ∀ {x y z}, R x y → R y z → R x z) {l₁ l₂ : List β} (h₁ : l₁.Pairwise R)
    (h₂ : l₂.Pairwise R) (h : ∀ x, x ∈ l₁ ↔ x ∈ l₂) : l₁ = l₂ := by
  induction l₁ generalizing l₂ with
  | nil => exact (List.eq_nil_iff_forall_not_mem.mpr fun x hx => by simpa using (h x).mpr hx).symm
  | cons x xs ih =>
    cases l₂ with
    | nil => simpa using (h x).mp (.head _)
    | cons y ys =>
      have ⟨hx, hxs⟩ := List.pairwise_cons.mp h₁
      have ⟨hy, hys⟩ := List.pairwise_cons.mp h₂
      -- Hai phần tử đầu đều là phần tử nhỏ nhất nên bằng nhau.
      have hxy : x = y := by
        rcases List.mem_cons.mp ((h x).mp (.head _)) with e | hx'
        · exact e
        · rcases List.mem_cons.mp ((h y).mpr (.head _)) with e | hy'
          · exact e.symm
          · exact absurd (trans (hx y hy') (hy x hx')) (irrefl x)
      subst hxy
      refine congrArg (x :: ·) (ih hxs hys fun z => ⟨fun hz => ?_, fun hz => ?_⟩)
      · refine (List.mem_cons.mp ((h z).mp (.tail _ hz))).resolve_left ?_
        exact fun e => irrefl x (e ▸ hx z hz)
      · refine (List.mem_cons.mp ((h z).mpr (.tail _ hz))).resolve_left ?_
        exact fun e => irrefl x (e ▸ hy z hz)

/-- (T1) Danh sách tăng ngặt được xác định duy nhất bởi tập phần tử của nó. Vì vậy đặc tả "tăng
ngặt và có đúng các phần tử này" chỉ cho phép một kết quả duy nhất. -/
theorem Increasing.ext {l₁ l₂ : List Int} (h₁ : Increasing l₁) (h₂ : Increasing l₂)
    (h : ∀ x, x ∈ l₁ ↔ x ∈ l₂) : l₁ = l₂ :=
  sorted_ext Int.lt_irrefl Int.lt_trans h₁ h₂ h

/-- (T1) Để kiểm tra một tính chất trên `l ++ [x]`, chỉ cần kiểm tra trên `l` và tại `x`. -/
theorem forall_mem_concat {p : Int → Prop} {l : List Int} {x : Int} (hl : ∀ z ∈ l, p z) (hx : p x) :
    ∀ z ∈ l ++ [x], p z :=
  List.forall_mem_append.mpr ⟨hl, List.forall_mem_singleton.mpr hx⟩

/-- (T1) Nếu `x < y` và `y` nhỏ hơn mọi phần tử của `l` thì `x` nhỏ hơn mọi phần tử của `y :: l`. -/
theorem lt_of_mem_cons {x y : Int} {l : List Int} (hxy : x < y) (hl : ∀ z ∈ l, y < z) :
    ∀ z ∈ y :: l, x < z :=
  List.forall_mem_cons.mpr ⟨hxy, fun z hz => Int.lt_trans hxy (hl z hz)⟩

/-! ## Vòng lặp trộn nói chung -/

/-- (T1) Trạng thái của vòng lặp. Mã Python giữ ba chỉ số `i`, `j`, `k` và mảng `out`; ở đây ta giữ
luôn phần dữ liệu mà các chỉ số ấy trỏ tới. -/
structure State where
  /-- Phần chưa đọc của A, tức `a[i:]`. -/
  a : List Int
  /-- Phần chưa đọc của B, tức `b[j:]`. -/
  b : List Int
  /-- Phần đã ghi ra, tức `out[:k]`. -/
  out : List Int

/-- (T1) Trạng thái đầu, ứng với `i = j = k = 0`: chưa đọc gì và chưa ghi gì. -/
def init (A B : List Int) : State := ⟨A, B, []⟩

/-- (T1) Số phần tử chưa đọc của cả hai dãy. Đại lượng này giảm sau mỗi lần lặp, nên nó vừa cho thấy
vòng lặp phải dừng, vừa chặn được số lần lặp. -/
def State.size (s : State) : Nat := s.a.length + s.b.length

/-- (T1) Một vòng lặp `while` trên trạng thái, gồm hàm bước và chứng minh nó phải dừng. -/
structure Loop where
  /-- Hàm bước: `none` khi điều kiện lặp sai; `some s'` khi thân vòng lặp chạy một lần và chuyển
  trạng thái `s` thành `s'`. -/
  step : State → Option State
  /-- Mỗi lần lặp làm giảm số phần tử chưa đọc. -/
  decreases : ∀ {s s'}, step s = some s' → s'.size < s.size

/-- (T1) Chạy vòng lặp cho tới khi dừng; trả về trạng thái cuối và số lần lặp đã thực hiện. -/
def Loop.run (L : Loop) (s : State) : State × Nat :=
  match h : L.step s with
  | none => (s, 0)
  | some s' =>
    let r := L.run s'
    (r.1, r.2 + 1)
termination_by s.size
decreasing_by exact L.decreases h

/-- (T1) Khi điều kiện lặp sai, vòng lặp dừng ngay tại `s` sau 0 lần lặp. -/
theorem Loop.run_stop (L : Loop) {s : State} (h : L.step s = none) : L.run s = (s, 0) := by
  rw [Loop.run]; split <;> simp_all

/-- (T1) Khi điều kiện lặp đúng, vòng lặp thực hiện một lần lặp rồi chạy tiếp từ trạng thái mới. -/
theorem Loop.run_next (L : Loop) {s s' : State} (h : L.step s = some s') :
    L.run s = ((L.run s').1, (L.run s').2 + 1) := by
  rw [Loop.run]; split <;> simp_all

/-- (T1) Nguyên lý bất biến vòng lặp: nếu `Inv` đúng ở trạng thái xuất phát và mỗi lần lặp đều giữ
nguyên `Inv`, thì khi vòng lặp dừng, `Inv` vẫn đúng và điều kiện lặp đã sai. -/
theorem Loop.run_invariant (L : Loop) {Inv : State → Prop}
    (preserved : ∀ {s s'}, L.step s = some s' → Inv s → Inv s') (s : State) (start : Inv s) :
    Inv (L.run s).1 ∧ L.step (L.run s).1 = none := by
  induction s using Loop.run.induct L with
  | case1 s h => rw [L.run_stop h]; exact ⟨start, h⟩
  | case2 s s' h ih => rw [L.run_next h]; exact ih (preserved h start)

/-- (T1) Số lần lặp không vượt quá số phần tử chưa đọc lúc xuất phát, vì mỗi lần lặp làm con số đó
giảm ít nhất 1. -/
theorem Loop.run_count_le (L : Loop) (s : State) : (L.run s).2 ≤ s.size := by
  induction s using Loop.run.induct L with
  | case1 s h => rw [L.run_stop h]; exact Nat.zero_le _
  | case2 s s' h ih => rw [L.run_next h]; exact Nat.lt_of_le_of_lt ih (L.decreases h)

/-! ## Giao -/

/-- (T1) Một lần lặp của `intersect_merge`. Vòng lặp dừng khi một trong hai dãy đã đọc hết. -/
def intersectStep : State → Option State
  | ⟨x :: as, y :: bs, out⟩ =>
    if x = y then some ⟨as, bs, out ++ [x]⟩      -- a[i] == b[j]: ghi a[i], i += 1, j += 1
    else if x < y then some ⟨as, y :: bs, out⟩   -- a[i] < b[j]: i += 1
    else some ⟨x :: as, bs, out⟩                 -- còn lại: j += 1
  | _ => none

/-- (T1) Vòng lặp của `intersect_merge`, kèm chứng minh nó luôn dừng. -/
def intersectLoop : Loop where
  step := intersectStep
  decreases := by
    rintro ⟨_ | ⟨x, as⟩, _ | ⟨y, bs⟩, out⟩ s' h <;> simp only [intersectStep, reduceCtorEq] at h
    (repeat' split at h) <;> cases h <;> simp only [State.size, List.length_cons] <;> omega

/-- (T1) A giao B tính bằng vòng lặp trộn, ứng với hàm `intersect_merge` của Python. -/
def intersectMerge (A B : List Int) : List Int := (intersectLoop.run (init A B)).1.out

/-- (T1) Số lần lặp của `intersectMerge A B`. -/
def intersectSteps (A B : List Int) : Nat := (intersectLoop.run (init A B)).2

/-- (T1) Bất biến của `intersect_merge`. Gọi `readA = A[0..i)` và `readB = B[0..j)` là hai phần đã
đọc. Phần đã ghi ra tăng ngặt và bằng đúng `readA ∩ readB`; mọi phần tử đã đọc của dãy này nhỏ hơn
mọi phần tử chưa đọc của dãy kia. -/
def IntersectInv (A B : List Int) (s : State) : Prop :=
  ∃ readA readB : List Int,
    A = readA ++ s.a ∧ B = readB ++ s.b ∧
    Increasing s.out ∧
    (∀ x, x ∈ s.out ↔ x ∈ readA ∧ x ∈ readB) ∧
    (∀ x ∈ readA, ∀ y ∈ s.b, x < y) ∧
    (∀ y ∈ readB, ∀ x ∈ s.a, y < x)

/-- (T1) Bất biến của phép giao đúng lúc bắt đầu, khi chưa đọc và chưa ghi gì. -/
theorem intersectInv_init (A B : List Int) : IntersectInv A B (init A B) :=
  ⟨[], [], rfl, rfl, List.Pairwise.nil, by simp [init], by simp, by simp⟩

/-- (T1) Mỗi lần lặp của phép giao giữ nguyên bất biến. -/
theorem intersectInv_step {A B : List Int} (hA : Increasing A) (hB : Increasing B) {s s' : State}
    (hs : intersectStep s = some s') (h : IntersectInv A B s) : IntersectInv A B s' := by
  obtain ⟨_ | ⟨x, as⟩, _ | ⟨y, bs⟩, out⟩ := s <;> simp only [intersectStep, reduceCtorEq] at hs
  obtain ⟨readA, readB, rfl, rfl, hout, hmem, hAB, hBA⟩ := h
  simp only at hmem hAB hBA
  have ⟨hAx, hxA⟩ := hA.around
  have ⟨_, hyB⟩ := hB.around
  split at hs
  · -- a[i] = b[j]: phần tử chung này lớn hơn mọi phần tử đã đọc nên được ghi vào cuối.
    next hxy =>
    subst hxy; cases hs
    refine ⟨readA ++ [x], readB ++ [x], by simp, by simp, ?_, fun z => ?_, ?_, ?_⟩
    · exact hout.concat fun z hz => hAx z ((hmem z).mp hz).1
    · simp only [List.mem_append, List.mem_singleton, hmem, and_or_right]
    · exact forall_mem_concat (fun z hz w hw => hAB z hz w (.tail _ hw)) hyB
    · exact forall_mem_concat (fun z hz w hw => hBA z hz w (.tail _ hw)) hxA
  · next hne =>
    split at hs
    · -- a[i] < b[j]: a[i] không có trong phần đã đọc của B nên chỉ đọc qua, không ghi.
      next hlt =>
      cases hs
      have hx : x ∉ readB := fun h => Int.lt_irrefl x (hBA x h x (.head _))
      refine ⟨readA ++ [x], readB, by simp, rfl, hout, fun z => ?_, ?_, ?_⟩
      · simp only [List.mem_append, List.mem_singleton, hmem, or_and_right]
        exact (or_iff_left (by rintro ⟨rfl, h⟩; exact hx h)).symm
      · exact forall_mem_concat hAB (lt_of_mem_cons hlt hyB)
      · exact fun z hz w hw => hBA z hz w (.tail _ hw)
    · -- b[j] < a[i]: đối xứng với trường hợp trên.
      next hge =>
      cases hs
      have hlt : y < x := by omega
      have hy : y ∉ readA := fun h => Int.lt_irrefl y (hAB y h y (.head _))
      refine ⟨readA, readB ++ [y], rfl, by simp, hout, fun z => ?_, ?_, ?_⟩
      · simp only [List.mem_append, List.mem_singleton, hmem, and_or_left]
        exact (or_iff_left (by rintro ⟨h, rfl⟩; exact hy h)).symm
      · exact fun z hz w hw => hAB z hz w (.tail _ hw)
      · exact forall_mem_concat hBA (lt_of_mem_cons hlt hxA)

/-- (T1) Khi vòng lặp của phép giao dừng, bất biến cho ngay kết quả cần tìm: phần đã ghi ra tăng
ngặt và gồm đúng các phần tử chung của A và B. -/
theorem intersectInv_final {A B : List Int} {s : State} (hs : intersectStep s = none)
    (h : IntersectInv A B s) : Increasing s.out ∧ ∀ x, x ∈ s.out ↔ x ∈ A ∧ x ∈ B := by
  obtain ⟨readA, readB, rfl, rfl, hout, hmem, hAB, hBA⟩ := h
  refine ⟨hout, fun x => (hmem x).trans ⟨fun ⟨h₁, h₂⟩ => ⟨by simp [h₁], by simp [h₂]⟩, ?_⟩⟩
  -- Phần tử chung không thể nằm ở phần chưa đọc của dãy này, vì dãy kia đã đọc hết và mọi phần tử
  -- đã đọc của nó đều nhỏ hơn phần chưa đọc này.
  rintro ⟨h₁, h₂⟩
  obtain ⟨_ | ⟨a, as⟩, bs, out⟩ := s
  · rw [List.append_nil] at h₁
    exact ⟨h₁, (List.mem_append.mp h₂).resolve_right fun h => Int.lt_irrefl x (hAB x h₁ x h)⟩
  · cases bs with
    | nil =>
      rw [List.append_nil] at h₂
      exact ⟨(List.mem_append.mp h₁).resolve_right fun h => Int.lt_irrefl x (hBA x h₂ x h), h₂⟩
    | cons b bs =>
      simp only [intersectStep] at hs
      (repeat' split at hs) <;> cases hs

/-- (T1, định lý chính) `intersect_merge` đúng: với A, B tăng ngặt, kết quả tăng ngặt và gồm đúng
các phần tử thuộc cả A lẫn B. -/
theorem intersectMerge_correct {A B : List Int} (hA : Increasing A) (hB : Increasing B) :
    Increasing (intersectMerge A B) ∧ ∀ x, x ∈ intersectMerge A B ↔ x ∈ A ∧ x ∈ B :=
  have ⟨hinv, hstop⟩ :=
    intersectLoop.run_invariant (intersectInv_step hA hB) (init A B) (intersectInv_init A B)
  intersectInv_final hstop hinv

/-- (T1, định lý chính) `intersect_merge` lặp không quá |A| + |B| lần. -/
theorem intersectSteps_le (A B : List Int) : intersectSteps A B ≤ A.length + B.length :=
  intersectLoop.run_count_le (init A B)

/-! ## Hợp -/

/-- (T1) Một lần lặp của `union_merge`. Mã Python có ba vòng `while` nối tiếp: vòng trộn chính (ba
nhánh đầu), vòng chép nốt phần còn lại của A (nhánh thứ tư) và vòng chép nốt phần còn lại của B
(nhánh thứ năm). Nhìn vào trạng thái là biết đang ở vòng nào, nên một hàm bước mô tả được cả ba. -/
def unionStep : State → Option State
  | ⟨x :: as, y :: bs, out⟩ =>
    if x = y then some ⟨as, bs, out ++ [x]⟩             -- a[i] == b[j]: ghi một lần, i += 1, j += 1
    else if x < y then some ⟨as, y :: bs, out ++ [x]⟩   -- a[i] < b[j]: ghi a[i], i += 1
    else some ⟨x :: as, bs, out ++ [y]⟩                 -- còn lại: ghi b[j], j += 1
  | ⟨x :: as, [], out⟩ => some ⟨as, [], out ++ [x]⟩     -- while i < a.size
  | ⟨[], y :: bs, out⟩ => some ⟨[], bs, out ++ [y]⟩     -- while j < b.size
  | ⟨[], [], _⟩ => none

/-- (T1) Vòng lặp của `union_merge`, kèm chứng minh nó luôn dừng. -/
def unionLoop : Loop where
  step := unionStep
  decreases := by
    rintro ⟨_ | ⟨x, as⟩, _ | ⟨y, bs⟩, out⟩ s' h <;> simp only [unionStep, reduceCtorEq] at h
    all_goals
      (repeat' split at h) <;> cases h <;> simp only [State.size, List.length_cons] <;> omega

/-- (T1) A hợp B tính bằng vòng lặp trộn, ứng với hàm `union_merge` của Python. -/
def unionMerge (A B : List Int) : List Int := (unionLoop.run (init A B)).1.out

/-- (T1) Số lần lặp của `unionMerge A B`, tính cả hai vòng chép nốt. -/
def unionSteps (A B : List Int) : Nat := (unionLoop.run (init A B)).2

/-- (T1) Bất biến của `union_merge`. Với `readA = A[0..i)` và `readB = B[0..j)`: phần đã ghi ra tăng
ngặt và bằng đúng `readA ∪ readB`; mọi phần tử đã ghi nhỏ hơn mọi phần tử chưa đọc của cả hai
dãy. -/
def UnionInv (A B : List Int) (s : State) : Prop :=
  ∃ readA readB : List Int,
    A = readA ++ s.a ∧ B = readB ++ s.b ∧
    Increasing s.out ∧
    (∀ x, x ∈ s.out ↔ x ∈ readA ∨ x ∈ readB) ∧
    (∀ x ∈ s.out, ∀ y ∈ s.a, x < y) ∧
    (∀ x ∈ s.out, ∀ y ∈ s.b, x < y)

/-- (T1) Bất biến của phép hợp đúng lúc bắt đầu, khi chưa đọc và chưa ghi gì. -/
theorem unionInv_init (A B : List Int) : UnionInv A B (init A B) :=
  ⟨[], [], rfl, rfl, List.Pairwise.nil, by simp [init], by simp [init], by simp [init]⟩

/-- (T1) Chép phần tử kế tiếp `x` của A vào kết quả vẫn giữ bất biến, miễn là `x` nhỏ hơn mọi phần
tử chưa đọc của B. Dùng cho nhánh `a[i] < b[j]` và cho vòng chép nốt phần còn lại của A. -/
theorem UnionInv.takeA {A B as b out : List Int} {x : Int} (hA : Increasing A)
    (h : UnionInv A B ⟨x :: as, b, out⟩) (hx : ∀ y ∈ b, x < y) :
    UnionInv A B ⟨as, b, out ++ [x]⟩ := by
  obtain ⟨readA, readB, rfl, rfl, hout, hmem, hoA, hoB⟩ := h
  refine ⟨readA ++ [x], readB, by simp, rfl, ?_, fun z => ?_, ?_, ?_⟩
  · exact hout.concat fun z hz => hoA z hz x (.head _)
  · simp only [List.mem_append, List.mem_singleton, hmem]; exact or_right_comm
  · exact forall_mem_concat (fun z hz w hw => hoA z hz w (.tail _ hw)) hA.around.2
  · exact forall_mem_concat hoB hx

/-- (T1) Đối xứng với bổ đề trên: chép phần tử kế tiếp `y` của B vẫn giữ bất biến, miễn là `y` nhỏ
hơn mọi phần tử chưa đọc của A. -/
theorem UnionInv.takeB {A B a bs out : List Int} {y : Int} (hB : Increasing B)
    (h : UnionInv A B ⟨a, y :: bs, out⟩) (hy : ∀ x ∈ a, y < x) :
    UnionInv A B ⟨a, bs, out ++ [y]⟩ := by
  obtain ⟨readA, readB, rfl, rfl, hout, hmem, hoA, hoB⟩ := h
  refine ⟨readA, readB ++ [y], rfl, by simp, ?_, fun z => ?_, ?_, ?_⟩
  · exact hout.concat fun z hz => hoB z hz y (.head _)
  · simp only [List.mem_append, List.mem_singleton, hmem, or_assoc]
  · exact forall_mem_concat hoA hy
  · exact forall_mem_concat (fun z hz w hw => hoB z hz w (.tail _ hw)) hB.around.2

/-- (T1) Mỗi lần lặp của phép hợp giữ nguyên bất biến. -/
theorem unionInv_step {A B : List Int} (hA : Increasing A) (hB : Increasing B) {s s' : State}
    (hs : unionStep s = some s') (h : UnionInv A B s) : UnionInv A B s' := by
  obtain ⟨_ | ⟨x, as⟩, _ | ⟨y, bs⟩, out⟩ := s <;> simp only [unionStep, reduceCtorEq] at hs
  · -- A đã hết: chép b[j].
    cases hs; exact h.takeB hB (by simp)
  · -- B đã hết: chép a[i].
    cases hs; exact h.takeA hA (by simp)
  · split at hs
    · -- a[i] = b[j]: ghi một lần và bỏ qua phần tử này ở cả hai dãy.
      next hxy =>
      subst hxy; cases hs
      obtain ⟨readA, readB, rfl, rfl, hout, hmem, hoA, hoB⟩ := h
      refine ⟨readA ++ [x], readB ++ [x], by simp, by simp, ?_, fun z => ?_, ?_, ?_⟩
      · exact hout.concat fun z hz => hoA z hz x (.head _)
      · simp only [List.mem_append, List.mem_singleton, hmem]; exact or_or_distrib_right
      · exact forall_mem_concat (fun z hz w hw => hoA z hz w (.tail _ hw)) hA.around.2
      · exact forall_mem_concat (fun z hz w hw => hoB z hz w (.tail _ hw)) hB.around.2
    · next hne =>
      -- Hai dãy tăng ngặt nên phần tử nhỏ hơn cũng nhỏ hơn mọi phần tử chưa đọc của dãy kia.
      have hyB : ∀ w ∈ bs, y < w := by
        obtain ⟨_, readB, _, rfl, _⟩ := h; exact hB.around.2
      have hxA : ∀ w ∈ as, x < w := by
        obtain ⟨readA, _, rfl, _⟩ := h; exact hA.around.2
      split at hs
      · next hlt => cases hs; exact h.takeA hA (lt_of_mem_cons hlt hyB)
      · next hge => cases hs; exact h.takeB hB (lt_of_mem_cons (by omega) hxA)

/-- (T1) Khi vòng lặp của phép hợp dừng, cả hai dãy đã đọc hết nên bất biến cho ngay kết quả cần
tìm. -/
theorem unionInv_final {A B : List Int} {s : State} (hs : unionStep s = none)
    (h : UnionInv A B s) : Increasing s.out ∧ ∀ x, x ∈ s.out ↔ x ∈ A ∨ x ∈ B := by
  obtain ⟨readA, readB, rfl, rfl, hout, hmem, _, _⟩ := h
  obtain ⟨_ | ⟨x, as⟩, _ | ⟨y, bs⟩, out⟩ := s <;> simp only [unionStep, reduceCtorEq] at hs
  · simpa only [List.append_nil] using ⟨hout, hmem⟩
  · (repeat' split at hs) <;> cases hs

/-- (T1, định lý chính) `union_merge` đúng: với A, B tăng ngặt, kết quả tăng ngặt và gồm đúng các
phần tử thuộc A hoặc thuộc B. -/
theorem unionMerge_correct {A B : List Int} (hA : Increasing A) (hB : Increasing B) :
    Increasing (unionMerge A B) ∧ ∀ x, x ∈ unionMerge A B ↔ x ∈ A ∨ x ∈ B :=
  have ⟨hinv, hstop⟩ :=
    unionLoop.run_invariant (unionInv_step hA hB) (init A B) (unionInv_init A B)
  unionInv_final hstop hinv

/-- (T1, định lý chính) `union_merge` lặp không quá |A| + |B| lần. -/
theorem unionSteps_le (A B : List Int) : unionSteps A B ≤ A.length + B.length :=
  unionLoop.run_count_le (init A B)

/-! ## Hiệu -/

/-- (T1) Một lần lặp của `difference_merge`. Nhánh `y < x` là một lần lặp của vòng `while` bên
trong. Khi vòng `while` ấy dừng, thân vòng `for` ghi `a[i]` nếu `j == b.size` hoặc `b[j] != a[i]`,
rồi chuyển sang `i + 1`. Giống mã Python, `j` không tăng khi `b[j] == a[i]`. -/
def differenceStep : State → Option State
  | ⟨x :: as, y :: bs, out⟩ =>
    if y < x then some ⟨x :: as, bs, out⟩        -- b[j] < a[i]: j += 1
    else if y = x then some ⟨as, y :: bs, out⟩   -- b[j] == a[i]: không ghi, sang a[i + 1]
    else some ⟨as, y :: bs, out ++ [x]⟩          -- b[j] != a[i]: ghi a[i], sang a[i + 1]
  | ⟨x :: as, [], out⟩ => some ⟨as, [], out ++ [x]⟩   -- j == b.size: ghi a[i], sang a[i + 1]
  | ⟨[], _, _⟩ => none

/-- (T1) Vòng lặp của `difference_merge`, kèm chứng minh nó luôn dừng. -/
def differenceLoop : Loop where
  step := differenceStep
  decreases := by
    rintro ⟨_ | ⟨x, as⟩, _ | ⟨y, bs⟩, out⟩ s' h <;> simp only [differenceStep, reduceCtorEq] at h
    all_goals
      (repeat' split at h) <;> cases h <;> simp only [State.size, List.length_cons] <;> omega

/-- (T1) A trừ B tính bằng vòng lặp trộn, ứng với hàm `difference_merge` của Python. -/
def differenceMerge (A B : List Int) : List Int := (differenceLoop.run (init A B)).1.out

/-- (T1) Số lần lặp của `differenceMerge A B`, tính cả vòng `for` bên ngoài lẫn vòng `while` bên
trong. -/
def differenceSteps (A B : List Int) : Nat := (differenceLoop.run (init A B)).2

/-- (T1) Bất biến của `difference_merge`. Với `readA = A[0..i)` và `readB = B[0..j)`: phần đã ghi ra
tăng ngặt và bằng đúng `readA \ B`; mọi phần tử của `readB` nhỏ hơn mọi phần tử chưa đọc của A. -/
def DifferenceInv (A B : List Int) (s : State) : Prop :=
  ∃ readA readB : List Int,
    A = readA ++ s.a ∧ B = readB ++ s.b ∧
    Increasing s.out ∧
    (∀ x, x ∈ s.out ↔ x ∈ readA ∧ x ∉ B) ∧
    (∀ y ∈ readB, ∀ x ∈ s.a, y < x)

/-- (T1) Bất biến của phép hiệu đúng lúc bắt đầu, khi chưa đọc và chưa ghi gì. -/
theorem differenceInv_init (A B : List Int) : DifferenceInv A B (init A B) :=
  ⟨[], [], rfl, rfl, List.Pairwise.nil, by simp [init], by simp⟩

/-- (T1) Ghi phần tử kế tiếp `x` của A giữ nguyên bất biến, miễn là `x ∉ B`. Dùng cho cả hai lý do
ghi trong mã Python: `j == b.size` hoặc `b[j] != a[i]`. -/
theorem DifferenceInv.write {A B as b out : List Int} {x : Int} (hA : Increasing A)
    (h : DifferenceInv A B ⟨x :: as, b, out⟩) (hx : x ∉ B) :
    DifferenceInv A B ⟨as, b, out ++ [x]⟩ := by
  obtain ⟨readA, readB, rfl, hB, hout, hmem, hBA⟩ := h
  refine ⟨readA ++ [x], readB, by simp, hB, ?_, fun z => ?_, ?_⟩
  · exact hout.concat fun z hz => hA.around.1 z ((hmem z).mp hz).1
  · simp only [List.mem_append, List.mem_singleton, hmem, or_and_right]
    exact or_congr_right ⟨fun e => ⟨e, e ▸ hx⟩, And.left⟩
  · exact fun z hz w hw => hBA z hz w (.tail _ hw)

/-- (T1) Mỗi lần lặp của phép hiệu giữ nguyên bất biến. -/
theorem differenceInv_step {A B : List Int} (hA : Increasing A) (hB : Increasing B) {s s' : State}
    (hs : differenceStep s = some s') (h : DifferenceInv A B s) : DifferenceInv A B s' := by
  obtain ⟨_ | ⟨x, as⟩, _ | ⟨y, bs⟩, out⟩ := s <;> simp only [differenceStep, reduceCtorEq] at hs
  · -- B đã đọc hết mà mọi phần tử của B đều nhỏ hơn a[i], nên a[i] ∉ B.
    cases hs
    refine h.write hA fun hx => ?_
    obtain ⟨_, readB, _, rfl, _, _, hBA⟩ := h
    rw [List.append_nil] at hx
    exact Int.lt_irrefl x (hBA x hx x (.head _))
  · split at hs
    · -- b[j] < a[i]: b[j] cũng nhỏ hơn mọi phần tử đứng sau a[i], nên bỏ qua được.
      next hlt =>
      cases hs
      obtain ⟨readA, readB, rfl, rfl, hout, hmem, hBA⟩ := h
      refine ⟨readA, readB ++ [y], rfl, by simp, hout, hmem, ?_⟩
      exact forall_mem_concat hBA (lt_of_mem_cons hlt hA.around.2)
    · next hge =>
      split at hs
      · -- b[j] = a[i]: a[i] ∈ B nên không ghi.
        next hyx =>
        subst hyx; cases hs
        obtain ⟨readA, readB, rfl, rfl, hout, hmem, hBA⟩ := h
        refine ⟨readA ++ [y], readB, by simp, rfl, hout, fun z => ?_, ?_⟩
        · simp only [hmem, List.mem_append, List.mem_singleton, or_and_right]
          exact (or_iff_left (by rintro ⟨rfl, h⟩; exact h (.inr (.head _)))).symm
        · exact fun z hz w hw => hBA z hz w (.tail _ hw)
      · -- a[i] < b[j]: a[i] lớn hơn phần đã đọc và nhỏ hơn phần chưa đọc của B, nên a[i] ∉ B.
        next hne =>
        cases hs
        refine h.write hA fun hx => ?_
        obtain ⟨_, readB, _, rfl, _, _, hBA⟩ := h
        rcases List.mem_append.mp hx with hx | hx
        · exact Int.lt_irrefl x (hBA x hx x (.head _))
        · exact Int.lt_irrefl x (lt_of_mem_cons (by omega) hB.around.2 x hx)

/-- (T1) Khi vòng lặp của phép hiệu dừng, A đã đọc hết nên bất biến cho ngay kết quả cần tìm. -/
theorem differenceInv_final {A B : List Int} {s : State} (hs : differenceStep s = none)
    (h : DifferenceInv A B s) : Increasing s.out ∧ ∀ x, x ∈ s.out ↔ x ∈ A ∧ x ∉ B := by
  obtain ⟨readA, readB, rfl, _, hout, hmem, _⟩ := h
  obtain ⟨_ | ⟨x, as⟩, _ | ⟨y, bs⟩, out⟩ := s <;> simp only [differenceStep, reduceCtorEq] at hs
  · simpa only [List.append_nil] using ⟨hout, hmem⟩
  · simpa only [List.append_nil] using ⟨hout, hmem⟩
  · (repeat' split at hs) <;> cases hs

/-- (T1, định lý chính) `difference_merge` đúng: với A, B tăng ngặt, kết quả tăng ngặt và gồm đúng
các phần tử thuộc A mà không thuộc B. -/
theorem differenceMerge_correct {A B : List Int} (hA : Increasing A) (hB : Increasing B) :
    Increasing (differenceMerge A B) ∧ ∀ x, x ∈ differenceMerge A B ↔ x ∈ A ∧ x ∉ B :=
  have ⟨hinv, hstop⟩ :=
    differenceLoop.run_invariant (differenceInv_step hA hB) (init A B) (differenceInv_init A B)
  differenceInv_final hstop hinv

/-- (T1, định lý chính) `difference_merge` lặp không quá |A| + |B| lần, tính cả hai vòng lồng
nhau. -/
theorem differenceSteps_le (A B : List Int) : differenceSteps A B ≤ A.length + B.length :=
  differenceLoop.run_count_le (init A B)

end ViSearch.SetOps
