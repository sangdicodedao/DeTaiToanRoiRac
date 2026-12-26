/-!
# T6: cây BK tìm đúng mọi từ trong bán kính r

Cây BK (Burkhard và Keller, 1973) lưu một tập từ dựa trên một khoảng cách nhận giá trị nguyên. Mỗi
nút giữ một từ `u`; cây con theo cạnh nhãn `k` chỉ chứa những từ cách `u` đúng một khoảng `k`. Khi
tìm các từ cách `q` không quá `r`, chỉ cần đi theo những cạnh có nhãn `k` thỏa
`d(q, u) - r ≤ k ≤ d(q, u) + r`.

Tệp này chứng minh việc bỏ qua các cây con còn lại không làm sót từ nào: tìm trên cây dựng bằng cách
chèn lần lượt trả về một từ khi và chỉ khi từ đó đã được chèn và cách `q` không quá `r`.
-/

namespace ViSearch

/-- (T6) Khoảng cách nhận giá trị số tự nhiên, thỏa ba tiên đề của không gian mêtric. Mã Python tính
khoảng cách Levenshtein có trọng số theo nửa đơn vị nên giá trị luôn là số tự nhiên. Trong tệp này
ba tiên đề là giả thiết; `EditDistance.lean` chứng minh khoảng cách của chương trình thỏa chúng. -/
structure Metric (α : Type) where
  /-- Khoảng cách giữa hai từ. -/
  dist : α → α → Nat
  /-- Khoảng cách bằng 0 khi và chỉ khi hai từ trùng nhau. -/
  eq_zero_iff : ∀ x y, dist x y = 0 ↔ x = y
  /-- Tính đối xứng. -/
  symm : ∀ x y, dist x y = dist y x
  /-- Bất đẳng thức tam giác. -/
  triangle : ∀ x y z, dist x z ≤ dist x y + dist y z

/-- (T6) Cây BK: mỗi nút gồm một từ và danh sách các cây con, mỗi cây con đi kèm nhãn của cạnh nối
xuống nó. Mã Python lưu danh sách này bằng chuỗi con đầu, em kế (hai mảng `child` và `sibling`), còn
nhãn nằm trong mảng `edge`. -/
inductive BKTree (α : Type) where
  | node (word : α) (children : List (Nat × BKTree α))

variable {α : Type}

/-! ## Các từ trong cây -/

mutual

/-- (T6) Danh sách mọi từ có trong cây. Hàm này chỉ dùng để phát biểu và chứng minh. -/
def BKTree.words : BKTree α → List α
  | .node u children => u :: wordsOfChildren children

/-- (T6) Danh sách mọi từ có trong một dãy cây con. -/
def wordsOfChildren : List (Nat × BKTree α) → List α
  | [] => []
  | (_, t) :: rest => t.words ++ wordsOfChildren rest

end

/-! ## Chèn -/

mutual

/-- (T6) Chèn từ `w` vào cây. Nếu `w` trùng với từ ở nút (khoảng cách 0) thì cây giữ nguyên; nếu
không, `w` đi xuống theo cạnh có nhãn bằng khoảng cách từ `w` tới từ ở nút. Mã Python không có phép
thử khoảng cách 0 vì hàm `extend` đã lọc các từ trùng trước khi chèn. -/
def BKTree.insert (m : Metric α) (w : α) : BKTree α → BKTree α
  | .node u children =>
    if m.dist w u = 0 then .node u children
    else .node u (insertChild m w (m.dist w u) children)

/-- (T6) Chèn từ `w` vào cây con theo cạnh nhãn `k`; nếu chưa có cạnh nào mang nhãn đó thì thêm một
cây con mới chỉ gồm `w`. Cây con mới đứng cuối danh sách, còn mã Python đặt nó ở đầu; thứ tự các cây
con không ảnh hưởng tới tập từ tìm được. -/
def insertChild (m : Metric α) (w : α) (k : Nat) : List (Nat × BKTree α) → List (Nat × BKTree α)
  | [] => [(k, .node w [])]
  | (j, t) :: rest =>
    if j = k then (j, t.insert m w) :: rest
    else (j, t) :: insertChild m w k rest

end

/-- (T6) Dựng cây bằng cách chèn lần lượt các từ, từ đầu tiên làm gốc. Không có từ nào thì không có
cây. -/
def BKTree.build (m : Metric α) : List α → Option (BKTree α)
  | [] => none
  | w :: ws => some (ws.foldl (fun t x => t.insert m x) (.node w []))

/-! ## Tìm trong bán kính r -/

mutual

/-- (T6) Tìm các từ cách `q` không quá `r`: xét từ ở nút rồi tìm tiếp trong các cây con. -/
def BKTree.search (m : Metric α) (q : α) (r : Nat) : BKTree α → List α
  | .node u children =>
    if m.dist q u ≤ r then u :: searchChildren m q r (m.dist q u) children
    else searchChildren m q r (m.dist q u) children

