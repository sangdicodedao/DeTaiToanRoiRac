import ViSearch.BKTree

/-!
# T6: khoảng cách Levenshtein có trọng số là một mêtric

Cây BK chỉ cắt tỉa đúng khi khoảng cách là một mêtric (xem `BKTree.lean`). Tệp này chứng minh khoảng
cách mà `visearch/core/fuzzy.py` dùng thỏa điều kiện ấy, theo ba bước:

1. định nghĩa khoảng cách bằng công thức đệ quy và chứng minh ba tiên đề (Định lý 6.1). Chi phí thay
   một chữ bằng chữ khác là một mêtric tùy ý trên bảng chữ, nên chứng minh dùng được cho mọi cách
   gán trọng số như vậy;
2. chứng minh vòng lặp quy hoạch động chỉ nhớ một hàng, viết lại từ hàm `_distance`, tính đúng công
   thức ấy;
3. ghép với định lý về cây BK: tìm trong bán kính r trên cây dựng bằng chính vòng lặp ấy không sót
   và không thừa từ nào (Định lý 6.2).
-/

namespace ViSearch.EditDistance

variable {α : Type}

/-! ## Định nghĩa -/

/-- (T6) Khoảng cách Levenshtein: tổng chi phí nhỏ nhất của các phép chèn, xóa (mỗi phép tốn `gap`)
và thay chữ `x` bằng chữ `y` (tốn `m.dist x y`) để biến từ này thành từ kia. Hai từ được viết ngược,
chữ cuối đứng đầu danh sách, vì công thức xét chữ cuối của mỗi từ. -/
def lev (m : Metric α) (gap : Nat) : List α → List α → Nat
  | [], q => gap * q.length
  | _ :: p, [] => gap * (p.length + 1)
  | x :: p, y :: q =>
    min (lev m gap p q + m.dist x y)
      (min (lev m gap (x :: p) q + gap) (lev m gap p (y :: q) + gap))
termination_by p q => p.length + q.length

section

variable (m : Metric α) (gap : Nat)

theorem lev_nil_left (q : List α) : lev m gap [] q = gap * q.length := by
  rw [lev]

theorem lev_nil_right (p : List α) : lev m gap p [] = gap * p.length := by
  cases p <;> simp [lev]

theorem lev_cons (x y : α) (p q : List α) :
    lev m gap (x :: p) (y :: q) =
      min (lev m gap p q + m.dist x y)
        (min (lev m gap (x :: p) q + gap) (lev m gap p (y :: q) + gap)) := by
  rw [lev]

/-- (T6) Thêm một chữ vào từ thứ nhất làm khoảng cách tăng không quá `gap`. -/
theorem lev_cons_left_le (x : α) (p q : List α) : lev m gap (x :: p) q ≤ lev m gap p q + gap := by
  cases q with
  | nil => simp [lev_nil_right, Nat.mul_succ]
  | cons y q => rw [lev_cons]; omega

/-- (T6) Thêm một chữ vào từ thứ hai cũng vậy. -/
theorem lev_cons_right_le (y : α) (p q : List α) : lev m gap p (y :: q) ≤ lev m gap p q + gap := by
  cases p with
  | nil => simp [lev_nil_left, Nat.mul_succ]
  | cons x p => rw [lev_cons]; omega

/-! ## Ba tiên đề -/

/-- (T6) Khoảng cách bằng 0 khi và chỉ khi hai từ trùng nhau, miễn là chèn và xóa không miễn phí. -/
theorem lev_eq_zero_iff (h : 0 < gap) (p q : List α) : lev m gap p q = 0 ↔ p = q := by
  induction p generalizing q with
  | nil => cases q <;> simp [lev_nil_left, Nat.mul_succ]; omega
  | cons x p ih =>
    cases q with
    | nil => simp [lev_nil_right, Nat.mul_succ]; omega
    | cons y q =>
      rw [List.cons.injEq, ← ih q, ← m.eq_zero_iff x y, lev_cons]
      omega

/-- (T6) Tính đối xứng. -/
theorem lev_symm (p q : List α) : lev m gap p q = lev m gap q p := by
  induction p, q using lev.induct m gap with
  | case1 q => rw [lev_nil_left, lev_nil_right]
  | case2 x p => rw [lev_nil_left, lev_nil_right]
  | case3 x p y q ih₁ ih₂ ih₃ => rw [lev_cons, lev_cons, ih₁, ih₂, ih₃, m.symm x y]; omega

