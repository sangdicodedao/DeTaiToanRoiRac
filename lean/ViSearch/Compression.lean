import ViSearch.Gallop

/-!
# T4: nén danh sách bằng Elias–Fano và VByte

Với Elias–Fano (`visearch/core/elias_fano.py`), tệp này chứng minh ba điều:

1. số bit của mã không vượt quá 2n + n⌈log₂(u/n)⌉ - 1 (`bits_le`, Định lý 4.1), và phần cao viết vừa
   trong số bit dành cho nó (`length_unary_le`);
2. giải nén cho lại đúng dãy ban đầu (`decode_encode`);
3. thuật toán tìm trên dữ liệu nén trả về đúng chỉ số của phần tử nhỏ nhất không nhỏ hơn x
   (`nextGeq_correct`, phần tính đúng của Mệnh đề 4.2).

Với VByte (`visearch/core/vbyte.py`), giải nén cũng cho lại đúng dãy ban đầu (`decode_encode`), và
số byte của mỗi số được tính chính xác (`length_write_le_iff`, Mệnh đề 4.3).

Xâu bit được mô tả bằng danh sách `Bool`. Cách xếp bit vào từ máy 64 bit và thư mục phụ dùng để nhảy
nhanh trên phần cao không nằm trong mô hình.
-/

namespace ViSearch

/-! ## Đếm trên dãy đã xếp -/

/-- Trên dãy mà tính chất `P` đúng ở một đoạn đầu rồi sai từ đó trở đi, số phần tử có tính chất `P`
cũng là độ dài của đoạn đầu ấy. -/
theorem lt_countP_iff {α : Type} {P : α → Bool} {l : List α}
    (h : l.Pairwise fun x y => P y = true → P x = true) {i : Nat} (hi : i < l.length) :
    i < l.countP P ↔ P l[i] = true := by
  induction l generalizing i with
  | nil => simp at hi
  | cons x l ih =>
    have ⟨hx, hl⟩ := List.pairwise_cons.mp h
    by_cases hP : P x = true
    · rw [List.countP_cons_of_pos _ _ hP]
      cases i with
      | zero => simpa using hP
      | succ i => simpa using ih hl (by simpa using hi)
    · have h0 : l.countP P = 0 := List.countP_eq_zero.mpr fun y hy hPy => hP (hx y hy hPy)
      rw [List.countP_cons_of_neg _ _ hP, h0]
      cases i with
      | zero => simpa using hP
      | succ i =>
        have hi : i < l.length := by simpa using hi
        have : ¬ P l[i] = true := fun h => hP (hx _ (List.getElem_mem hi) h)
        simpa using this

namespace EliasFano

/-! ## Số bit -/

/-- Số bit của mỗi phần thấp: `l` lớn nhất thỏa n · 2^l ≤ u, tức ⌊log₂(u/n)⌋, tính bằng vòng lặp như
`ef_low_width`. -/
def lowWidth (n u : Nat) (l : Nat := 0) : Nat :=
  if 0 < n ∧ n * 2 ^ (l + 1) ≤ u then lowWidth n u (l + 1) else l
termination_by u - n * 2 ^ l
decreasing_by
  next h =>
  have := Nat.mul_pos h.1 (Nat.two_pow_pos l)
  have := h.2
  simp only [Nat.pow_succ, ← Nat.mul_assoc] at *
  omega

theorem lowWidth_spec {n u l : Nat} (hn : 0 < n) (hl : n * 2 ^ l ≤ u) :
    n * 2 ^ lowWidth n u l ≤ u ∧ u < n * 2 ^ (lowWidth n u l + 1) := by
  rw [lowWidth]
  split
  · next h => exact lowWidth_spec hn h.2
  · next h => exact ⟨hl, Nat.lt_of_not_le fun h' => h ⟨hn, h'⟩⟩
termination_by u - n * 2 ^ l
decreasing_by
  next h =>
  have := Nat.mul_pos hn (Nat.two_pow_pos l)
  have := h.2
  simp only [Nat.pow_succ, ← Nat.mul_assoc] at *
  omega

/-- Số bit của mã: n phần thấp, và phần cao dài n + ⌊(u - 1) / 2^l⌋ bit. -/
def bits (n u : Nat) : Nat := n * lowWidth n u + (n + (u - 1) / 2 ^ lowWidth n u)

