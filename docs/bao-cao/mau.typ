// Các hàm dùng chung của báo cáo.
//
// Báo cáo viết bằng cú pháp Typst. docs/report.py nối tệp này với các chương theo số thứ tự, nhờ pandoc đọc,
// rồi đánh số và ghi ra Word. Biến ``co-nhan`` do report.py đặt: hai người đã gán nhãn xong hay chưa.

#let goc = "../../"

// ---- số liệu ----------------------------------------------------------------------------
// Mọi con số đo được trong báo cáo đọc thẳng từ experiments/results, không chép tay.

#let ket-qua(ten) = json(goc + "experiments/results/" + ten + ".json")
#let nhom = toml(goc + "docs/nhom.toml")

/// Viết số kiểu Việt Nam: 12.345,67.
#let so(x, le: auto) = {
  let le = if le != auto { le } else if type(x) == int { 0 } else { 2 }
  let tron = calc.floor(calc.abs(float(x)) * calc.pow(10, le) + 0.5 + 1e-9) / calc.pow(10, le) // nửa thì làm tròn lên
  let nguyen = str(calc.floor(tron))
  let than = ""
  while nguyen.len() > 3 {
    than = "." + nguyen.slice(-3) + than
    nguyen = nguyen.slice(0, -3)
  }
  than = nguyen + than
  if le > 0 {
    let phan-le = str(calc.round((tron - calc.floor(tron)) * calc.pow(10, le)))
    than += "," + "0" * (le - phan-le.len()) + phan-le
  }
  (if x < 0 and tron > 0 { "−" } else { "" }) + than
}
#let phan-tram(x, le: 1) = so(100 * x, le: le) + "%"
#let kappa-nguoi(cl) = cl.agreement.map(h => so(h.kappa)).join(" và ") // nhóm chia hai cặp thì có hai số

/// Chỗ nhóm phải điền. report.py tô đỏ những chữ này.
#let can-dien(loi) = underline[\[#loi\]]

// ---- định lý ----------------------------------------------------------------------------
// Số hiệu ghi tay, vì chú thích trong mã nguồn cũng nhắc tới chúng: "Định lý 5.2" ở đâu cũng là một.

#let _phat-bieu(loai, so-hieu, ten, than, nghieng: true) = block[
  *#loai #so-hieu*#if ten != none [ (#ten)]*.*
  #if nghieng { emph(than) } else { than }
]
#let dinh-nghia(so-hieu, ten: none, than) = _phat-bieu("Định nghĩa", so-hieu, ten, than, nghieng: false)
#let dinh-ly(so-hieu, ten: none, than) = _phat-bieu("Định lý", so-hieu, ten, than)
#let menh-de(so-hieu, ten: none, than) = _phat-bieu("Mệnh đề", so-hieu, ten, than)
#let bo-de(so-hieu, ten: none, than) = _phat-bieu("Bổ đề", so-hieu, ten, than)
#let vi-du(so-hieu, ten: none, than) = _phat-bieu("Ví dụ", so-hieu, ten, than, nghieng: false)
#let chung-minh(than) = block[_Chứng minh._ #than $square$]

// ---- mã giả -----------------------------------------------------------------------------

/// Thuật toán có số: ``vao``, ``ra`` là đầu vào và đầu ra, ``than`` là danh sách đánh số, bước con lồng vào bước cha.
/// Chữ "thuật toán" ở ô đầu là dấu để report.py nhận ra; report.py đánh số dòng và thụt lề.
#let thuat-toan(chu-thich, vao, ra, than) = figure(
  table(columns: 1, table.header([#raw("thuật toán")*Vào:* #vao #linebreak() *Ra:* #ra]), than), caption: chu-thich,
)

// ---- bảng và hình -----------------------------------------------------------------------

/// Bảng có hàng tiêu đề. Độ rộng cột được ghi kèm trong ô đầu tiên, vì pandoc không giữ lại; report.py đọc rồi xóa.
#let bang(columns: auto, align: auto, dau: (), ..o) = table(
  columns: columns, align: align,
  table.header(..dau.enumerate().map(((i, x)) => if i == 0 [#raw(repr(columns))#strong(x)] else { strong(x) })), ..o,
)
/// Ô đầu của một hàng có đường kẻ ở trên, ví dụ hàng tổng.
#let vach(than) = [#raw("vạch")#than]

#let hinh(ten, chu-thich) = figure(image("../hinh/" + ten + ".png", width: 100%), caption: chu-thich)
#let hai-hinh(trai, phai, chu-thich) = figure(
  [#image("../hinh/" + trai + ".png", width: 48%) #image("../hinh/" + phai + ".png", width: 48%)], caption: chu-thich,
)
