import ViSearch.SetOps

/-!
# T3: tối ưu truy vấn Boole để tránh lấy phần bù

Phép NOT lấy phần bù trong tập tài liệu còn sống D, mà D thường rất lớn. Bộ tối ưu biến truy vấn
thành một *kế hoạch* chỉ gồm giao, hợp, hiệu, kèm một *dấu*: dấu `+` nghĩa là kế hoạch tính ra
`[[q]]`, dấu `−` nghĩa là kế hoạch tính ra phần bù `D \ [[q]]`. Nhờ vậy chỉ phải lấy phần bù nhiều
nhất một lần, ở bước cuối.

Tệp này chứng minh:

1. cặp (kế hoạch, dấu) có đúng ngữ nghĩa của truy vấn ban đầu, bằng quy nạp theo cấu trúc truy vấn;
2. chạy kế hoạch bằng ba phép trộn của T1 trên các danh sách tài liệu cho đúng kết quả;
3. giao nhiều tập theo thứ tự nào cũng được cùng một tập, nên có thể giao theo kích thước tăng dần.

Ở đây AND và OR có đúng hai vế; AND, OR nhiều vế được viết lồng nhau. Mã Python cho phép nhiều vế:
nó gộp các vế cùng dấu trong một lượt theo cùng những luật này, gỡ các phép lồng nhau và bỏ vế
trùng. Các bước gộp, gỡ và bỏ trùng ấy dựa vào tính giao hoán, kết hợp và lũy đẳng của giao và hợp;
chúng không nằm trong phần hình thức hóa này nên phải chứng minh riêng.

Tập tài liệu được viết dưới dạng vị từ `Doc → Prop`: `S d` nghĩa là `d ∈ S`.
-/

namespace ViSearch

variable {Term Doc : Type}

/-! ## Truy vấn và ngữ nghĩa -/

/-- (T3) Cây cú pháp của truy vấn Boole trên tập từ `Term`. -/
inductive Query (Term : Type) where
  | term (t : Term)
  | not (q : Query Term)
  | and (q₁ q₂ : Query Term)
  | or (q₁ q₂ : Query Term)

/-- (T3) Ngữ nghĩa `[[q]]`: tập các tài liệu còn sống thỏa truy vấn. `I t d` nghĩa là chỉ mục ghi
nhận tài liệu `d` chứa từ `t`; `D` là tập tài liệu còn sống. Phép NOT là phần bù trong `D`. -/
def Query.denote (I : Term → Doc → Prop) (D : Doc → Prop) : Query Term → Doc → Prop
  | .term t, d => D d ∧ I t d
  | .not q, d => D d ∧ ¬ q.denote I D d
  | .and q₁ q₂, d => q₁.denote I D d ∧ q₂.denote I D d
  | .or q₁ q₂, d => q₁.denote I D d ∨ q₂.denote I D d

/-! ## Kế hoạch và dấu -/

/-- (T3) Kế hoạch thực thi. Kiểu này không có phép lấy phần bù, nên mọi kế hoạch đều chạy được chỉ
bằng ba phép trộn của T1. -/
inductive Plan (Term : Type) where
  | term (t : Term)
  | inter (p₁ p₂ : Plan Term)
  | union (p₁ p₂ : Plan Term)
  | diff (p₁ p₂ : Plan Term)

/-- (T3) Tập tài liệu mà kế hoạch tính ra. Định nghĩa này không nhắc tới `D`, vì kế hoạch chỉ đọc
danh sách tài liệu của các từ. -/
def Plan.denote (I : Term → Doc → Prop) : Plan Term → Doc → Prop
  | .term t, d => I t d
  | .inter p₁ p₂, d => p₁.denote I d ∧ p₂.denote I d
  | .union p₁ p₂, d => p₁.denote I d ∨ p₂.denote I d
  | .diff p₁ p₂, d => p₁.denote I d ∧ ¬ p₂.denote I d

/-- (T3) Dấu của kế hoạch: `pos` (dấu `+`) nghĩa là kế hoạch tính ra chính tập cần tìm, `neg` (dấu
`−`) nghĩa là kế hoạch tính ra phần bù của tập đó. -/
inductive Sign where
  | pos
  | neg