/-- (Định lý 4.1) Với mọi `c` thỏa u ≤ n · 2^c, số bit không vượt quá 2n + nc - 1. Số `c` nhỏ nhất
như vậy là ⌈log₂(u/n)⌉. -/
theorem bits_le {n u c : Nat} (hn : 0 < n) (hu : n ≤ u) (hc : u ≤ n * 2 ^ c) :
    bits n u ≤ 2 * n + n * c - 1 := by
  have ⟨h₁, h₂⟩ := lowWidth_spec (u := u) (l := 0) hn (by simpa using hu)
  unfold bits
  generalize lowWidth n u = l at *
  have hpos := Nat.two_pow_pos l
  have hlc : l ≤ c := by
    have : 2 ^ l ≤ 2 ^ c := Nat.le_of_mul_le_mul_left (Nat.le_trans h₁ hc) hn
    exact (Nat.pow_le_pow_iff_right (by decide)).mp this
  rcases Nat.lt_or_eq_of_le hlc with hlt | rfl
  · have hhigh : (u - 1) / 2 ^ l < 2 * n := by
      rw [Nat.div_lt_iff_lt_mul hpos]
      rw [Nat.pow_succ, ← Nat.mul_assoc] at h₂
      rw [Nat.mul_assoc, Nat.mul_comm]; omega
    have : n * (l + 1) ≤ n * c := Nat.mul_le_mul_left n hlt
    rw [Nat.mul_succ] at this
    omega
  · have hhigh : (u - 1) / 2 ^ l < n := by
      rw [Nat.div_lt_iff_lt_mul hpos]
      have := Nat.mul_pos hn hpos
      omega
    omega

/-! ## Phần cao và phần thấp -/

/-- Số lớn hơn thì phần cao không nhỏ hơn. -/
theorem high_mono (l : Nat) {x y : Nat} (h : x ≤ y) : x / 2 ^ l ≤ y / 2 ^ l :=
  (Nat.le_div_iff_mul_le (Nat.two_pow_pos l)).mpr (Nat.le_trans (Nat.div_mul_le_self ..) h)

/-- Phần cao viết đơn phân: ngay trước bit 1 của mỗi phần tử có tổng cộng `x / 2^l` bit 0. `z` là số
bit 0 đã viết. -/
def unary (l : Nat) : Nat → List Nat → List Bool
  | _, [] => []
  | z, x :: xs => List.replicate (x / 2 ^ l - z) false ++ true :: unary l (x / 2 ^ l) xs

/-- Phần thấp: `l` bit cuối của từng số. -/
def lows (l : Nat) (xs : List Nat) : List Nat := xs.map (· % 2 ^ l)

/-- Giải nén: mỗi bit 1 của phần cao cho một phần tử, có phần cao là số bit 0 đứng trước nó. -/
def decode (l : Nat) : Nat → List Bool → List Nat → List Nat
  | _, [], _ => []
  | z, false :: bits, ls => decode l (z + 1) bits ls
  | _, true :: _, [] => []
  | z, true :: bits, r :: ls => (z * 2 ^ l + r) :: decode l z bits ls

theorem decode_zeros (l z k : Nat) (bits : List Bool) (ls : List Nat) :
    decode l z (List.replicate k false ++ bits) ls = decode l (z + k) bits ls := by
  induction k generalizing z with
  | zero => rfl
  | succ k ih =>
    rw [List.replicate_succ, List.cons_append, decode, ih, Nat.add_right_comm, Nat.add_assoc]

/-- Dãy không giảm mà mọi phần cao từ `z` trở lên. -/
def From (l z : Nat) (xs : List Nat) : Prop := xs.Pairwise (· ≤ ·) ∧ ∀ x ∈ xs, z ≤ x / 2 ^ l

theorem From.tail {l z x : Nat} {xs : List Nat} (h : From l z (x :: xs)) :
    From l (x / 2 ^ l) xs := by
  have ⟨hx, hxs⟩ := List.pairwise_cons.mp h.1
  exact ⟨hxs, fun y hy => high_mono l (hx y hy)⟩

