import ViSearch

/-!
# Trả lời các ca thử do `compare.py` đưa sang

Mỗi dòng là một ca: một chữ cái cho biết loại ca, rồi các phần cách nhau bằng `;`. Mô hình trả lời
bằng một dòng. Dãy số viết cách nhau bằng dấu phẩy; mỗi từ là dãy mã chữ của nó.

* `M a;b`: giao, hợp, hiệu của hai dãy số, rồi giao nhảy và số phép so sánh của nó.
* `S n;a;b;c;x`: ba tập con của {0, …, n - 1}. Trả lời các từ máy của xâu bit `a`; `a` đọc ra từ xâu
  bit; giao, hợp, hiệu của `a` và `b`; hợp của cả ba; mỗi số trong `x` có thuộc `a` không.
* `C p;t₀;t₁;…`: những chỗ cụm từ `p` khớp trong các tài liệu `t`, mỗi chỗ gồm số thứ tự tài liệu và
  vị trí. Các chỗ của cụm từ cách nhau bằng `|`, mỗi chỗ là dãy những từ được chấp nhận.
* `Q q;D;I₀;I₁;…`: truy vấn `q` viết theo lối tiền tố (`n` là NOT, `a` là AND, `o` là OR, chữ số là
  từ), tập tài liệu `D`, rồi danh sách của từng từ.
* `E u;a;x`: xâu bit Elias–Fano của dãy `a` trong tập nền [0, u); chỗ tìm được của từng số trong
  `x`; các byte VByte của `a`.
* `W k;D;p₀;p₁;…`: `k` kết quả tốt nhất trong tập tài liệu `D`; danh sách của mỗi từ gồm các cặp số
  hiệu tài liệu và phần điểm, viết liền nhau.
* `L a;b`: khoảng cách giữa hai từ, tính theo nửa đơn vị.
* `B r;q;w₀;w₁;…`: dựng cây BK từ các từ `w`, rồi tìm những từ cách `q` không quá `r`.
* `F h;m;w₀;w₁;…`: những từ khớp mẫu `m` trong từ điển `w`; các mảnh của mẫu cách nhau bằng `|`, và
  `h` là một số lớn hơn mọi mã chữ.
-/

open ViSearch ViSearch.SetOps

def numbers (s : String) : List Int := if s.isEmpty then [] else (s.splitOn ",").map String.toInt!

def naturals (s : String) : List Nat := (numbers s).map Int.toNat

def text {α : Type} [ToString α] (l : List α) : String := ",".intercalate (l.map toString)

def increasing (l : List Nat) : List Nat := (l.toArray.qsort (· < ·)).toList.eraseDups

instance : Inhabited (Query Nat × List Char) := ⟨.term 0, []⟩

partial def query : List Char → Query Nat × List Char
  | 'n' :: rest => let (q, rest) := query rest; (.not q, rest)
  | 'a' :: rest => let (p, rest) := query rest; let (q, rest) := query rest; (.and p q, rest)
  | 'o' :: rest => let (p, rest) := query rest; let (q, rest) := query rest; (.or p q, rest)
  | c :: rest => (.term (c.toNat - '0'.toNat), rest)
  | [] => panic! "truy vấn bị cụt"

def merges (a b : List Int) : List (List Int) :=
  let array := b.toArray
  [intersectMerge a b, unionMerge a b, differenceMerge a b,
    Gallop.intersect (array.getD · 0) array.size a 0,
    [Gallop.comparisons (array.getD · 0) array.size a 0]]

def bitsets (n : Nat) (a b c : List Int) (x : List Nat) : List String :=
  let (u, v) := (BitSet.ofList n a, BitSet.ofList n b)
  let both (op : BitSet.Word → BitSet.Word → BitSet.Word) := BitSet.toSorted (BitSet.combine op u v)
  text (u.map BitVec.toNat) :: [BitSet.toSorted u, both (· &&& ·), both (· ||| ·),
    both (· &&& ~~~·), BitSet.unionMany n [a, b, c]].map text ++ [text (x.map (BitSet.has u))]

def compressed (u : Nat) (a x : List Nat) : List String :=
  let l := EliasFano.lowWidth a.length u
  let lows := EliasFano.lows l a
  let low := lows.flatMap fun r => (List.range l).map r.testBit
  let high := EliasFano.unary l 0 a
  let high := high ++ List.replicate (EliasFano.bits a.length u - low.length - high.length) false
  [String.mk ((low ++ high).map fun bit => if bit then '1' else '0'),
    text (x.map (EliasFano.nextGeq l high lows)), text (VByte.encode 0 a)]

def pairs : List Nat → Wand.Postings
  | d :: w :: rest => (d, w) :: pairs rest
  | _ => []

/-- Cửa sổ 16 tài liệu, cửa sổ có tổng cận lớn được xét trước, như trong chương trình. -/
def ranked (k : Nat) (live : List Nat) (lists : List Wand.Postings) : List Wand.Hit :=
  let terms := lists.map fun l =>
    { postings := l, limit := fun w => ((l.filter (·.1 / 16 = w)).map (·.2)).foldl max 0 }
  let total (w : Nat) : Nat := (terms.map fun t : Wand.Term => t.limit w).sum
  let windows := (lists.flatten.map (·.1 / 16)).eraseDups.mergeSort fun v w => total w ≤ total v
  Wand.search k live.contains (· / 16) terms windows

def answer (kind : Char) (parts : List String) : Option (List String) :=
  match kind, parts with
  | 'M', [a, b] => some ((merges (numbers a) (numbers b)).map text)
  | 'S', [n, a, b, c, x] =>
    some (bitsets n.toNat! (numbers a) (numbers b) (numbers c) (naturals x))
  | 'C', phrase :: docs =>
    let accepted := (phrase.splitOn "|").map fun place => (naturals place).contains
    some [text ((Phrase.search (docs.map naturals) accepted).flatMap fun (d, i) => [d, i])]
  | 'Q', q :: live :: lists =>
    let lists := lists.map numbers
    some [text ((query q.data).1.search (fun t => lists[t]!) (numbers live))]
  | 'E', [u, a, x] => some (compressed u.toNat! (naturals a) (naturals x))
  | 'W', k :: live :: lists =>
    let found := ranked k.toNat! (naturals live) (lists.map fun l => pairs (naturals l))
    some [text (found.flatMap fun (score, d) => [d, score])]
  | 'L', [a, b] =>
    some [toString (EditDistance.words.dist (naturals a) (naturals b))]
  | 'B', r :: q :: ws =>
    let ws := ws.map naturals
    let tree := BKTree.build EditDistance.words ws
    let found := BKTree.searchAll EditDistance.words (naturals q) r.toNat! tree
    some [text (increasing (found.map ws.indexOf))]
  | 'F', hash :: pattern :: ws =>
    let pieces := (pattern.splitOn "|").map naturals
    let (head, inner, tail) := (pieces.head!, pieces.tail.dropLast, pieces.getLast!)
    some [text (increasing (FMIndex.find hash.toNat! (ws.map naturals) head inner tail))]
  | _, _ => none

def main : IO UInt32 := do
  let input ← IO.getStdin
  repeat
    let line := (← input.getLine).trimRight
    if line.isEmpty then break
    let some reply := answer line.front ((line.drop 2).splitOn ";")
      | throw <| IO.userError s!"không hiểu ca thử: {line}"
    IO.println (";".intercalate reply)
  return 0