/-- (T3) Kế hoạch kèm dấu, tức kết quả của bộ tối ưu. -/
structure SignedPlan (Term : Type) where
  plan : Plan Term
  sign : Sign

/-- (T3) Tập mà kế hoạch kèm dấu diễn đạt trong tập tài liệu còn sống: với `P` là tập kế hoạch tính
ra, đó là `D ∩ P` nếu dấu `+` và `D \ P` nếu dấu `−`. Khi danh sách của các từ chỉ gồm tài liệu còn
sống thì `D ∩ P` chính là `P`. -/
def SignedPlan.denote (I : Term → Doc → Prop) (D : Doc → Prop) : SignedPlan Term → Doc → Prop
  | ⟨p, .pos⟩, d => D d ∧ p.denote I d
  | ⟨p, .neg⟩, d => D d ∧ ¬ p.denote I d

/-! ## Bộ tối ưu -/

/-- (T3) Luật cho NOT: giữ nguyên kế hoạch, chỉ đổi dấu. -/
def SignedPlan.not : SignedPlan Term → SignedPlan Term
  | ⟨p, .pos⟩ => ⟨p, .neg⟩
  | ⟨p, .neg⟩ => ⟨p, .pos⟩

/-- (T3) Luật cho AND, theo dấu của hai vế. -/
def SignedPlan.and : SignedPlan Term → SignedPlan Term → SignedPlan Term
  | ⟨p₁, .pos⟩, ⟨p₂, .pos⟩ => ⟨.inter p₁ p₂, .pos⟩   -- P₁ ∩ P₂
  | ⟨p₁, .pos⟩, ⟨p₂, .neg⟩ => ⟨.diff p₁ p₂, .pos⟩    -- P₁ ∩ (D \ P₂) = P₁ \ P₂
  | ⟨p₁, .neg⟩, ⟨p₂, .pos⟩ => ⟨.diff p₂ p₁, .pos⟩    -- (D \ P₁) ∩ P₂ = P₂ \ P₁
  | ⟨p₁, .neg⟩, ⟨p₂, .neg⟩ => ⟨.union p₁ p₂, .neg⟩   -- (D \ P₁) ∩ (D \ P₂) = D \ (P₁ ∪ P₂)

/-- (T3) Luật cho OR, theo dấu của hai vế. -/
def SignedPlan.or : SignedPlan Term → SignedPlan Term → SignedPlan Term
  | ⟨p₁, .pos⟩, ⟨p₂, .pos⟩ => ⟨.union p₁ p₂, .pos⟩   -- P₁ ∪ P₂
  | ⟨p₁, .pos⟩, ⟨p₂, .neg⟩ => ⟨.diff p₂ p₁, .neg⟩    -- P₁ ∪ (D \ P₂) = D \ (P₂ \ P₁)
  | ⟨p₁, .neg⟩, ⟨p₂, .pos⟩ => ⟨.diff p₁ p₂, .neg⟩    -- (D \ P₁) ∪ P₂ = D \ (P₁ \ P₂)
  | ⟨p₁, .neg⟩, ⟨p₂, .neg⟩ => ⟨.inter p₁ p₂, .neg⟩   -- (D \ P₁) ∪ (D \ P₂) = D \ (P₁ ∩ P₂)

/-- (T3) Bộ tối ưu, ứng với hàm `optimize` của Python: duyệt cây truy vấn từ dưới lên và áp dụng
luật tương ứng ở mỗi nút. -/
def Query.optimize : Query Term → SignedPlan Term
  | .term t => ⟨.term t, .pos⟩
  | .not q => q.optimize.not
  | .and q₁ q₂ => q₁.optimize.and q₂.optimize
  | .or q₁ q₂ => q₁.optimize.or q₂.optimize

/-! ## Bộ tối ưu bảo toàn ngữ nghĩa -/

section
variable (I : Term → Doc → Prop) (D : Doc → Prop)

/-- (T3) Luật cho NOT đúng: đổi dấu thì được phần bù trong `D`. -/
theorem SignedPlan.denote_not (s : SignedPlan Term) (d : Doc) :
    s.not.denote I D d ↔ D d ∧ ¬ s.denote I D d := by
  obtain ⟨p, _ | _⟩ := s <;> simp only [SignedPlan.not, SignedPlan.denote] <;>
    by_cases D d <;> by_cases p.denote I d <;> simp [*]