/-- Giải nén phần cao cùng phần thấp cho lại đúng dãy, kể cả khi phần cao còn thừa bit 0 ở cuối. -/
theorem decode_encode {l z : Nat} {xs : List Nat} (h : From l z xs) (k : Nat) :
    decode l z (unary l z xs ++ List.replicate k false) (lows l xs) = xs := by
  induction xs generalizing z with
  | nil =>
    rw [unary, List.nil_append, ← List.append_nil (List.replicate k false), decode_zeros]; rfl
  | cons x xs ih =>
    have hz := h.2 x (.head _)
    rw [unary, List.append_assoc, decode_zeros, List.cons_append, lows, List.map_cons, decode,
      Nat.add_sub_cancel' hz]
    refine List.cons_eq_cons.mpr ⟨?_, ih h.tail⟩
    rw [Nat.mul_comm]; exact Nat.div_add_mod ..

/-- Phần cao của n số nhỏ hơn u dài không quá n + ⌊(u - 1) / 2^l⌋ bit. -/
theorem length_unary_le {l z u : Nat} {xs : List Nat} (h : From l z xs) (hu : ∀ x ∈ xs, x < u)
    (hz : z ≤ (u - 1) / 2 ^ l) : (unary l z xs).length + z ≤ xs.length + (u - 1) / 2 ^ l := by
  induction xs generalizing z with
  | nil => simpa [unary] using hz
  | cons x xs ih =>
    have hxz := h.2 x (.head _)
    have hx : x / 2 ^ l ≤ (u - 1) / 2 ^ l :=
      high_mono l (Nat.le_sub_one_of_lt (hu x (.head _)))
    have := ih h.tail (fun y hy => hu y (.tail _ hy)) hx
    simp only [unary, List.length_append, List.length_replicate, List.length_cons] at *
    omega

/-! ## Tìm trên dữ liệu nén -/

/-- Số bit 1 đứng trước bit 0 thứ `h`; bằng số bit 1 của cả xâu nếu xâu không đủ `h` bit 0. -/
def count : Nat → List Bool → Nat
  | 0, _ => 0
  | _ + 1, [] => 0
  | h + 1, true :: bits => count (h + 1) bits + 1
  | h + 1, false :: bits => count h bits

theorem count_zeros (h k : Nat) (bits : List Bool) :
    count h (List.replicate k false ++ bits) = count (h - k) bits := by
  induction k generalizing h with
  | zero => rfl
  | succ k ih =>
    rw [List.replicate_succ, List.cons_append]
    cases h with
    | zero => rw [Nat.zero_sub, count, count]
    | succ h => rw [count, ih, Nat.succ_sub_succ]

/-- `count h` là số phần tử có phần cao nhỏ hơn `h`. -/
theorem count_unary {l z h k : Nat} {xs : List Nat} (hxs : From l z xs) :
    count h (unary l z xs ++ List.replicate k false) = xs.countP (· / 2 ^ l < z + h) := by
  induction xs generalizing z h with
  | nil =>
    rw [unary, List.nil_append, ← List.append_nil (List.replicate k false), count_zeros]
    cases h - k <;> rfl
  | cons x xs ih =>
    have hz := hxs.2 x (.head _)
    rw [unary, List.append_assoc, count_zeros, List.cons_append]
    cases hk : h - (x / 2 ^ l - z) with
    | zero =>
      -- Mọi phần tử có phần cao từ `z + h` trở lên.
      rw [count, List.countP_eq_zero.mpr]
      intro y hy
      rcases List.mem_cons.mp hy with rfl | hy
      · simp; omega
      · have := hxs.tail.2 y hy; simp; omega
    | succ d =>
      rw [count, ih hxs.tail, List.countP_cons_of_pos _ _ (by simp; omega),
        show x / 2 ^ l + (d + 1) = z + h by omega]

/-- Thuật toán 4.1: hai lần đếm cho nhóm phần tử có cùng phần cao với `x`, rồi tìm nhị phân theo
phần thấp trong nhóm. -/
def nextGeq (l : Nat) (bits : List Bool) (ls : List Nat) (x : Nat) : Nat :=
  (Gallop.bisect (fun i => ls.getD i 0 < x % 2 ^ l) (count (x / 2 ^ l) bits)
    (count (x / 2 ^ l + 1) bits)).1

/-- So hai số bằng cách so phần cao rồi so phần thấp. -/
theorem lt_iff_parts (l y x : Nat) :
    y < x ↔ y / 2 ^ l < x / 2 ^ l ∨ y / 2 ^ l = x / 2 ^ l ∧ y % 2 ^ l < x % 2 ^ l := by
  have hy := Nat.div_add_mod y (2 ^ l)
  have hx := Nat.div_add_mod x (2 ^ l)
  have hyl := Nat.mod_lt y (Nat.two_pow_pos l)
  have hxl := Nat.mod_lt x (Nat.two_pow_pos l)
  generalize y / 2 ^ l = a at *
  generalize x / 2 ^ l = b at *
  generalize y % 2 ^ l = r at *
  generalize x % 2 ^ l = s at *
  generalize 2 ^ l = m at *
  rcases Nat.lt_trichotomy a b with h | rfl | h
  · have : m * (a + 1) ≤ m * b := Nat.mul_le_mul_left m h
    rw [Nat.mul_succ] at this; omega
  · omega
  · have : m * (b + 1) ≤ m * a := Nat.mul_le_mul_left m h
    rw [Nat.mul_succ] at this; omega

/-- (Mệnh đề 4.2, tính đúng) Tìm trên dữ liệu nén trả về số phần tử nhỏ hơn `x`, tức là chỉ số của
phần tử nhỏ nhất không nhỏ hơn `x`, hoặc `n` nếu không có. -/
theorem nextGeq_correct {l : Nat} {xs : List Nat} (hxs : xs.Pairwise (· ≤ ·)) (k x : Nat) :
    nextGeq l (unary l 0 xs ++ List.replicate k false) (lows l xs) x = xs.countP (· < x) := by
  have hfrom : From l 0 xs := ⟨hxs, fun _ _ => Nat.zero_le _⟩
  -- Hai cách đếm theo phần cao, và cách đếm cần tìm, đều là độ dài của một đoạn đầu.
  have hhigh (b : Nat) {i : Nat} (hi : i < xs.length) :
      i < xs.countP (· / 2 ^ l < b) ↔ xs[i] / 2 ^ l < b := by
    rw [lt_countP_iff (hxs.imp fun {y z} hyz h => ?_) hi]
    · simp
    · have := high_mono l hyz
      simp only [decide_eq_true_eq] at *; omega
  have hless {i : Nat} (hi : i < xs.length) : i < xs.countP (· < x) ↔ xs[i] < x := by
    rw [lt_countP_iff (hxs.imp fun {y z} hyz h => ?_) hi]
    · simp
    · simp only [decide_eq_true_eq] at *; omega
  have hget {i : Nat} (hi : i < xs.length) : (lows l xs).getD i 0 = xs[i] % 2 ^ l := by
    rw [List.getD_eq_getElem?_getD, lows, List.getElem?_map, List.getElem?_eq_getElem hi]; rfl
  rw [nextGeq, count_unary hfrom, count_unary hfrom, Nat.zero_add, Nat.zero_add]
  have hlen := List.countP_le_length (p := (· / 2 ^ l < x / 2 ^ l + 1)) (l := xs)
  have hlen' := List.countP_le_length (p := (· < x)) (l := xs)
  have hle : xs.countP (· / 2 ^ l < x / 2 ^ l) ≤ xs.countP (· / 2 ^ l < x / 2 ^ l + 1) :=
    List.countP_mono_left fun y _ h => by simp only [decide_eq_true_eq] at *; omega
  have hfound := Gallop.bisect_correct (less := fun i => (lows l xs).getD i 0 < x % 2 ^ l) hle
    fun i j hi hij hj h => by
      have hjn : j < xs.length := Nat.lt_of_lt_of_le hj hlen
      have hin := Nat.lt_trans hij hjn
      have h₁ := mt (hhigh _ hin).mpr (Nat.not_lt.mpr hi)
      have h₂ := (hhigh _ hjn).mp hj
      have h₃ := List.pairwise_iff_getElem.mp hxs i j hin hjn hij
      have h₄ := high_mono l h₃
      have h₅ := mt (lt_iff_parts l xs[j] xs[i]).mpr (Nat.not_lt.mpr h₃)
      simp only [hget hin, hget hjn, decide_eq_true_eq] at *
      omega
  generalize (Gallop.bisect _ _ _).1 = j at hfound
  have ⟨h₁, h₂, h₃, h₄⟩ := hfound
  refine Nat.le_antisymm (Nat.le_of_not_lt fun h => ?_) (Nat.le_of_not_lt fun h => ?_)
  · -- Phần tử đứng ở chỗ `countP` nằm trước `j` nên phải nhỏ hơn `x`.
    have hn : xs.countP (· < x) < xs.length := by omega
    refine absurd ((hless hn).mpr ?_) (Nat.lt_irrefl _)
    rw [lt_iff_parts l]
    rcases Nat.lt_or_ge (xs.countP (· < x)) (xs.countP (· / 2 ^ l < x / 2 ^ l)) with h' | h'
    · exact .inl ((hhigh _ hn).mp h')
    · have := h₃ _ h' h
      have := (hhigh (x / 2 ^ l + 1) hn).mp (by omega)
      simp only [hget hn, decide_eq_true_eq] at *
      omega
  · -- Phần tử thứ `j` nhỏ hơn `x` thì phép tìm đã không dừng ở `j`.
    have hn : j < xs.length := by omega
    have hlt := (hless hn).mp h
    rw [lt_iff_parts l] at hlt
    have hj : j < xs.countP (· / 2 ^ l < x / 2 ^ l + 1) := (hhigh _ hn).mpr (by omega)
    have h₄ := h₄ hj
    have := mt (hhigh (x / 2 ^ l) hn).mpr (Nat.not_lt.mpr h₁)
    simp only [hget hn, decide_eq_false_iff_not] at *
    omega

end EliasFano

namespace VByte

/-! ## VByte -/

/-- Viết một số theo cơ số 128, chữ số thấp trước; byte nào chưa phải byte cuối thì được cộng 128,
tức là có bit cao nhất bằng 1. -/
def write (v : Nat) : List Nat :=
  if v < 128 then [v] else (v % 128 + 128) :: write (v / 128)

/-- Đọc một số; trả về số ấy và phần còn lại của dãy byte. -/
def read : List Nat → Nat × List Nat
  | [] => (0, [])
  | byte :: bytes =>
    if byte < 128 then (byte, bytes)
    else
      let (v, rest) := read bytes
      (byte - 128 + 128 * v, rest)

/-- Đọc ngay sau khi viết cho lại đúng số ấy, và dừng đúng chỗ bắt đầu của số tiếp theo. -/
theorem read_write (v : Nat) (rest : List Nat) : read (write v ++ rest) = (v, rest) := by
  rw [write]
  split
  · next h => rw [List.singleton_append, read, if_pos h]
  · next h =>
    rw [List.cons_append, read, if_neg (by omega), read_write (v / 128) rest]
    dsimp only
    rw [Nat.add_sub_cancel, Nat.mod_add_div]
termination_by v
decreasing_by omega

/-- (Mệnh đề 4.3) Số `v` cần không quá `c` byte khi và chỉ khi v < 128^c, tức là cần đúng max(1,
⌈log₁₂₈(v + 1)⌉) byte. -/
theorem length_write_le_iff (v : Nat) {c : Nat} (hc : 0 < c) :
    (write v).length ≤ c ↔ v < 128 ^ c := by
  obtain ⟨c, rfl⟩ : ∃ d, c = d + 1 := ⟨c - 1, by omega⟩
  have hpos : 0 < 128 ^ c := Nat.pos_pow_of_pos c (by decide)
  rw [write, Nat.pow_succ]
  split
  · next h => simp only [List.length_singleton]; omega
  · next h =>
    rw [List.length_cons, Nat.succ_le_succ_iff, ← Nat.div_lt_iff_lt_mul (by decide)]
    rcases Nat.eq_zero_or_pos c with rfl | hc
    · have : 0 < (write (v / 128)).length := by rw [write]; split <;> simp
      simp only [Nat.pow_zero]; omega
    · exact length_write_le_iff (v / 128) hc
termination_by v
decreasing_by omega

/-- Mã của một dãy tăng ngặt: viết lần lượt các khoảng cách. `next` là số nhỏ nhất mà phần tử tiếp
theo có thể nhận, ban đầu bằng 0. -/
def encode : Nat → List Nat → List Nat
  | _, [] => []
  | next, x :: xs => write (x - next) ++ encode (x + 1) xs

/-- Giải nén `n` phần tử. -/
def decode : Nat → Nat → List Nat → List Nat
  | 0, _, _ => []
  | n + 1, next, bytes =>
    let (gap, rest) := read bytes
    (next + gap) :: decode n (next + gap + 1) rest

/-- (Mệnh đề 4.3) Giải nén VByte cho lại đúng dãy ban đầu. -/
theorem decode_encode {next : Nat} {xs : List Nat} (h : xs.Pairwise (· < ·))
    (hnext : ∀ x ∈ xs, next ≤ x) : decode xs.length next (encode next xs) = xs := by
  induction xs generalizing next with
  | nil => rfl
  | cons x xs ih =>
    have ⟨hx, hxs⟩ := List.pairwise_cons.mp h
    rw [List.length_cons, encode, decode, read_write]
    dsimp only
    rw [Nat.add_sub_cancel' (hnext x (.head _)), ih hxs hx]

end VByte

end ViSearch