/-- (T6) Độ dài hai từ lệch nhau bao nhiêu chữ thì phải chèn ít nhất ngần ấy lần. -/
theorem length_le_lev (p q : List α) : gap * q.length ≤ gap * p.length + lev m gap p q := by
  induction p, q using lev.induct m gap with
  | case1 q => rw [lev_nil_left]; omega
  | case2 x p => simp
  | case3 x p y q ih₁ ih₂ ih₃ =>
    rw [lev_cons]
    simp only [List.length_cons, Nat.mul_succ] at *
    omega

/-- (T6) Bất đẳng thức tam giác. Xét phép sửa cuối cùng trên đường từ `p` tới `q` và trên đường từ
`q` tới `r`; trường hợp nào cũng bỏ bớt được ít nhất một chữ rồi dùng giả thiết quy nạp. -/
theorem lev_triangle : ∀ p q r : List α, lev m gap p r ≤ lev m gap p q + lev m gap q r
  | [], q, r => by
    rw [lev_nil_left, lev_nil_left]; exact length_le_lev m gap q r
  | p, q, [] => by
    rw [lev_nil_right, lev_nil_right, lev_symm m gap p q, Nat.add_comm]
    exact length_le_lev m gap q p
  | x :: p, [], z :: r => by
    have h₁ := lev_triangle p [] r
    have h₂ := lev_cons_left_le m gap x p (z :: r)
    have h₃ := lev_cons_right_le m gap z p r
    simp only [lev_nil_left, lev_nil_right, List.length_cons, Nat.mul_succ] at *
    omega
  | x :: p, y :: q, z :: r => by
    have base := m.triangle x y z
    have replace := lev_cons m gap x z p r
    have first := lev_cons m gap x y p q
    have second := lev_cons m gap y z q r
    have h₁ := lev_triangle p q r
    have h₂ := lev_triangle p q (z :: r)
    have h₃ := lev_triangle (x :: p) q r
    have h₄ := lev_triangle (x :: p) q (z :: r)
    have h₅ := lev_triangle p (y :: q) (z :: r)
    have h₆ := lev_triangle (x :: p) (y :: q) r
    omega
termination_by p q r => p.length + q.length + r.length

/-! ## Vòng lặp quy hoạch động -/

/-- (T6) Vòng lặp trong của `_distance`. Đang xét chữ `x` của từ thứ nhất; `b` là phần chưa đọc của
từ thứ hai, `diagonal` là ô chéo, `left` là ô vừa ghi, `old` là phần hàng cũ chưa bị ghi đè. Trả về
phần hàng mới. -/
def sweep (x : α) : List α → Nat → Nat → List Nat → List Nat
  | y :: b, diagonal, left, up :: old =>
    let best := min (diagonal + m.dist x y) (min (left + gap) (up + gap))
    best :: sweep x b up best old
  | _, _, _, _ => []

/-- (T6) Vòng lặp ngoài: mỗi chữ của từ thứ nhất thay cả hàng `row` bằng hàng kế tiếp. -/
def rows (b : List α) : List α → Nat → List Nat → List Nat
  | x :: a, i, first :: old =>
    let left := gap * (i + 1)
    rows b a (i + 1) (left :: sweep m gap x b first left old)
  | _, _, row => row

/-- (T6) Khoảng cách như chương trình tính: hàng đầu là `0, gap, 2 gap, …`, đáp án nằm ở ô cuối của
hàng cuối. -/
def program (a b : List α) : Nat :=
  (rows m gap b a 0 ((List.range (b.length + 1)).map (gap * ·))).getLastD 0

/-- (T6) Hàng ứng với phần đã đọc `p` của từ thứ nhất, tính từ ô ngay sau phần đã đọc `q` của từ thứ
hai. Phần đã đọc viết ngược như trong `lev`. -/
def table (p : List α) : List α → List α → List Nat
  | _, [] => []
  | q, y :: b => lev m gap p (y :: q) :: table p (y :: q) b

/-- (T6) Bất biến của vòng lặp trong: có hàng của `p` thì được đúng hàng của `x :: p`. -/
theorem sweep_eq (x : α) (p q b : List α) :
    sweep m gap x b (lev m gap p q) (lev m gap (x :: p) q) (table m gap p q b) =
      table m gap (x :: p) q b := by
  induction b generalizing q with
  | nil => rfl
  | cons y b ih => simp only [table, sweep, ← lev_cons, ih]