/-- (T3) Luật cho AND đúng ở cả bốn trường hợp dấu. -/
theorem SignedPlan.denote_and (s₁ s₂ : SignedPlan Term) (d : Doc) :
    (s₁.and s₂).denote I D d ↔ s₁.denote I D d ∧ s₂.denote I D d := by
  obtain ⟨p₁, _ | _⟩ := s₁ <;> obtain ⟨p₂, _ | _⟩ := s₂ <;>
    simp only [SignedPlan.and, SignedPlan.denote, Plan.denote] <;>
    by_cases D d <;> by_cases p₁.denote I d <;> by_cases p₂.denote I d <;> simp [*]

/-- (T3) Luật cho OR đúng ở cả bốn trường hợp dấu. -/
theorem SignedPlan.denote_or (s₁ s₂ : SignedPlan Term) (d : Doc) :
    (s₁.or s₂).denote I D d ↔ s₁.denote I D d ∨ s₂.denote I D d := by
  obtain ⟨p₁, _ | _⟩ := s₁ <;> obtain ⟨p₂, _ | _⟩ := s₂ <;>
    simp only [SignedPlan.or, SignedPlan.denote, Plan.denote] <;>
    by_cases D d <;> by_cases p₁.denote I d <;> by_cases p₂.denote I d <;> simp [*]

/-- (T3, định lý chính) Bộ tối ưu bảo toàn ngữ nghĩa: với mọi truy vấn `q`, tập mà kế hoạch kèm dấu
diễn đạt đúng bằng `[[q]]`. Chứng minh bằng quy nạp theo cấu trúc của `q`. -/
theorem optimize_correct (q : Query Term) (d : Doc) :
    q.optimize.denote I D d ↔ q.denote I D d := by
  induction q with
  | term t => exact Iff.rfl
  | not q ih => rw [Query.optimize, SignedPlan.denote_not, ih, Query.denote]
  | and q₁ q₂ ih₁ ih₂ => rw [Query.optimize, SignedPlan.denote_and, ih₁, ih₂, Query.denote]
  | or q₁ q₂ ih₁ ih₂ => rw [Query.optimize, SignedPlan.denote_or, ih₁, ih₂, Query.denote]

/-- (T3, định lý chính) Ý nghĩa của dấu, xét trên mọi tài liệu còn sống: nếu dấu là `+` thì kế
hoạch tính ra `[[q]]`, nếu dấu là `−` thì kế hoạch tính ra `D \ [[q]]`. -/
theorem optimize_sign (q : Query Term) (d : Doc) (hd : D d) :
    (q.optimize.sign = .pos → (q.optimize.plan.denote I d ↔ q.denote I D d)) ∧
    (q.optimize.sign = .neg → (q.optimize.plan.denote I d ↔ D d ∧ ¬ q.denote I D d)) := by
  rw [← optimize_correct I D q d]
  obtain ⟨p, _ | _⟩ := q.optimize <;> simp [SignedPlan.denote, hd]

end

/-! ## Chạy kế hoạch bằng ba phép trộn của T1

Phần này nói về cách chạy chỉ dùng ba phép trộn. Để nhanh hơn, `evaluator.py` còn dùng giao nhảy
(`Gallop.lean`), tìm trên danh sách nén (`Compression.lean`) và xâu bit. Hai cách đầu được chứng
minh riêng; xâu bit không nằm trong phần hình thức hóa. -/

open SetOps

/-- (T3) Chạy kế hoạch trên chỉ mục đảo: `post t` là danh sách tài liệu tăng ngặt của từ `t`, mỗi
nút của kế hoạch là một phép trộn của T1. -/
def Plan.run (post : Term → List Int) : Plan Term → List Int
  | .term t => post t
  | .inter p₁ p₂ => intersectMerge (p₁.run post) (p₂.run post)
  | .union p₁ p₂ => unionMerge (p₁.run post) (p₂.run post)
  | .diff p₁ p₂ => differenceMerge (p₁.run post) (p₂.run post)

/-- (T3) Trả lời truy vấn: tối ưu rồi chạy kế hoạch. Danh sách tài liệu còn sống `live` chỉ được
dùng khi dấu là `−`, để lấy phần bù đúng một lần ở bước cuối. -/
def Query.search (post : Term → List Int) (live : List Int) (q : Query Term) : List Int :=
  match q.optimize with
  | ⟨p, .pos⟩ => p.run post
  | ⟨p, .neg⟩ => differenceMerge live (p.run post)

