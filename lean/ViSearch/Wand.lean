import ViSearch.SetOps

/-!
# T5: WAND trả về đúng k kết quả tốt nhất

Tệp này viết lại bằng Lean vòng lặp `_wand` trong `visearch/core/ranking.py` rồi chứng minh nó cho
cùng kết quả với vét cạn:

1. định nghĩa "k kết quả tốt nhất của một tập" (`IsTop`), chứng minh định nghĩa ấy xác định duy nhất
   một danh sách, và phép xét thêm một kết quả giữ đúng định nghĩa ấy;
2. mô tả con trỏ, ngưỡng, trục; chứng minh tài liệu đứng trước trục hoặc không chứa từ nào của truy
   vấn, hoặc có điểm nhỏ hơn ngưỡng (`pivot_none`, `pivot_some`);
3. chứng minh bất biến của vòng lặp trong một cửa sổ (`loop_correct`), rồi của cả phép tìm khi các
   cửa sổ được xét theo thứ tự bất kỳ (`search_correct`);
4. kết luận WAND và vét cạn trả về cùng một danh sách (`search_eq_exhaustive`).

Trọng số trong mô hình là số tự nhiên, tức là phép cộng không có sai số. Mã Python cộng số thực dấu
phẩy động nên nới các cận trên thêm một phần tỷ để bù sai số làm tròn; phần bù ấy không nằm trong mô
hình.
-/

namespace ViSearch.Wand

/-! ## Kết quả, thứ tự xếp hạng và đống -/

/-- Một kết quả: điểm và số thứ tự của tài liệu. -/
abbrev Hit := Nat × Nat

/-- Quy tắc xếp hạng: điểm cao hơn thì đứng trước, cùng điểm thì tài liệu có số nhỏ hơn đứng
trước. -/
def Better (x y : Hit) : Prop := y.1 < x.1 ∨ x.1 = y.1 ∧ x.2 < y.2

instance (x y : Hit) : Decidable (Better x y) := inferInstanceAs (Decidable (_ ∨ _))

theorem Better.irrefl (x : Hit) : ¬ Better x x := by unfold Better; omega

theorem Better.trans {x y z : Hit} (h₁ : Better x y) (h₂ : Better y z) : Better x z := by
  unfold Better at *; omega

theorem Better.total {x y : Hit} (hne : x ≠ y) (h : ¬ Better x y) : Better y x := by
  have : x.1 ≠ y.1 ∨ x.2 ≠ y.2 := by
    refine Decidable.not_and_iff_or_not_not.mp fun ⟨h₁, h₂⟩ => hne (Prod.ext h₁ h₂)
  unfold Better at *; omega

/-- (T5) `heap` là k kết quả tốt nhất của tập `S`, xếp từ tốt tới kém: nó chỉ gồm phần tử của `S`,
không quá k phần tử, và phần tử nào của `S` bị bỏ ra ngoài thì `heap` đã đủ k phần tử, phần tử nào
cũng tốt hơn nó. -/
structure IsTop (k : Nat) (S : Hit → Prop) (heap : List Hit) : Prop where
  sorted : heap.Pairwise Better
  length_le : heap.length ≤ k
  mem : ∀ x ∈ heap, S x
  rest : ∀ x, S x → x ∉ heap → heap.length = k ∧ ∀ y ∈ heap, Better y x

theorem IsTop.congr {k : Nat} {S T : Hit → Prop} {heap : List Hit} (h : IsTop k S heap)
    (hST : ∀ x, S x ↔ T x) : IsTop k T heap :=
  ⟨h.sorted, h.length_le, fun x hx => (hST x).mp (h.mem x hx),
    fun x hx => h.rest x ((hST x).mpr hx)⟩

theorem IsTop.tail {k : Nat} {S : Hit → Prop} {x : Hit} {heap : List Hit}
    (h : IsTop k S (x :: heap)) : IsTop (k - 1) (fun y => S y ∧ y ≠ x) heap := by
  have hle := h.length_le
  have ⟨hx, hs⟩ := List.pairwise_cons.mp h.sorted
  simp only [List.length_cons] at hle
  refine ⟨hs, by omega, fun y hy => ⟨h.mem y (.tail _ hy), ?_⟩, fun y ⟨hy, hne⟩ hn => ?_⟩
  · rintro rfl; exact Better.irrefl _ (hx _ hy)
  · have := h.rest y hy fun hm => (List.mem_cons.mp hm).elim hne hn
    simp only [List.length_cons] at this
    exact ⟨by omega, fun z hz => this.2 z (.tail _ hz)⟩