/-- (T6) Tìm trong các cây con của một nút cách `q` một khoảng `dq`, chỉ đi theo cạnh có nhãn `k`
thỏa `dq - r ≤ k ≤ dq + r`. -/
def searchChildren (m : Metric α) (q : α) (r dq : Nat) : List (Nat × BKTree α) → List α
  | [] => []
  | (k, t) :: rest =>
    if dq - r ≤ k ∧ k ≤ dq + r then t.search m q r ++ searchChildren m q r dq rest
    else searchChildren m q r dq rest

end

/-- (T6) Phép trừ trên số tự nhiên cho 0 khi `dq < r`, nhưng điều kiện đi xuống ở trên vẫn tương
đương với điều kiện viết bằng phép trừ trên số nguyên như trong mã Python. -/
theorem descend_iff_int (dq r k : Nat) :
    (dq - r ≤ k ∧ k ≤ dq + r) ↔ ((dq : Int) - r ≤ k ∧ (k : Int) ≤ dq + r) := by
  omega

/-- (T6) Tìm trên cây có thể rỗng. -/
def BKTree.searchAll (m : Metric α) (q : α) (r : Nat) : Option (BKTree α) → List α
  | none => []
  | some t => t.search m q r

/-! ## Chèn thêm đúng một từ -/

mutual

/-- (T6) Sau khi chèn `w`, cây có đúng các từ cũ và thêm `w`. -/
theorem BKTree.mem_words_insert (m : Metric α) (w x : α) :
    ∀ t : BKTree α, x ∈ (t.insert m w).words ↔ x = w ∨ x ∈ t.words
  | .node u children => by
    rw [BKTree.insert]
    split
    · next h =>
      obtain rfl := (m.eq_zero_iff w u).mp h
      simp [BKTree.words]
    · simp only [BKTree.words, List.mem_cons, mem_words_insertChild m w x _ children]
      exact or_left_comm

/-- (T6) Phát biểu tương tự cho dãy cây con. -/
theorem mem_words_insertChild (m : Metric α) (w x : α) (k : Nat) :
    ∀ children : List (Nat × BKTree α),
      x ∈ wordsOfChildren (insertChild m w k children) ↔ x = w ∨ x ∈ wordsOfChildren children
  | [] => by simp [insertChild, wordsOfChildren, BKTree.words]
  | (j, t) :: rest => by
    rw [insertChild]
    split
    · simp only [wordsOfChildren, List.mem_append, t.mem_words_insert m w x, or_assoc]
    · simp only [wordsOfChildren, List.mem_append, mem_words_insertChild m w x k rest]
      exact or_left_comm

end

/-! ## Bất biến của cây BK -/

mutual

/-- (T6) Bất biến của cây BK: ở mọi nút, từ nằm trong cây con theo cạnh nhãn `k` cách từ ở nút đó
đúng một khoảng `k`. -/
def BKTree.Valid (m : Metric α) : BKTree α → Prop
  | .node u children => ValidChildren m u children

/-- (T6) Bất biến phát biểu cho dãy cây con của nút chứa từ `u`. -/
def ValidChildren (m : Metric α) (u : α) : List (Nat × BKTree α) → Prop
  | [] => True
  | (k, t) :: rest => (∀ x ∈ t.words, m.dist x u = k) ∧ t.Valid m ∧ ValidChildren m u rest

end

mutual

/-- (T6) Phép chèn giữ nguyên bất biến của cây BK. -/
theorem BKTree.valid_insert (m : Metric α) (w : α) :
    ∀ t : BKTree α, t.Valid m → (t.insert m w).Valid m
  | .node u children, h => by
    rw [BKTree.insert]
    split
    · exact h
    · exact validChildren_insertChild m w u children h

/-- (T6) Phát biểu tương tự cho dãy cây con: `w` được đưa vào đúng cây con theo cạnh nhãn
`d(w, u)`. -/
theorem validChildren_insertChild (m : Metric α) (w u : α) :
    ∀ children : List (Nat × BKTree α),
      ValidChildren m u children → ValidChildren m u (insertChild m w (m.dist w u) children)
  | [], _ => by simp [insertChild, ValidChildren, BKTree.Valid, BKTree.words, wordsOfChildren]
  | (j, t) :: rest, ⟨hlabel, ht, hrest⟩ => by
    rw [insertChild]
    split
    · next hj =>
      refine ⟨fun x hx => ?_, t.valid_insert m w ht, hrest⟩
      rcases (t.mem_words_insert m w x).mp hx with rfl | hx
      · exact hj.symm
      · exact hlabel x hx
    · exact ⟨hlabel, ht, validChildren_insertChild m w u rest hrest⟩