/-- (T3) Chạy kế hoạch cho danh sách tăng ngặt gồm đúng các tài liệu mà kế hoạch diễn đạt. Chứng
minh bằng quy nạp theo cấu trúc kế hoạch, mỗi nút dùng định lý đúng đắn tương ứng của T1. -/
theorem Plan.run_correct {post : Term → List Int} (hpost : ∀ t, Increasing (post t))
    (p : Plan Term) :
    Increasing (p.run post) ∧ ∀ d, d ∈ p.run post ↔ p.denote (fun t d => d ∈ post t) d := by
  induction p with
  | term t => exact ⟨hpost t, fun _ => Iff.rfl⟩
  | inter p₁ p₂ ih₁ ih₂ =>
    have ⟨hinc, hmem⟩ := intersectMerge_correct ih₁.1 ih₂.1
    exact ⟨hinc, fun d => (hmem d).trans (and_congr (ih₁.2 d) (ih₂.2 d))⟩
  | union p₁ p₂ ih₁ ih₂ =>
    have ⟨hinc, hmem⟩ := unionMerge_correct ih₁.1 ih₂.1
    exact ⟨hinc, fun d => (hmem d).trans (or_congr (ih₁.2 d) (ih₂.2 d))⟩
  | diff p₁ p₂ ih₁ ih₂ =>
    have ⟨hinc, hmem⟩ := differenceMerge_correct ih₁.1 ih₂.1
    exact ⟨hinc, fun d => (hmem d).trans (and_congr (ih₁.2 d) (not_congr (ih₂.2 d)))⟩

/-- (T3) Nếu danh sách của mọi từ chỉ gồm tài liệu còn sống thì kế hoạch cũng chỉ tính ra tài liệu
còn sống. -/
theorem Plan.denote_live {I : Term → Doc → Prop} {D : Doc → Prop} (h : ∀ t d, I t d → D d)
    (p : Plan Term) (d : Doc) : p.denote I d → D d := by
  induction p with
  | term t => exact h t d
  | inter p₁ p₂ ih₁ _ => exact fun hd => ih₁ hd.1
  | union p₁ p₂ ih₁ ih₂ => exact fun hd => hd.elim ih₁ ih₂
  | diff p₁ p₂ ih₁ _ => exact fun hd => ih₁ hd.1

/-- (T1 và T3, định lý chính) Tối ưu rồi trộn cho kết quả đúng: khi danh sách của mọi từ tăng ngặt
và chỉ gồm tài liệu còn sống, kết quả là danh sách tăng ngặt gồm đúng các tài liệu của `[[q]]`. -/
theorem search_correct {post : Term → List Int} {live : List Int}
    (hpost : ∀ t, Increasing (post t)) (hlive : Increasing live)
    (hsub : ∀ t, ∀ d ∈ post t, d ∈ live) (q : Query Term) :
    Increasing (q.search post live) ∧
      ∀ d, d ∈ q.search post live ↔ q.denote (fun t d => d ∈ post t) (· ∈ live) d := by
  have hopt := optimize_correct (fun t d => d ∈ post t) (· ∈ live) q
  unfold Query.search
  generalize q.optimize = s at hopt ⊢
  obtain ⟨p, _ | _⟩ := s
  · -- Dấu `+`: kế hoạch đã cho đúng kết quả, không cần tới `live`.
    have ⟨hinc, hmem⟩ := p.run_correct hpost
    refine ⟨hinc, fun d => (hmem d).trans (.trans ?_ (hopt d))⟩
    exact (and_iff_right_of_imp (p.denote_live hsub d)).symm
  · -- Dấu `−`: lấy phần bù của kết quả trong `live`.
    have ⟨hinc, hmem⟩ := p.run_correct hpost
    have ⟨hinc', hmem'⟩ := differenceMerge_correct hlive hinc
    refine ⟨hinc', fun d => (hmem' d).trans (.trans ?_ (hopt d))⟩
    exact and_congr_right' (not_congr (hmem d))

/-! ## Giao nhiều tập theo thứ tự tùy ý -/

