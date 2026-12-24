import ViSearch

/-!
# Trả lời các ca thử do `compare.py` đưa sang

Dòng đầu là `n;d₀₀,d₀₁,…`: bảng khoảng cách của `n` từ. Mỗi dòng sau là một ca, và mô hình trả lời bằng
một dòng:

* `M a;b`: giao, hợp, hiệu của hai dãy số.
* `Q q;D;I₀;I₁;…`: truy vấn `q` viết theo lối tiền tố (`n` là NOT, `a` là AND, `o` là OR, chữ số là từ),
  tập tài liệu `D`, rồi danh sách của từng từ.
* `B w;q;r`: dựng cây BK từ các từ `w`, rồi tìm những từ cách `q` không quá `r`.
-/

open ViSearch ViSearch.SetOps

def numbers (s : String) : List Int := if s.isEmpty then [] else (s.splitOn ",").map String.toInt!

def text (l : List Int) : String := ",".intercalate (l.map toString)

instance : Inhabited (Query Nat × List Char) := ⟨.term 0, []⟩

partial def query : List Char → Query Nat × List Char
  | 'n' :: rest => let (q, rest) := query rest; (.not q, rest)
  | 'a' :: rest => let (p, rest) := query rest; let (q, rest) := query rest; (.and p q, rest)
  | 'o' :: rest => let (p, rest) := query rest; let (q, rest) := query rest; (.or p q, rest)
  | c :: rest => (.term (c.toNat - '0'.toNat), rest)
  | [] => panic! "truy vấn bị cụt"

/-- Ba tiên đề của `Metric` được kiểm bằng cách thử mọi bộ ba từ, nên bảng sai thì không có metric nào. -/
def metric? (n : Nat) (d : Fin n → Fin n → Nat) : Option (Metric (Fin n)) :=
  if h : (∀ x y, d x y = 0 ↔ x = y) ∧ (∀ x y, d x y = d y x) ∧ (∀ x y z, d x z ≤ d x y + d y z)
  then some ⟨d, h.1, h.2.1, h.2.2⟩ else none

def answer {n : Nat} (m : Metric (Fin n)) (kind : Char) (parts : List String) : Option String := do
  let words (s : String) : List (Fin n) :=
    (numbers s).filterMap fun k => if h : k.toNat < n then some ⟨k.toNat, h⟩ else none
  match kind, parts with
  | 'M', [a, b] =>
    let (a, b) := (numbers a, numbers b)
    some s!"{text (intersectMerge a b)};{text (unionMerge a b)};{text (differenceMerge a b)}"
  | 'Q', q :: live :: lists =>
    let lists := lists.map numbers
    some (text ((query q.data).1.search (fun t => lists[t]!) (numbers live)))
  | 'B', [ws, q, r] =>
    let found := BKTree.searchAll m (← (words q).head?) r.toNat! (BKTree.build m (words ws))
    some (text ((found.map fun w => (w.val : Int)).toArray.qsort (· < ·)).toList)
  | _, _ => none

def main : IO UInt32 := do
  let input ← IO.getStdin
  let [n, table] := (← input.getLine).trimRight.splitOn ";" | throw <| IO.userError "thiếu bảng khoảng cách"
  let n := n.toNat!
  let table := (numbers table).toArray
  let some m := metric? n fun x y => table[x.val * n + y.val]!.toNat
    | throw <| IO.userError "bảng khoảng cách không thỏa ba tiên đề"
  repeat
    let line := (← input.getLine).trimRight
    if line.isEmpty then break
    let some reply := answer m line.front ((line.drop 2).splitOn ";")
      | throw <| IO.userError s!"không hiểu ca thử: {line}"
    IO.println reply
  return 0