/-- (T5) k kết quả tốt nhất của một tập được xác định duy nhất, kể cả thứ tự. -/
theorem IsTop.unique {k : Nat} {S : Hit → Prop} {l₁ l₂ : List Hit} (h₁ : IsTop k S l₁)
    (h₂ : IsTop k S l₂) : l₁ = l₂ := by
  induction l₁ generalizing k S l₂ with
  | nil =>
    cases l₂ with
    | nil => rfl
    | cons y l₂ =>
      have := (h₁.rest y (h₂.mem y (.head _)) (List.not_mem_nil _)).1
      have := h₂.length_le
      simp at *; omega
  | cons x l₁ ih =>
    cases l₂ with
    | nil =>
      have := (h₂.rest x (h₁.mem x (.head _)) (List.not_mem_nil _)).1
      have := h₁.length_le
      simp at *; omega
    | cons y l₂ =>
      -- Phần tử đứng đầu của danh sách này không thể tốt hơn phần tử đứng đầu của danh sách kia.
      have first {x y : Hit} {l l' : List Hit} (h : IsTop k S (x :: l)) (h' : IsTop k S (y :: l')) :
          ¬ Better x y := by
        intro hxy
        have hn : x ∉ y :: l' := by
          intro hm
          rcases List.mem_cons.mp hm with rfl | hm
          · exact Better.irrefl _ hxy
          · exact Better.irrefl _ (hxy.trans ((List.pairwise_cons.mp h'.sorted).1 x hm))
        exact Better.irrefl _ (hxy.trans ((h'.rest x (h.mem x (.head _)) hn).2 y (.head _)))
      have : x = y :=
        Decidable.byContradiction fun hne => first h₂ h₁ (Better.total hne (first h₁ h₂))
      subst this
      exact congrArg _ (ih h₁.tail h₂.tail)

/-- Chèn một kết quả vào danh sách xếp từ tốt tới kém. -/
def insert (x : Hit) : List Hit → List Hit
  | [] => [x]
  | y :: l => if Better x y then x :: y :: l else y :: insert x l

theorem mem_insert {x z : Hit} {l : List Hit} : z ∈ insert x l ↔ z = x ∨ z ∈ l := by
  induction l with
  | nil => simp [insert]
  | cons y l ih =>
    rw [insert]; split
    · simp
    · simp only [List.mem_cons, ih]; exact or_left_comm

theorem length_insert (x : Hit) (l : List Hit) : (insert x l).length = l.length + 1 := by
  induction l with
  | nil => rfl
  | cons y l ih => rw [insert]; split <;> simp [ih]

theorem sorted_insert {x : Hit} {l : List Hit} (h : l.Pairwise Better) (hx : x ∉ l) :
    (insert x l).Pairwise Better := by
  induction l with
  | nil => simp [insert]
  | cons y l ih =>
    have ⟨hy, hl⟩ := List.pairwise_cons.mp h
    rw [insert]; split
    · next hxy =>
      refine List.pairwise_cons.mpr ⟨fun z hz => ?_, h⟩
      rcases List.mem_cons.mp hz with rfl | hz
      · exact hxy
      · exact hxy.trans (hy z hz)
    · next hxy =>
      have hne : x ≠ y := fun e => hx (e ▸ .head _)
      refine List.pairwise_cons.mpr ⟨fun z hz => ?_, ih hl fun h => hx (.tail _ h)⟩
      rcases mem_insert.mp hz with rfl | hz
      · exact Better.total hne hxy
      · exact hy z hz

/-- Xét thêm một kết quả, như hàm `_offer` trong mã Python: chèn vào rồi chỉ giữ k phần tử đầu. Mã
Python giữ k phần tử ấy trong một đống nhị phân; mô hình giữ chúng trong một danh sách đã xếp. -/
def offer (k : Nat) (heap : List Hit) (x : Hit) : List Hit := (insert x heap).take k

theorem IsTop.offer {k : Nat} {S : Hit → Prop} {heap : List Hit} (h : IsTop k S heap) {x : Hit}
    (hx : ¬ S x) : IsTop k (fun y => S y ∨ y = x) (offer k heap x) := by
  have hsorted := sorted_insert h.sorted fun hm => hx (h.mem x hm)
  have hlen := length_insert x heap
  have hsplit := List.take_append_drop k (insert x heap)
  have hcross := (List.pairwise_append.mp (hsplit.symm ▸ hsorted)).2.2
  refine ⟨hsorted.sublist (List.take_sublist ..), List.length_take_le .., fun y hy => ?_, ?_⟩
  · exact (mem_insert.mp (List.mem_of_mem_take hy)).elim .inr fun hy => .inl (h.mem y hy)
  · intro y hy hn
    by_cases hy' : y ∈ insert x heap
    · -- `y` bị đẩy ra khỏi k phần tử đầu.
      rw [← hsplit] at hy'
      have hdrop := (List.mem_append.mp hy').resolve_left hn
      have := List.length_pos_of_mem hdrop
      rw [List.length_drop] at this
      exact ⟨by rw [Wand.offer, List.length_take]; omega, fun z hz => hcross z hz y hdrop⟩
    · -- `y` đã bị bỏ từ trước, khi đống đã đủ k phần tử.
      rw [mem_insert, not_or] at hy'
      have ⟨hk, hbetter⟩ := h.rest y (hy.resolve_right hy'.1) hy'.2
      refine ⟨by rw [Wand.offer, List.length_take]; omega, fun z hz => ?_⟩
      rcases mem_insert.mp (List.mem_of_mem_take hz) with rfl | hz'
      · obtain ⟨u, hu⟩ : ∃ u, u ∈ (insert z heap).drop k := by
          refine List.exists_mem_of_length_pos ?_
          rw [List.length_drop]; omega
        have hzu := hcross z hz u hu
        rcases mem_insert.mp (List.mem_of_mem_drop hu) with rfl | hu
        · exact absurd hzu (Better.irrefl _)
        · exact hzu.trans (hbetter u hu)
      · exact hbetter z hz'

/-- Ngưỡng θ: điểm của kết quả kém nhất trong đống, chỉ có khi đống đã đủ k phần tử. -/
def threshold (k : Nat) (heap : List Hit) : Option Nat :=
  if heap.length = k then heap.getLast?.map (·.1) else none

theorem threshold_spec {k : Nat} {S : Hit → Prop} {heap : List Hit} (h : IsTop k S heap) {t : Nat}
    (ht : threshold k heap = some t) : heap.length = k ∧ ∀ y ∈ heap, t ≤ y.1 := by
  unfold threshold at ht
  split at ht
  · next hk =>
    refine ⟨hk, fun y hy => ?_⟩
    obtain ⟨z, hz, rfl⟩ := Option.map_eq_some'.mp ht
    obtain ⟨l, rfl⟩ := List.getLast?_eq_some_iff.mp hz
    rcases List.mem_append.mp hy with hy | hy
    · have := (List.pairwise_append.mp h.sorted).2.2 y hy z (.head _)
      unfold Better at this; omega
    · rw [List.mem_singleton.mp hy]; exact Nat.le_refl _
  · cases ht

/-- Tổng cận `total` đã đạt ngưỡng chưa. Chưa có ngưỡng thì tổng nào cũng đạt. -/
def reaches (θ : Option Nat) (total : Nat) : Bool := θ.all (· ≤ total)

theorem not_reaches {θ : Option Nat} {total : Nat} (h : ¬ reaches θ total = true) :
    ∃ t, θ = some t ∧ total < t := by
  cases θ with
  | none => simp [reaches] at h
  | some t => exact ⟨t, rfl, by simpa [reaches] using h⟩

/-! ## Danh sách của một từ, con trỏ và điểm -/

/-- Danh sách của một từ: các cặp (tài liệu, trọng số). -/
abbrev Postings := List (Nat × Nat)

/-- Trọng số của tài liệu `d` trong một danh sách, bằng 0 nếu `d` không có mặt. -/
def weight (d : Nat) : Postings → Nat
  | [] => 0
  | (e, x) :: l => if e = d then x else weight d l

/-- Điểm của tài liệu `d`: tổng trọng số của nó trên mọi danh sách. -/
def score (lists : List Postings) (d : Nat) : Nat := (lists.map (weight d)).sum

/-- Tài liệu `d` có mặt trong ít nhất một danh sách. -/
def Present (lists : List Postings) (d : Nat) : Prop := ∃ l ∈ lists, ∃ p ∈ l, p.1 = d

theorem weight_absent {d : Nat} {l : Postings} (h : ∀ p ∈ l, p.1 ≠ d) : weight d l = 0 := by
  induction l with
  | nil => rfl
  | cons p l ih =>
    rw [weight, if_neg (h p (.head _)), ih fun q hq => h q (.tail _ hq)]

theorem weight_le {d b : Nat} {l : Postings} (h : ∀ p ∈ l, p.2 ≤ b) : weight d l ≤ b := by
  induction l with
  | nil => exact Nat.zero_le _
  | cons p l ih =>
    rw [weight]; split
    · exact h p (.head _)
    · exact ih fun q hq => h q (.tail _ hq)

/-- Con trỏ của một từ trong cửa sổ đang xét: cận trên của mọi trọng số, và phần danh sách chưa
đọc. -/
structure Cursor where
  bound : Nat
  rest : Postings

/-- Tài liệu mà con trỏ đang đứng; hết danh sách thì không có. -/
def Cursor.doc (c : Cursor) : Option Nat := c.rest.head?.map (·.1)

/-- Đưa con trỏ tới tài liệu nhỏ nhất không nhỏ hơn `x`, như `_seek` trong mã Python. -/
def Cursor.seek (x : Nat) (c : Cursor) : Cursor := ⟨c.bound, c.rest.dropWhile (·.1 < x)⟩

/-- Phần mà con trỏ góp vào điểm của `d`: chỉ con trỏ đang đứng ở `d` mới góp. -/
def Cursor.here (d : Nat) (c : Cursor) : Nat :=
  match c.rest with
  | [] => 0
  | (e, x) :: _ => if e = d then x else 0

/-- Con trỏ hợp lệ: phần chưa đọc xếp tăng ngặt theo tài liệu và trọng số không vượt quá cận. -/
structure Cursor.Valid (c : Cursor) : Prop where
  sorted : c.rest.Pairwise (·.1 < ·.1)
  bound : ∀ p ∈ c.rest, p.2 ≤ c.bound

theorem mem_seek {x : Nat} {c : Cursor} (hc : c.Valid) {p : Nat × Nat} :
    p ∈ (c.seek x).rest ↔ p ∈ c.rest ∧ x ≤ p.1 := by
  obtain ⟨b, l⟩ := c
  have hs := hc.sorted
  simp only [Cursor.seek] at *
  clear hc
  induction l with
  | nil => simp
  | cons q l ih =>
    have ⟨hq, hl⟩ := List.pairwise_cons.mp hs
    by_cases hx : q.1 < x
    · rw [List.dropWhile_cons_of_pos (by simpa using hx), List.mem_cons]
      refine (ih hl).trans ?_
      constructor
      · exact fun h => ⟨.inr h.1, h.2⟩
      · rintro ⟨rfl | h, h'⟩
        · omega
        · exact ⟨h, h'⟩
    · rw [List.dropWhile_cons_of_neg (by simpa using hx)]
      refine ⟨fun h => ⟨h, ?_⟩, fun h => h.1⟩
      rcases List.mem_cons.mp h with rfl | h
      · omega
      · have := hq p h; omega

theorem Cursor.Valid.seek {c : Cursor} (hc : c.Valid) (x : Nat) : (c.seek x).Valid :=
  ⟨hc.sorted.sublist (List.dropWhile_sublist _), fun p hp => hc.bound p ((mem_seek hc).mp hp).1⟩

/-- Trọng số của các tài liệu từ `x` trở đi không đổi khi con trỏ nhảy tới `x`. -/
theorem weight_seek {x d : Nat} (hd : x ≤ d) (c : Cursor) :
    weight d (c.seek x).rest = weight d c.rest := by
  obtain ⟨b, l⟩ := c
  simp only [Cursor.seek]
  induction l with
  | nil => rfl
  | cons p l ih =>
    by_cases hx : p.1 < x
    · rw [List.dropWhile_cons_of_pos (by simpa using hx), ih, weight, if_neg (by omega)]
    · rw [List.dropWhile_cons_of_neg (by simpa using hx)]

/-- Khi mọi tài liệu chưa đọc đều không nhỏ hơn `d`, chỉ cần nhìn chỗ con trỏ đang đứng là biết
trọng số của `d`. -/
theorem here_eq_weight {d : Nat} {c : Cursor} (hc : c.Valid) (hd : ∀ p ∈ c.rest, d ≤ p.1) :
    c.here d = weight d c.rest := by
  obtain ⟨b, l⟩ := c
  cases l with
  | nil => rfl
  | cons p l =>
    simp only [Cursor.here, weight]
    split
    · rfl
    · next hne =>
      refine (weight_absent fun q hq => ?_).symm
      have := (List.pairwise_cons.mp hc.sorted).1 q hq
      have := hd p (.head _)
      simp only at *; omega

/-! ## Trục -/

/-- Tìm trục trên các con trỏ đã xếp theo tài liệu đang đứng: cộng dồn các cận từ trái sang phải,
dừng ở con trỏ đầu tiên làm tổng đạt ngưỡng và trả về tài liệu của nó. -/
def pivot (θ : Option Nat) : Nat → List Cursor → Option Nat
  | _, [] => none
  | total, c :: cs => match c.doc with
    | none => none
    | some d => if reaches θ (total + c.bound) then some d else pivot θ (total + c.bound) cs

/-- Con trỏ `a` đứng không sau con trỏ `b`; con trỏ đã hết danh sách đứng sau mọi con trỏ khác. -/
def before (a b : Cursor) : Bool :=
  match a.doc, b.doc with
  | _, none => true
  | none, some _ => false
  | some d, some e => d ≤ e

theorem doc_none {c : Cursor} (h : c.doc = none) : c.rest = [] := by
  simpa [Cursor.doc] using h

theorem doc_some {c : Cursor} {d : Nat} (h : c.doc = some d) :
    ∃ x l, c.rest = (d, x) :: l := by
  obtain ⟨p, hp, rfl⟩ := Option.map_eq_some'.mp h
  obtain ⟨l, hl⟩ := List.head?_eq_some_iff.mp hp
  exact ⟨p.2, l, hl⟩

theorem le_of_doc {c : Cursor} (hc : c.Valid) {d : Nat} (h : c.doc = some d) :
    ∀ p ∈ c.rest, d ≤ p.1 := by
  obtain ⟨x, l, hl⟩ := doc_some h
  have hs := hc.sorted
  rw [hl] at hs ⊢
  intro p hp
  rcases List.mem_cons.mp hp with rfl | hp
  · exact Nat.le_refl _
  · exact Nat.le_of_lt ((List.pairwise_cons.mp hs).1 p hp)

/-- Con trỏ đứng sau một con trỏ đang ở `d` chỉ còn những tài liệu từ `d` trở đi. -/
theorem le_of_before {a b : Cursor} (hb : b.Valid) (hab : before a b) {d : Nat}
    (ha : a.doc = some d) : ∀ p ∈ b.rest, d ≤ p.1 := by
  intro p hp
  cases h : b.doc with
  | none => rw [doc_none h] at hp; cases hp
  | some e =>
    have : d ≤ e := by simpa [before, ha, h] using hab
    exact Nat.le_trans this (le_of_doc hb h p hp)

/-- Phần chưa đọc của các con trỏ. -/
def rests (cs : List Cursor) : List Postings := cs.map (·.rest)

theorem present_rests {cs : List Cursor} {d : Nat} :
    Present (rests cs) d ↔ ∃ c ∈ cs, ∃ p ∈ c.rest, p.1 = d := by
  unfold Present rests
  constructor
  · rintro ⟨l, hl, h⟩
    obtain ⟨c, hc, rfl⟩ := List.mem_map.mp hl
    exact ⟨c, hc, h⟩
  · rintro ⟨c, hc, h⟩
    exact ⟨c.rest, List.mem_map_of_mem _ hc, h⟩

theorem score_cons (c : Cursor) (cs : List Cursor) (d : Nat) :
    score (rests (c :: cs)) d = weight d c.rest + score (rests cs) d := by
  simp [score, rests]

theorem score_absent {cs : List Cursor} {d : Nat} (h : ¬ Present (rests cs) d) :
    score (rests cs) d = 0 := by
  induction cs with
  | nil => rfl
  | cons c cs ih =>
    rw [present_rests] at h
    rw [score_cons, weight_absent fun p hp e => h ⟨c, .head _, p, hp, e⟩, ih fun h' => h ?_]
    obtain ⟨c', hc', h'⟩ := present_rests.mp h'
    exact ⟨c', .tail _ hc', h'⟩

/-- Không tìm được trục: mọi tài liệu còn lại hoặc không tồn tại, hoặc có điểm nhỏ hơn ngưỡng. -/
theorem pivot_none {θ : Option Nat} {total : Nat} {cs : List Cursor} (hv : ∀ c ∈ cs, c.Valid)
    (hs : cs.Pairwise (before · ·)) (h : pivot θ total cs = none) (d : Nat) :
    ¬ Present (rests cs) d ∨ ∃ t, θ = some t ∧ total + score (rests cs) d < t := by
  induction cs generalizing total with
  | nil => exact .inl (by simp [Present, rests])
  | cons c cs ih =>
    have ⟨hc, hcs⟩ := List.pairwise_cons.mp hs
    rw [pivot] at h
    split at h
    · next hdoc =>
      -- Con trỏ đầu đã hết danh sách, nên mọi con trỏ sau nó cũng vậy.
      refine .inl fun hp => ?_
      obtain ⟨c', hc', p, hp, _⟩ := present_rests.mp hp
      have : c'.rest = [] := by
        rcases List.mem_cons.mp hc' with rfl | hc'
        · exact doc_none hdoc
        · have := hc c' hc'
          cases h' : c'.doc with
          | none => exact doc_none h'
          | some e => simp [before, hdoc, h'] at this
      rw [this] at hp; cases hp
    · split at h
      · cases h
      · next hr =>
        obtain ⟨t, rfl, ht⟩ := not_reaches hr
        have hw := weight_le (d := d) (hv c (.head _)).bound
        refine .inr ⟨t, rfl, ?_⟩
        rw [score_cons]
        rcases ih (fun c hc => hv c (.tail _ hc)) hcs h with h' | ⟨_, h₁, h₂⟩
        · rw [score_absent h']; omega
        · cases h₁; omega

/-- Tìm được trục ở tài liệu `d`: tài liệu nhỏ hơn `d` hoặc không tồn tại, hoặc có điểm nhỏ hơn
ngưỡng. -/
theorem pivot_some {θ : Option Nat} {total : Nat} {cs : List Cursor} (hv : ∀ c ∈ cs, c.Valid)
    (hs : cs.Pairwise (before · ·)) {d : Nat} (h : pivot θ total cs = some d) {e : Nat}
    (he : e < d) : ¬ Present (rests cs) e ∨ ∃ t, θ = some t ∧ total + score (rests cs) e < t := by
  induction cs generalizing total with
  | nil => cases h
  | cons c cs ih =>
    have ⟨hc, hcs⟩ := List.pairwise_cons.mp hs
    rw [pivot] at h
    split at h
    · cases h
    · next d' hdoc =>
      split at h
      · cases h
        refine .inl fun hpresent => ?_
        obtain ⟨c', hc', p, hp, hpe⟩ := present_rests.mp hpresent
        have : d ≤ p.1 := by
          rcases List.mem_cons.mp hc' with rfl | hc'
          · exact le_of_doc (hv _ (.head _)) hdoc p hp
          · exact le_of_before (hv _ (.tail _ hc')) (hc c' hc') hdoc p hp
        omega
      · next hr =>
        obtain ⟨t, rfl, ht⟩ := not_reaches hr
        have hw := weight_le (d := e) (hv c (.head _)).bound
        refine .inr ⟨t, rfl, ?_⟩
        rw [score_cons]
        rcases ih (fun c hc => hv c (.tail _ hc)) hcs h with h' | ⟨_, h₁, h₂⟩
        · rw [score_absent h']; omega
        · cases h₁; omega

/-- Tài liệu ở trục là tài liệu mà một con trỏ nào đó đang đứng. -/
theorem pivot_mem {θ : Option Nat} {total : Nat} {cs : List Cursor} {d : Nat}
    (h : pivot θ total cs = some d) : ∃ c ∈ cs, c.doc = some d := by
  induction cs generalizing total with
  | nil => cases h
  | cons c cs ih =>
    rw [pivot] at h
    split at h
    · cases h
    · next hdoc =>
      split at h
      · cases h; exact ⟨c, .head _, hdoc⟩
      · obtain ⟨c', hc', h'⟩ := ih h; exact ⟨c', .tail _ hc', h'⟩

/-! ## Vòng lặp WAND trong một cửa sổ -/

/-- Xếp các con trỏ theo tài liệu đang đứng. -/
def order (cs : List Cursor) : List Cursor := cs.mergeSort before

theorem order_perm (cs : List Cursor) : (order cs).Perm cs := List.mergeSort_perm ..

theorem order_sorted (cs : List Cursor) : (order cs).Pairwise (before · ·) := by
  refine List.sorted_mergeSort (le := before) (fun a b c => ?_) (fun a b => ?_) cs
  · unfold before
    cases a.doc <;> cases b.doc <;> cases c.doc <;> simp
    exact Nat.le_trans
  · unfold before
    cases a.doc <;> cases b.doc <;> simp
    exact Nat.le_total ..

/-- Số phần tử chưa đọc của mọi con trỏ. -/
def size (cs : List Cursor) : Nat := (cs.map (·.rest.length)).sum

theorem size_perm {cs cs' : List Cursor} (h : cs.Perm cs') : size cs = size cs' := by
  unfold size
  induction h with
  | nil => rfl
  | cons c _ ih => simp [ih]
  | swap a b l => simp; omega
  | trans _ _ ih₁ ih₂ => exact ih₁.trans ih₂

theorem length_seek_le (x : Nat) (c : Cursor) : (c.seek x).rest.length ≤ c.rest.length :=
  (List.dropWhile_sublist _).length_le

theorem size_seek_le (x : Nat) (cs : List Cursor) : size (cs.map (·.seek x)) ≤ size cs := by
  induction cs with
  | nil => exact Nat.le_refl _
  | cons c cs ih =>
    have := length_seek_le x c
    simp only [size, List.map_cons, List.sum_cons] at *; omega

/-- Có con trỏ đứng trước `x` thì khi nhảy tới `x`, số phần tử chưa đọc giảm. -/
theorem size_seek_lt {x d : Nat} {cs : List Cursor} {c : Cursor} (hc : c ∈ cs)
    (hd : c.doc = some d) (hx : d < x) : size (cs.map (·.seek x)) < size cs := by
  induction cs with
  | nil => cases hc
  | cons c' cs ih =>
    have hle := length_seek_le x c'
    have hle' := size_seek_le x cs
    rcases List.mem_cons.mp hc with rfl | hc
    · obtain ⟨w, l, hl⟩ := doc_some hd
      have : (c.seek x).rest.length < c.rest.length := by
        unfold Cursor.seek
        rw [hl, List.dropWhile_cons_of_pos (by simpa using hx)]
        exact Nat.lt_succ_of_le (List.dropWhile_sublist _).length_le
      simp only [size, List.map_cons, List.sum_cons] at *; omega
    · have := ih hc
      simp only [size, List.map_cons, List.sum_cons] at *; omega

/-- Trạng thái của vòng lặp: đống và các con trỏ. -/
structure State where
  heap : List Hit
  cursors : List Cursor

/-- Một lần lặp của `_wand`, trả về trạng thái mới; `none` khi vòng lặp dừng.

* Xếp các con trỏ rồi tìm trục. Không có trục thì dừng.
* Con trỏ đầu đã ở trục: chấm điểm tài liệu ấy, xét nó cho đống nếu nó chưa bị xóa, rồi đi tiếp.
* Con trỏ đầu đứng trước trục: các tài liệu nhỏ hơn trục không thể vượt ngưỡng, nên đưa mọi con trỏ
  tới trục. Mã Python chỉ gọi `_seek` cho những con trỏ đứng trước trục; với các con trỏ khác, lời
  gọi ấy không làm gì. -/
def step (k : Nat) (live : Nat → Bool) (s : State) : Option State :=
  let cs := order s.cursors
  match pivot (threshold k s.heap) 0 cs with
  | none => none
  | some d =>
    if (cs.head?.bind Cursor.doc).all (d ≤ ·) then
      some ⟨if live d then offer k s.heap ((cs.map (·.here d)).sum, d) else s.heap,
        cs.map (·.seek (d + 1))⟩
    else some ⟨s.heap, cs.map (·.seek d)⟩

theorem step_lt {k : Nat} {live : Nat → Bool} {s s' : State} (h : step k live s = some s') :
    size s'.cursors < size s.cursors := by
  rw [← size_perm (order_perm s.cursors)]
  unfold step at h
  simp only at h
  split at h
  · cases h
  · next d hd =>
    split at h
    · cases h
      obtain ⟨c, hc, hdoc⟩ := pivot_mem hd
      exact size_seek_lt hc hdoc (Nat.lt_succ_self d)
    · next hfirst =>
      cases h
      cases hcs : order s.cursors with
      | nil => rw [hcs] at hfirst; exact absurd rfl hfirst
      | cons c l =>
        rw [hcs] at hfirst
        cases hdoc : c.doc with
        | none => simp [hdoc] at hfirst
        | some e => exact size_seek_lt (.head _) hdoc (by simpa [hdoc] using hfirst)

/-- Chạy vòng lặp tới khi dừng rồi trả về đống. -/
def loop (k : Nat) (live : Nat → Bool) (s : State) : List Hit :=
  match _h : step k live s with
  | none => s.heap
  | some s' => loop k live s'
termination_by size s.cursors
decreasing_by exact step_lt _h

/-! ## Bất biến -/

/-- Dữ liệu của một từ: danh sách, và cận trên của trọng số trong từng cửa sổ. -/
structure Term where
  postings : Postings
  limit : Nat → Nat

/-- `window d` là cửa sổ chứa tài liệu `d`; trong mã Python là `d >> shift`. -/
structure Term.Valid (window : Nat → Nat) (t : Term) : Prop where
  sorted : t.postings.Pairwise (·.1 < ·.1)
  limit : ∀ p ∈ t.postings, p.2 ≤ t.limit (window p.1)

/-- Con trỏ của một từ khi bắt đầu xét cửa sổ `w`. -/
def Term.open (window : Nat → Nat) (w : Nat) (t : Term) : Cursor :=
  ⟨t.limit w, t.postings.filter (window ·.1 = w)⟩

/-- Các kết quả của truy vấn trong những tài liệu thuộc `D`: tài liệu chưa bị xóa và chứa ít nhất
một từ, kèm điểm của nó. -/
def Hits (live : Nat → Bool) (lists : List Postings) (D : Nat → Prop) (x : Hit) : Prop :=
  D x.2 ∧ live x.2 = true ∧ Present lists x.2 ∧ x.1 = score lists x.2

/-- Các con trỏ `cs` mô tả đúng phần chưa xét của cửa sổ `w`, tính từ tài liệu `m`. -/
structure Follows (window : Nat → Nat) (lists : List Postings) (w m : Nat) (cs : List Cursor) :
    Prop where
  valid : ∀ c ∈ cs, c.Valid
  inside : ∀ c ∈ cs, ∀ p ∈ c.rest, window p.1 = w ∧ m ≤ p.1
  score : ∀ d, window d = w → m ≤ d → score (rests cs) d = score lists d
  present : ∀ d, window d = w → m ≤ d → (Present (rests cs) d ↔ Present lists d)

theorem score_perm {cs cs' : List Cursor} (h : cs.Perm cs') (d : Nat) :
    score (rests cs) d = score (rests cs') d := by
  induction h with
  | nil => rfl
  | cons c _ ih => rw [score_cons, score_cons, ih]
  | swap a b l => simp only [score_cons]; omega
  | trans _ _ ih₁ ih₂ => exact ih₁.trans ih₂

theorem present_perm {cs cs' : List Cursor} (h : cs.Perm cs') (d : Nat) :
    Present (rests cs) d ↔ Present (rests cs') d := by
  simp only [present_rests, h.mem_iff]

theorem Follows.perm {window : Nat → Nat} {lists : List Postings} {w m : Nat} {cs cs' : List Cursor}
    (h : Follows window lists w m cs) (hp : cs.Perm cs') : Follows window lists w m cs' :=
  ⟨fun c hc => h.valid c (hp.mem_iff.mpr hc), fun c hc => h.inside c (hp.mem_iff.mpr hc),
    fun d hw hm => (score_perm hp d).symm.trans (h.score d hw hm),
    fun d hw hm => (present_perm hp d).symm.trans (h.present d hw hm)⟩

/-- Đưa mọi con trỏ tới `x` thì chúng mô tả phần còn lại tính từ `x`. -/
theorem Follows.seek {window : Nat → Nat} {lists : List Postings} {w m x : Nat} {cs : List Cursor}
    (h : Follows window lists w m cs) (hx : m ≤ x) :
    Follows window lists w x (cs.map (·.seek x)) := by
  refine ⟨?_, ?_, fun d hw hd => ?_, fun d hw hd => ?_⟩
  · intro c' hc'
    obtain ⟨c, hc, rfl⟩ := List.mem_map.mp hc'
    exact (h.valid c hc).seek x
  · intro c' hc' p hp
    obtain ⟨c, hc, rfl⟩ := List.mem_map.mp hc'
    have ⟨hp, hx⟩ := (mem_seek (h.valid c hc)).mp hp
    exact ⟨(h.inside c hc p hp).1, hx⟩
  · rw [← h.score d hw (Nat.le_trans hx hd)]
    clear h
    induction cs with
    | nil => rfl
    | cons c cs ih => rw [List.map_cons, score_cons, score_cons, ih, weight_seek hd]
  · rw [← h.present d hw (Nat.le_trans hx hd), present_rests, present_rests]
    constructor
    · rintro ⟨c', hc', p, hp, rfl⟩
      obtain ⟨c, hc, rfl⟩ := List.mem_map.mp hc'
      exact ⟨c, hc, p, ((mem_seek (h.valid c hc)).mp hp).1, rfl⟩
    · rintro ⟨c, hc, p, hp, rfl⟩
      exact ⟨c.seek x, List.mem_map_of_mem _ hc, p, (mem_seek (h.valid c hc)).mpr ⟨hp, hd⟩, rfl⟩

/-- (T5) Bỏ qua một nhóm tài liệu mà mỗi tài liệu hoặc không tồn tại, hoặc có điểm nhỏ hơn ngưỡng,
thì đống vẫn là k kết quả tốt nhất. -/
theorem IsTop.skip {k : Nat} {live : Nat → Bool} {lists : List Postings} {D E : Nat → Prop}
    {heap : List Hit} (h : IsTop k (Hits live lists D) heap)
    (hE : ∀ d, E d → ¬ Present lists d ∨ ∃ t, threshold k heap = some t ∧ score lists d < t) :
    IsTop k (Hits live lists fun d => D d ∨ E d) heap := by
  refine ⟨h.sorted, h.length_le, fun x hx => ?_, fun x ⟨hd, hx⟩ hn => ?_⟩
  · have := h.mem x hx; exact ⟨.inl this.1, this.2⟩
  · rcases hd with hd | hd
    · exact h.rest x ⟨hd, hx⟩ hn
    · rcases hE _ hd with ha | ⟨t, ht, hlt⟩
      · exact absurd hx.2.1 ha
      · have ⟨hk, hmin⟩ := threshold_spec h ht
        refine ⟨hk, fun y hy => .inl ?_⟩
        have := hmin y hy
        have := hx.2.2
        omega

/-- (T5) Chấm điểm một tài liệu chưa xét rồi đưa nó cho đống. -/
theorem IsTop.visit {k : Nat} {live : Nat → Bool} {lists : List Postings} {D : Nat → Prop}
    {heap : List Hit} (h : IsTop k (Hits live lists D) heap) {d : Nat} (hd : ¬ D d)
    (hp : Present lists d) :
    IsTop k (Hits live lists fun e => D e ∨ e = d)
      (if live d then Wand.offer k heap (score lists d, d) else heap) := by
  split
  · next hlive =>
    refine (h.offer (x := (score lists d, d)) fun hx => hd hx.1).congr fun x => ?_
    constructor
    · rintro (⟨h₁, h₂⟩ | rfl)
      · exact ⟨.inl h₁, h₂⟩
      · exact ⟨.inr rfl, hlive, hp, rfl⟩
    · rintro ⟨h₁ | h₁, h₂⟩
      · exact .inl ⟨h₁, h₂⟩
      · exact .inr (Prod.ext (h₂.2.2.trans (by rw [h₁])) h₁)
  · next hlive =>
    refine h.congr fun x => ⟨fun ⟨h₁, h₂⟩ => ⟨.inl h₁, h₂⟩, ?_⟩
    rintro ⟨h₁ | h₁, h₂⟩
    · exact ⟨h₁, h₂⟩
    · exact absurd (h₁ ▸ h₂.1) hlive

theorem sum_here {d : Nat} {cs : List Cursor} (hv : ∀ c ∈ cs, c.Valid)
    (hd : ∀ c ∈ cs, ∀ p ∈ c.rest, d ≤ p.1) : (cs.map (·.here d)).sum = score (rests cs) d := by
  induction cs with
  | nil => rfl
  | cons c cs ih =>
    rw [List.map_cons, List.sum_cons, score_cons, here_eq_weight (hv c (.head _)) (hd c (.head _)),
      ih (fun c hc => hv c (.tail _ hc)) fun c hc => hd c (.tail _ hc)]

/-- (T5) Vòng lặp trong một cửa sổ. `Done` là các tài liệu đã xét ở những cửa sổ trước. Bất biến:
đống là k kết quả tốt nhất trong mọi tài liệu của `Done` và mọi tài liệu của cửa sổ này nhỏ hơn `m`;
các con trỏ mô tả phần còn lại của cửa sổ. Khi vòng lặp dừng, cả cửa sổ đã được xét. -/
theorem loop_correct {k : Nat} {live : Nat → Bool} {window : Nat → Nat} {lists : List Postings}
    {w m : Nat} {Done : Nat → Prop} (hDone : ∀ d, Done d → window d ≠ w) {s : State}
    (hcs : Follows window lists w m s.cursors)
    (h : IsTop k (Hits live lists fun d => Done d ∨ window d = w ∧ d < m) s.heap) :
    IsTop k (Hits live lists fun d => Done d ∨ window d = w) (loop k live s) := by
  have hf := hcs.perm (order_perm s.cursors).symm
  have hsorted := order_sorted s.cursors
  rw [loop]
  split
  · next hstep =>
    -- Không có trục: mọi tài liệu còn lại của cửa sổ đều bị bỏ qua.
    unfold step at hstep
    simp only at hstep
    split at hstep
    · next hpivot =>
      refine (h.skip (E := fun d => window d = w ∧ m ≤ d) fun d ⟨hw, hm⟩ => ?_).congr fun x => ?_
      · rw [← hf.score d hw hm, ← hf.present d hw hm]
        simpa using pivot_none hf.valid hsorted hpivot d
      · refine and_congr_left fun _ => ?_
        constructor
        · rintro ((h | h) | h)
          · exact .inl h
          · exact .inr h.1
          · exact .inr h.1
        · rintro (h | h)
          · exact .inl (.inl h)
          · rcases Nat.lt_or_ge x.2 m with hm | hm
            · exact .inl (.inr ⟨h, hm⟩)
            · exact .inr ⟨h, hm⟩
    · split at hstep <;> cases hstep
  · next hstep =>
    have hlt := step_lt hstep
    unfold step at hstep
    simp only at hstep
    split at hstep
    · cases hstep
    · next d hpivot =>
      obtain ⟨c, hc, hdoc⟩ := pivot_mem hpivot
      obtain ⟨y, l, hl⟩ := doc_some hdoc
      have ⟨hdw, hdm⟩ := hf.inside c hc (d, y) (by rw [hl]; exact .head _)
      have hpresent : Present lists d := by
        refine (hf.present d hdw hdm).mp (present_rests.mpr ⟨c, hc, (d, y), ?_, rfl⟩)
        rw [hl]; exact .head _
      -- Các tài liệu nhỏ hơn trục đều bị bỏ qua.
      have hskip : IsTop k (Hits live lists fun e => Done e ∨ window e = w ∧ e < d) s.heap := by
        refine (h.skip (E := fun e => window e = w ∧ m ≤ e ∧ e < d) fun e ⟨hw, hm, he⟩ => ?_).congr
          fun x => ?_
        · rw [← hf.score e hw hm, ← hf.present e hw hm]
          simpa using pivot_some hf.valid hsorted hpivot he
        · refine and_congr_left fun _ => ?_
          constructor
          · rintro ((h | ⟨h, h'⟩) | ⟨h, _, h'⟩)
            · exact .inl h
            · exact .inr ⟨h, Nat.lt_of_lt_of_le h' hdm⟩
            · exact .inr ⟨h, h'⟩
          · rintro (h | ⟨h, h'⟩)
            · exact .inl (.inl h)
            · rcases Nat.lt_or_ge x.2 m with hm | hm
              · exact .inl (.inr ⟨h, hm⟩)
              · exact .inr ⟨h, hm, h'⟩
      split at hstep
      · next hfirst =>
        -- Mọi con trỏ đã ở `d` hoặc sau `d`: chấm điểm `d`.
        cases hstep
        have hge : ∀ c ∈ order s.cursors, ∀ p ∈ c.rest, d ≤ p.1 := by
          cases hcs' : order s.cursors with
          | nil => exact fun _ h => nomatch h
          | cons a l =>
            rw [hcs'] at hfirst hsorted hf
            have hsorted := (List.pairwise_cons.mp hsorted).1
            cases ha : a.doc with
            | none =>
              intro c hc p hp
              have : c.rest = [] := by
                rcases List.mem_cons.mp hc with rfl | hc
                · exact doc_none ha
                · have := hsorted c hc
                  cases h' : c.doc with
                  | none => exact doc_none h'
                  | some e => simp [before, ha, h'] at this
              rw [this] at hp; cases hp
            | some e =>
              have hde : d ≤ e := by simpa [ha] using hfirst
              intro c hc p hp
              refine Nat.le_trans hde ?_
              rcases List.mem_cons.mp hc with rfl | hc
              · exact le_of_doc (hf.valid _ (.head _)) ha p hp
              · exact le_of_before (hf.valid _ (.tail _ hc)) (hsorted c hc) ha p hp
        refine loop_correct hDone (hf.seek (Nat.le_succ_of_le hdm)) ?_
        simp only [sum_here hf.valid hge, hf.score d hdw hdm]
        refine (hskip.visit (fun h => ?_) hpresent).congr fun x => ?_
        · rcases h with h | ⟨_, h⟩
          · exact hDone d h hdw
          · exact Nat.lt_irrefl _ h
        · refine and_congr_left fun _ => ?_
          constructor
          · rintro ((h | ⟨h, h'⟩) | h)
            · exact .inl h
            · exact .inr ⟨h, Nat.lt_succ_of_lt h'⟩
            · exact .inr ⟨h ▸ hdw, h ▸ Nat.lt_succ_self _⟩
          · rintro (h | ⟨h, h'⟩)
            · exact .inl (.inl h)
            · rcases Nat.lt_succ_iff_lt_or_eq.mp h' with h' | h'
              · exact .inl (.inr ⟨h, h'⟩)
              · exact .inr h'
      · cases hstep
        exact loop_correct hDone (hf.seek hdm) hskip
termination_by size s.cursors

/-! ## Cả phép tìm -/

/-- Xét một cửa sổ, như một vòng lặp ngoài của `_wand`: tổng các cận trong cửa sổ nhỏ hơn ngưỡng thì
bỏ qua cả cửa sổ mà không đọc danh sách nào. -/
def visit (k : Nat) (live : Nat → Bool) (heap : List Hit) (cs : List Cursor) : List Hit :=
  if reaches (threshold k heap) (cs.map (·.bound)).sum then loop k live ⟨heap, cs⟩ else heap

/-- (T5) Tìm k kết quả tốt nhất bằng WAND, xét các cửa sổ theo thứ tự cho trước. -/
def search (k : Nat) (live : Nat → Bool) (window : Nat → Nat) (terms : List Term)
    (windows : List Nat) : List Hit :=
  windows.foldl (fun heap w => visit k live heap (terms.map (·.open window w))) []

theorem weight_filter {window : Nat → Nat} {w d : Nat} (hd : window d = w) (l : Postings) :
    weight d (l.filter (window ·.1 = w)) = weight d l := by
  induction l with
  | nil => rfl
  | cons p l ih =>
    by_cases hp : window p.1 = w
    · rw [List.filter_cons_of_pos (by simpa using hp), weight, weight, ih]
    · rw [List.filter_cons_of_neg (by simpa using hp), ih, weight, if_neg]
      exact fun e => hp (by rw [e, hd])

/-- Lúc bắt đầu một cửa sổ, các con trỏ mô tả đúng cả cửa sổ ấy. -/
theorem follows_open {window : Nat → Nat} {terms : List Term} (ht : ∀ t ∈ terms, t.Valid window)
    (w : Nat) :
    Follows window (terms.map (·.postings)) w 0 (terms.map (·.open window w)) := by
  have hmem {t : Term} {p : Nat × Nat} :
      p ∈ (t.open window w).rest ↔ p ∈ t.postings ∧ window p.1 = w := by
    simp [Term.open, List.mem_filter]
  refine ⟨fun c hc => ?_, fun c hc p hp => ?_, fun d hw _ => ?_, fun d hw _ => ?_⟩
  · obtain ⟨t, h, rfl⟩ := List.mem_map.mp hc
    refine ⟨(ht t h).sorted.filter _, fun p hp => ?_⟩
    have ⟨hp, hw⟩ := hmem.mp hp
    exact hw ▸ (ht t h).limit p hp
  · obtain ⟨t, _, rfl⟩ := List.mem_map.mp hc
    exact ⟨(hmem.mp hp).2, Nat.zero_le _⟩
  · clear ht
    induction terms with
    | nil => rfl
    | cons t terms ih =>
      rw [List.map_cons, score_cons, ih, Term.open, weight_filter hw]; simp [score]
  · rw [present_rests]
    constructor
    · rintro ⟨c, hc, p, hp, rfl⟩
      obtain ⟨t, h, rfl⟩ := List.mem_map.mp hc
      exact ⟨_, List.mem_map_of_mem _ h, p, (hmem.mp hp).1, rfl⟩
    · rintro ⟨l, hl, p, hp, rfl⟩
      obtain ⟨t, h, rfl⟩ := List.mem_map.mp hl
      exact ⟨_, List.mem_map_of_mem _ h, p, hmem.mpr ⟨hp, hw⟩, rfl⟩

theorem score_le_bounds {cs : List Cursor} (hv : ∀ c ∈ cs, c.Valid) (d : Nat) :
    score (rests cs) d ≤ (cs.map (·.bound)).sum := by
  induction cs with
  | nil => exact Nat.le_refl _
  | cons c cs ih =>
    have := weight_le (d := d) (hv c (.head _)).bound
    have := ih fun c hc => hv c (.tail _ hc)
    rw [score_cons, List.map_cons, List.sum_cons]; omega

theorem visit_correct {k : Nat} {live : Nat → Bool} {window : Nat → Nat} {terms : List Term}
    (ht : ∀ t ∈ terms, t.Valid window) {w : Nat} {Done : Nat → Prop}
    (hDone : ∀ d, Done d → window d ≠ w) {heap : List Hit}
    (h : IsTop k (Hits live (terms.map (·.postings)) Done) heap) :
    IsTop k (Hits live (terms.map (·.postings)) fun d => Done d ∨ window d = w)
      (visit k live heap (terms.map (·.open window w))) := by
  have hf := follows_open ht w
  unfold visit
  split
  · exact loop_correct hDone hf (h.congr fun x => by simp [Hits])
  · next hr =>
    obtain ⟨t, hθ, hlt⟩ := not_reaches hr
    refine h.skip fun d hw => .inr ⟨t, hθ, ?_⟩
    rw [← hf.score d hw (Nat.zero_le _)]
    exact Nat.lt_of_le_of_lt (score_le_bounds hf.valid d) hlt

/-- (T5) WAND trả về k kết quả tốt nhất trong mọi tài liệu chứa ít nhất một từ của truy vấn, dù các
cửa sổ được xét theo thứ tự nào, miễn là mỗi cửa sổ có dữ liệu được xét đúng một lần. -/
theorem search_correct {k : Nat} {live : Nat → Bool} {window : Nat → Nat} {terms : List Term}
    (ht : ∀ t ∈ terms, t.Valid window) {windows : List Nat} (hnodup : windows.Nodup)
    (hcover : ∀ t ∈ terms, ∀ p ∈ t.postings, window p.1 ∈ windows) :
    IsTop k (Hits live (terms.map (·.postings)) fun _ => True)
      (search k live window terms windows) := by
  have go : ∀ (ws : List Nat) (Done : Nat → Prop) (heap : List Hit), ws.Nodup →
      (∀ w ∈ ws, ∀ d, Done d → window d ≠ w) →
      IsTop k (Hits live (terms.map (·.postings)) Done) heap →
      IsTop k (Hits live (terms.map (·.postings)) fun d => Done d ∨ window d ∈ ws)
        (ws.foldl (fun heap w => visit k live heap (terms.map (·.open window w))) heap) := by
    intro ws
    induction ws with
    | nil => exact fun Done heap _ _ h => h.congr fun x => by simp [Hits]
    | cons w ws ih =>
      intro Done heap hn hd h
      have ⟨hw, hn⟩ := List.nodup_cons.mp hn
      refine (ih _ _ hn (fun w' hw' d hd' => ?_) (visit_correct ht (hd w (.head _)) h)).congr
        fun x => by simp [Hits, or_assoc]
      rcases hd' with hd' | rfl
      · exact hd w' (.tail _ hw') d hd'
      · exact fun e => hw (e ▸ hw')
  have empty : IsTop k (Hits live (terms.map (·.postings)) fun _ => False) [] :=
    ⟨.nil, Nat.zero_le _, fun _ h => (List.not_mem_nil _ h).elim, fun _ h => h.1.elim⟩
  refine (go windows _ [] hnodup (fun _ _ _ h => h.elim) empty).congr fun x => ?_
  constructor
  · exact fun h => ⟨trivial, h.2⟩
  · rintro ⟨_, hlive, hp, hs⟩
    refine ⟨.inr ?_, hlive, hp, hs⟩
    obtain ⟨l, hl, p, hpl, hpx⟩ := hp
    obtain ⟨t, h, rfl⟩ := List.mem_map.mp hl
    exact hpx ▸ hcover t h p hpl

instance (lists : List Postings) (d : Nat) : Decidable (Present lists d) :=
  inferInstanceAs (Decidable (∃ l ∈ lists, ∃ p ∈ l, p.1 = d))

/-- (T5) Vét cạn: chấm điểm mọi tài liệu chứa ít nhất một từ của truy vấn. -/
def exhaustive (k : Nat) (live : Nat → Bool) (lists : List Postings) (n : Nat) : List Hit :=
  (List.range n).foldl (init := []) fun heap d =>
    if Present lists d then if live d then offer k heap (score lists d, d) else heap else heap

theorem exhaustive_correct (k : Nat) (live : Nat → Bool) (lists : List Postings) (n : Nat) :
    IsTop k (Hits live lists (· < n)) (exhaustive k live lists n) := by
  unfold exhaustive
  induction n with
  | zero =>
    exact ⟨.nil, Nat.zero_le _, fun _ h => (List.not_mem_nil _ h).elim,
      fun _ h => (Nat.not_lt_zero _ h.1).elim⟩
  | succ n ih =>
    rw [List.range_succ, List.foldl_append, List.foldl_cons, List.foldl_nil]
    split
    · next hp =>
      refine (ih.visit (Nat.lt_irrefl n) hp).congr fun x => ?_
      exact and_congr_left fun _ => by omega
    · next hp =>
      refine ih.congr fun x => ⟨fun h => ⟨Nat.lt_succ_of_lt h.1, h.2⟩, fun h => ⟨?_, h.2⟩⟩
      refine Nat.lt_of_le_of_ne (Nat.le_of_lt_succ h.1) fun e => hp (e ▸ h.2.2.1)

/-- (Định lý 5.2) WAND và vét cạn trả về cùng một danh sách: cùng tài liệu, cùng điểm, cùng thứ
tự. -/
theorem search_eq_exhaustive {k n : Nat} {live : Nat → Bool} {window : Nat → Nat}
    {terms : List Term} (ht : ∀ t ∈ terms, t.Valid window) {windows : List Nat}
    (hnodup : windows.Nodup)
    (hcover : ∀ t ∈ terms, ∀ p ∈ t.postings, window p.1 ∈ windows ∧ p.1 < n) :
    search k live window terms windows = exhaustive k live (terms.map (·.postings)) n := by
  refine (search_correct ht hnodup fun t h p hp => (hcover t h p hp).1).unique
    ((exhaustive_correct ..).congr fun x => ?_)
  refine ⟨fun h => ⟨trivial, h.2⟩, fun h => ⟨?_, h.2⟩⟩
  obtain ⟨l, hl, p, hpl, hpx⟩ := h.2.2.1
  obtain ⟨t, h, rfl⟩ := List.mem_map.mp hl
  exact hpx ▸ (hcover t h p hpl).2

end ViSearch.Wand
