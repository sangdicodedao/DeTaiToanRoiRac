// Khuôn trình bày và các hàm dùng chung của báo cáo.

#let goc = "../../"

// ---- số liệu ----------------------------------------------------------------------------
// Mọi con số đo được trong báo cáo đọc thẳng từ experiments/results, không chép tay.

#let ket-qua(ten) = json(goc + "experiments/results/" + ten + ".json")
/// Hai người đã gán nhãn xong chưa. Do docs/build.py báo, vì Typst không hỏi được một tệp có tồn tại hay không.
#let co-nhan = "co-nhan" in sys.inputs

/// Viết số kiểu Việt Nam: dấu phẩy thập phân, khoảng trắng giữa các nhóm ba chữ số.
#let so(x, le: auto) = {
  let le = if le != auto { le } else if type(x) == int { 0 } else { 2 }
  let tron = calc.round(calc.abs(float(x)), digits: le)
  let nguyen = str(calc.floor(tron))
  let nhom = ()
  while nguyen.len() > 3 {
    nhom.insert(0, nguyen.slice(-3))
    nguyen = nguyen.slice(0, -3)
  }
  nhom.insert(0, nguyen)
  let than = if nguyen.len() + 3 * (nhom.len() - 1) <= 4 { nhom.join("") } else { nhom.join("\u{202f}") }
  if le > 0 {
    let phan-le = str(calc.round((tron - calc.floor(tron)) * calc.pow(10, le)))
    than += "," + "0" * (le - phan-le.len()) + phan-le
  }
  (if x < 0 and tron > 0 { "−" } else { "" }) + than
}
#let phan-tram(x, le: 1) = so(100 * x, le: le) + "%"

// ---- định lý ----------------------------------------------------------------------------
// Số hiệu ghi tay, vì chú thích trong mã nguồn cũng nhắc tới chúng: "Định lý 5.2" ở đâu cũng là một.

#let _phat-bieu(loai, so-hieu, ten, than, nghieng: true) = block(width: 100%, above: 1.1em, below: 0.9em)[
  *#loai #so-hieu*#if ten != none [ (#ten)]*.*
  #if nghieng { emph(than) } else { than }
]
#let dinh-ly(so-hieu, ten: none, than) = _phat-bieu("Định lý", so-hieu, ten, than)
#let menh-de(so-hieu, ten: none, than) = _phat-bieu("Mệnh đề", so-hieu, ten, than)
#let bo-de(so-hieu, ten: none, than) = _phat-bieu("Bổ đề", so-hieu, ten, than)
#let dinh-nghia(so-hieu, ten: none, than) = _phat-bieu("Định nghĩa", so-hieu, ten, than, nghieng: false)
#let vi-du(so-hieu, ten: none, than) = _phat-bieu("Ví dụ", so-hieu, ten, than, nghieng: false)
#let chung-minh(than) = block(width: 100%, above: 0.8em, below: 1.1em)[_Chứng minh._ #than #h(1fr) $square$]

// ---- mã nguồn ---------------------------------------------------------------------------

/// Trích một hàm từ mã nguồn thật, nên báo cáo không bao giờ lệch với mã. ``bo`` bỏ chú thích đầu hàm;
/// ``tu``, ``den`` chỉ lấy một khúc; mỗi bộ ba (đầu, cuối, lời) trong ``luoc`` thay một khúc bằng một dòng lời.
#let ma(tep, ten, bo: true, tu: none, den: none, luoc: ()) = {
  let dong = read(goc + tep).replace("\r", "").split("\n")
  let dau = dong.position(l => l.trim().starts-with("def " + ten + "(") or l.trim().starts-with("class " + ten))
  assert(dau != none, message: "không thấy " + ten + " trong " + tep)
  let lui = dong.at(dau).len() - dong.at(dau).trim(at: start).len()
  let trong-ham(l) = l.trim() == "" or l.len() - l.trim(at: start).len() > lui or l.trim(at: start).starts-with(")")
  let cuoi = dau + 1
  while cuoi < dong.len() and trong-ham(dong.at(cuoi)) { cuoi += 1 }
  let than = dong.slice(dau, cuoi)
  while than.last().trim() == "" { than = than.slice(0, -1) }
  if bo {
    let mo = than.position(l => l.trim().starts-with("\"\"\""))
    if mo != none {
      let dong-cuoi = mo
      if than.at(mo).trim().matches("\"\"\"").len() < 2 {
        dong-cuoi += 1
        while not than.at(dong-cuoi).contains("\"\"\"") { dong-cuoi += 1 }
      }
      than = than.slice(0, mo) + than.slice(dong-cuoi + 1)
    }
  }
  if tu != none { than = than.slice(than.position(l => l.contains(tu))) }
  if den != none { than = than.slice(0, than.position(l => l.contains(den)) + 1) }
  for (dau-khuc, cuoi-khuc, loi) in luoc {
    let a = than.position(l => l.contains(dau-khuc))
    let b = a + than.slice(a).position(l => l.contains(cuoi-khuc))
    let lui = " " * (than.at(a).len() - than.at(a).trim(at: start).len())
    than = than.slice(0, a) + (lui + "# " + loi,) + than.slice(b + 1)
  }
  let le-chung = calc.min(..than.filter(l => l.trim() != "").map(l => l.len() - l.trim(at: start).len()))
  raw(than.map(l => if l.len() >= le-chung { l.slice(le-chung) } else { l }).join("\n"), lang: "python", block: true)
}