/-- (T6) Hàng đầu tiên là hàng của từ rỗng. -/
theorem first_row (q b : List α) :
    ((List.range (b.length + 1)).map fun j => gap * (q.length + j)) =
      lev m gap [] q :: table m gap [] q b := by
  induction b generalizing q with
  | nil => rw [lev_nil_left]; rfl
  | cons y b ih =>
    rw [List.length_cons, List.range_succ_eq_map, List.map_cons, List.map_map, lev_nil_left, table,
      ← ih (y :: q)]
    refine List.cons_eq_cons.mpr ⟨rfl, List.map_congr_left fun j _ => ?_⟩
    exact congrArg (gap * ·) (Nat.succ_add_eq_add_succ q.length j).symm

/-- (T6) Bất biến của vòng lặp ngoài: sau khi đọc `p`, hàng đang giữ là hàng của `p`. -/
theorem rows_eq (a b p : List α) :
    rows m gap b a p.length (lev m gap p [] :: table m gap p [] b) =
      lev m gap (a.reverse ++ p) [] :: table m gap (a.reverse ++ p) [] b := by
  induction a generalizing p with
  | nil => rfl
  | cons x a ih =>
    have h : gap * (p.length + 1) = lev m gap (x :: p) [] := by rw [lev_nil_right, List.length_cons]
    rw [rows, h, sweep_eq, ← List.length_cons (a := x), ih (x :: p)]
    simp

/-- (T6) Ô cuối của một hàng là khoảng cách tới cả từ thứ hai. -/
theorem last_of_table (p q b : List α) (d : Nat) :
    (lev m gap p q :: table m gap p q b).getLastD d = lev m gap p (b.reverse ++ q) := by
  induction b generalizing q d with
  | nil => rfl
  | cons y b ih => rw [table, List.getLastD_cons, ih (y :: q)]; simp

/-- (T6) Vòng lặp quy hoạch động tính đúng khoảng cách Levenshtein. -/
theorem program_eq_lev (a b : List α) : program m gap a b = lev m gap a.reverse b.reverse := by
  have h := first_row m gap [] b
  simp only [List.length_nil, Nat.zero_add] at h
  have hr := rows_eq m gap a b []
  rw [List.length_nil] at hr
  rw [program, h, hr, last_of_table]
  simp

end

/-! ## Ghép với cây BK -/

/-- (Định lý 6.1) Khoảng cách mà chương trình tính là một mêtric trên các từ, nếu chi phí thay chữ
là một mêtric trên bảng chữ và chèn, xóa không miễn phí. -/
def edit (m : Metric α) (gap : Nat) (h : 0 < gap) : Metric (List α) where
  dist := program m gap
  eq_zero_iff a b := by rw [program_eq_lev, lev_eq_zero_iff m gap h, List.reverse_inj]
  symm a b := by rw [program_eq_lev, program_eq_lev, lev_symm]
  triangle a b c := by
    rw [program_eq_lev, program_eq_lev, program_eq_lev]
    exact lev_triangle m gap ..

/-- (T6) Chi phí thay chữ của chương trình, tính theo nửa đơn vị. Mỗi chữ là một số: ba bit cuối cho
biết dấu thanh, phần còn lại cho biết chữ cái. Đổi dấu thanh tốn 1, đổi chữ cái tốn 2. -/
def letters : Metric Nat where
  dist x y := if x = y then 0 else if x / 8 = y / 8 then 1 else 2
  eq_zero_iff x y := by dsimp only; split <;> (try split) <;> omega
  symm x y := by dsimp only; split <;> split <;> (try split) <;> (try split) <;> omega
  triangle x y z := by
    dsimp only
    repeat' split
    all_goals omega

/-- (T6) Khoảng cách giữa hai từ như trong mã Python: chèn hoặc xóa một chữ tốn 2 nửa đơn vị. -/
def words : Metric (List Nat) := edit letters 2 (by decide)

/-- (Định lý 6.2) Tìm với bán kính `r` trên cây BK dựng bằng khoảng cách của chương trình trả về
đúng những từ đã chèn cách `q` không quá `r`. Không còn giả thiết nào về khoảng cách. -/
theorem search_words (ws : List (List Nat)) (q x : List Nat) (r : Nat) :
    x ∈ BKTree.searchAll words q r (BKTree.build words ws) ↔ x ∈ ws ∧ program letters 2 q x ≤ r :=
  BKTree.search_build words ws q x r

end ViSearch.EditDistance