end

/-! ## Tìm kiếm không sót và không thừa -/

/-- (T6) Lý do được phép bỏ qua cây con, suy ra từ bất đẳng thức tam giác: nếu `x` cách `q` không
quá `r` thì nhãn `d(x, u)` của cạnh dẫn tới `x` nằm giữa `d(q, u) - r` và `d(q, u) + r`. -/
theorem Metric.label_in_range (m : Metric α) {q u x : α} {r : Nat} (h : m.dist q x ≤ r) :
    m.dist q u - r ≤ m.dist x u ∧ m.dist x u ≤ m.dist q u + r := by
  have h₁ := m.triangle q x u
  have h₂ := m.triangle x q u
  rw [m.symm x q] at h₂
  omega

mutual

/-- (T6) Trên cây thỏa bất biến, tìm kiếm trả về một từ khi và chỉ khi từ đó có trong cây và cách
`q` không quá `r`. -/
theorem BKTree.mem_search (m : Metric α) (q x : α) (r : Nat) :
    ∀ t : BKTree α, t.Valid m → (x ∈ t.search m q r ↔ x ∈ t.words ∧ m.dist q x ≤ r)
  | .node u children, h => by
    have ih := mem_searchChildren m q x u r children h
    rw [BKTree.search, BKTree.words, List.mem_cons]
    split
    · next hu =>
      rw [List.mem_cons, ih, or_and_right]
      exact or_congr_left ⟨fun e => ⟨e, e ▸ hu⟩, And.left⟩
    · next hu =>
      rw [ih, or_and_right]
      exact (or_iff_right fun ⟨e, hx⟩ => hu (e ▸ hx)).symm

/-- (T6) Phát biểu tương tự cho dãy cây con: những cây con bị bỏ qua không chứa từ nào cần tìm. -/
theorem mem_searchChildren (m : Metric α) (q x u : α) (r : Nat) :
    ∀ children : List (Nat × BKTree α), ValidChildren m u children →
      (x ∈ searchChildren m q r (m.dist q u) children ↔
        x ∈ wordsOfChildren children ∧ m.dist q x ≤ r)
  | [], _ => by simp [searchChildren, wordsOfChildren]
  | (k, t) :: rest, ⟨hlabel, ht, hrest⟩ => by
    have ih := mem_searchChildren m q x u r rest hrest
    rw [searchChildren, wordsOfChildren, List.mem_append, or_and_right]
    split
    · -- Đi xuống cây con `t`.
      rw [List.mem_append, t.mem_search m q x r ht, ih]
    · -- Bỏ qua `t`: nếu `t` chứa từ cần tìm thì nhãn `k` đã nằm trong khoảng cho phép.
      next hk =>
      rw [ih]
      refine (or_iff_right fun ⟨hx, hr⟩ => hk ?_).symm
      exact hlabel x hx ▸ m.label_in_range hr

end

/-! ## Định lý chính -/

/-- (T6) Chèn lần lượt các từ của `ws` vào cây `t` giữ nguyên bất biến, và cây thu được có đúng các
từ của `t` cùng các từ của `ws`. -/
theorem BKTree.insertMany_correct (m : Metric α) (ws : List α) (t : BKTree α) (ht : t.Valid m) :
    (ws.foldl (fun t x => t.insert m x) t).Valid m ∧
      ∀ x, x ∈ (ws.foldl (fun t x => t.insert m x) t).words ↔ x ∈ t.words ∨ x ∈ ws := by
  induction ws generalizing t with
  | nil => simpa using ht
  | cons w ws ih =>
    have ⟨hvalid, hmem⟩ := ih (t.insert m w) (t.valid_insert m w ht)
    refine ⟨hvalid, fun x => (hmem x).trans ?_⟩
    rw [t.mem_words_insert, List.mem_cons, or_assoc]
    exact or_left_comm

/-- (T6, định lý chính) Tìm với bán kính `r` trên cây dựng bằng cách chèn lần lượt các từ của `ws`
trả về từ `x` khi và chỉ khi `x` đã được chèn và cách `q` không quá `r`. -/
theorem BKTree.search_build (m : Metric α) (ws : List α) (q x : α) (r : Nat) :
    x ∈ BKTree.searchAll m q r (BKTree.build m ws) ↔ x ∈ ws ∧ m.dist q x ≤ r := by
  cases ws with
  | nil => simp [BKTree.build, BKTree.searchAll]
  | cons w ws =>
    have ⟨hvalid, hmem⟩ := BKTree.insertMany_correct m ws (.node w []) trivial
    rw [BKTree.build, BKTree.searchAll, BKTree.mem_search m q x r _ hvalid, hmem]
    simp [BKTree.words, wordsOfChildren]

end ViSearch