/// Mã có chú dẫn tên tệp và tên hàm.
#let trich-ma(tep, ten, chu-thich, dat: none, ..them) = figure(
  ma(tep, ten, ..them), kind: "ma", supplement: [Mã], placement: dat,
  caption: [#chu-thich (#raw(tep))],
)

// ---- khuôn trang ------------------------------------------------------------------------

#let khuon(than) = {
  set document(title: "ViSearch: máy tìm kiếm văn bản tiếng Việt với chỉ mục ngược")
  set page(paper: "a4", margin: 2.5cm, numbering: "1")
  set text(font: "Libertinus Serif", size: 11pt, lang: "vi", region: "vn")
  set par(justify: true, leading: 0.68em, spacing: 0.95em)
  set heading(numbering: "1.1", supplement: [mục])
  show heading.where(level: 1): set heading(supplement: [chương])
  show heading.where(level: 1): it => block(above: 2.2em, below: 1.1em, sticky: true, text(17pt, it))
  show heading.where(level: 2): it => block(above: 1.6em, below: 0.9em, text(13pt, it))
  show heading.where(level: 3): it => block(above: 1.3em, below: 0.7em, text(11.5pt, it))
  set raw(theme: none)
  show raw: set text(font: "DejaVu Sans Mono", size: 1.08em)
  show raw.where(block: true): set text(size: 8pt)
  show raw.where(block: true): it => block(
    width: 100%, inset: (x: 8pt, y: 7pt), stroke: (y: 0.5pt + luma(170)),
    { set par(justify: false, leading: 0.52em); set align(left); it },
  )
  show figure.where(kind: table): set figure.caption(position: top)
  show figure: set block(above: 1.4em, below: 1.4em)
  show figure.caption: it => text(size: 9.8pt, it)
  set table(stroke: none, inset: (x: 6pt, y: 4.2pt))
  show table: set text(size: 9.8pt)
  show table: set par(justify: false)
  set math.equation(numbering: none)
  show link: it => it
  than
}

/// Bảng ba đường kẻ: đầu, dưới hàng tiêu đề, cuối.
#let bang(columns: auto, align: auto, dau: (), ..o) = table(
  columns: columns, align: align,
  table.hline(stroke: 0.8pt), table.header(..dau.map(x => strong(x))), table.hline(stroke: 0.4pt),
  ..o, table.hline(stroke: 0.8pt),
)

// ---- hình vẽ đơn giản -------------------------------------------------------------------

/// Khung vẽ: gốc ở góc trên trái, tọa độ tính bằng điểm.
#let khung(rong, cao, ..o) = box(width: rong * 1pt, height: cao * 1pt, {
  set text(size: 9pt)
  for x in o.pos() { x }
})
#let doan-thang(x1, y1, x2, y2, net: 0.6pt + luma(90)) = place(top + left, line(
  start: (x1 * 1pt, y1 * 1pt), end: (x2 * 1pt, y2 * 1pt), stroke: net,
))
/// Đoạn thẳng có đầu mũi tên ở cuối.
#let mui-ten(x1, y1, x2, y2, mau: luma(90)) = {
  let goc = calc.atan2(x2 - x1, y2 - y1)
  let canh(lech) = (x2 - 6 * calc.cos(goc + lech), y2 - 6 * calc.sin(goc + lech))
  let (ax, ay) = canh(24deg)
  let (bx, by) = canh(-24deg)
  doan-thang(x1, y1, x2 - 4 * calc.cos(goc), y2 - 4 * calc.sin(goc), net: 0.6pt + mau)
  place(top + left, polygon(fill: mau, (x2 * 1pt, y2 * 1pt), (ax * 1pt, ay * 1pt), (bx * 1pt, by * 1pt)))
}
/// Chữ đặt giữa tại (x, y), trên nền trắng để che đường kẻ bên dưới; ``vien`` khác none thì có khung.
#let nhan(x, y, than, vien: none, nen: white) = context {
  let khoi = box(
    fill: nen, stroke: vien, radius: if vien == none { 0pt } else { 2pt },
    inset: if vien == none { 2pt } else { (x: 5pt, y: 4pt) }, than,
  )
  let co = measure(khoi)
  place(top + left, dx: x * 1pt - co.width / 2, dy: y * 1pt - co.height / 2, khoi)
}