/-- (T3) Bắt đầu từ tập `S`, giao lần lượt với từng tập trong danh sách. -/
def interAll (S : Doc → Prop) (sets : List (Doc → Prop)) : Doc → Prop :=
  sets.foldl (fun acc T d => acc d ∧ T d) S

/-- (T3) Một tài liệu thuộc kết quả khi và chỉ khi nó thuộc `S` và thuộc mọi tập trong danh sách. -/
theorem interAll_iff (S : Doc → Prop) (sets : List (Doc → Prop)) (d : Doc) :
    interAll S sets d ↔ S d ∧ ∀ T ∈ sets, T d := by
  induction sets generalizing S with
  | nil => simp [interAll]
  | cons T rest ih =>
    rw [List.forall_mem_cons, ← and_assoc]
    exact ih fun d => S d ∧ T d

/-- (T3, định lý chính) Giao một danh sách tập theo thứ tự nào cũng được cùng một tập. Vì vậy bộ tối
ưu có thể xếp các tập theo kích thước tăng dần. -/
theorem interAll_perm (S : Doc → Prop) {sets₁ sets₂ : List (Doc → Prop)}
    (h : sets₁.Perm sets₂) : interAll S sets₁ = interAll S sets₂ := by
  funext d
  simp only [interAll_iff, h.mem_iff]

/-- (T3) Giao nhiều danh sách tài liệu từ trái sang phải bằng `intersect_merge`. Bộ tối ưu luôn giao
ít nhất một danh sách, nên kết quả của trường hợp rỗng chỉ là quy ước. -/
def intersectAll : List (List Int) → List Int
  | [] => []
  | l :: rest => rest.foldl intersectMerge l

/-- (T3) Giao các danh sách tăng ngặt cho danh sách tăng ngặt gồm đúng các tài liệu có mặt trong mọi
danh sách. -/
theorem intersectAll_correct (l : List Int) (rest : List (List Int))
    (h : ∀ m ∈ l :: rest, Increasing m) :
    Increasing (intersectAll (l :: rest)) ∧
      ∀ d, d ∈ intersectAll (l :: rest) ↔ ∀ m ∈ l :: rest, d ∈ m := by
  induction rest generalizing l with
  | nil => simpa [intersectAll] using h
  | cons m rest ih =>
    have ⟨hl, hm, hrest⟩ : Increasing l ∧ Increasing m ∧ ∀ m ∈ rest, Increasing m := by
      simpa using h
    have ⟨hinc, hmem⟩ := intersectMerge_correct hl hm
    have ⟨hinc', hmem'⟩ := ih (intersectMerge l m) (by simpa using ⟨hinc, hrest⟩)
    refine ⟨hinc', fun d => (hmem' d).trans ?_⟩
    simp only [List.forall_mem_cons, hmem, and_assoc]

/-- (T3, định lý chính) Bản trên danh sách tài liệu: đổi thứ tự các danh sách tăng ngặt không làm
thay đổi kết quả, từng phần tử một. -/
theorem intersectAll_perm {ls₁ ls₂ : List (List Int)} (hperm : ls₁.Perm ls₂)
    (h : ∀ l ∈ ls₁, Increasing l) : intersectAll ls₁ = intersectAll ls₂ := by
  match ls₁, ls₂ with
  | [], ls₂ => rw [hperm.nil_eq]
  | l :: r, [] => rw [hperm.eq_nil]
  | l₁ :: r₁, l₂ :: r₂ =>
    have h₁ := intersectAll_correct l₁ r₁ h
    have h₂ := intersectAll_correct l₂ r₂ fun l hl => h l (hperm.mem_iff.mpr hl)
    refine h₁.1.ext h₂.1 fun d => ?_
    simp only [h₁.2, h₂.2, hperm.mem_iff]

/-- (T3) Hệ quả dùng trong bộ tối ưu: sắp các danh sách theo tiêu chí so sánh `le` bất kỳ, chẳng hạn
theo kích thước ước lượng tăng dần, rồi mới giao thì kết quả không đổi. -/
theorem intersectAll_sort {ls : List (List Int)} (le : List Int → List Int → Bool)
    (h : ∀ l ∈ ls, Increasing l) : intersectAll (ls.mergeSort le) = intersectAll ls :=
  (intersectAll_perm (List.mergeSort_perm ls le).symm h).symm

end ViSearch
