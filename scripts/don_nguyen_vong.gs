// Dan vao Apps Script cua Google Form dang ky ca lam (khong phai sheet lich chinh thuc).
const MUI_GIO = "Asia/Ho_Chi_Minh";

function mocTuanHienTai_() {
  const s = Utilities.formatDate(new Date(), MUI_GIO, "yyyy-MM-dd");
  const d = new Date(s + "T00:00:00Z");
  d.setUTCDate(d.getUTCDate() - (d.getUTCDay() + 6) % 7);
  return d.toISOString().slice(0, 10);
}

function ngayISO_(v, tz) {
  let s;
  if (v instanceof Date && !isNaN(v.getTime())) {
    s = Utilities.formatDate(v, tz, "yyyy-MM-dd");
  } else {
    s = String(v || "").trim();
    const m = s.match(/^(\d{1,2})\/(\d{1,2})\/(\d{4})$/);
    if (m) s = m[3] + "-" + m[2].padStart(2,"0") + "-" + m[1].padStart(2,"0");
  }
  if (!/^\d{4}-\d{2}-\d{2}$/.test(s)) return null;
  const d = new Date(s + "T00:00:00Z");
  if (isNaN(d.getTime()) || d.toISOString().slice(0,10) !== s || d.getUTCDay() !== 1) return null;
  return s;
}

function donNguyenVong_(xoa) {
  const lock = LockService.getScriptLock();
  lock.waitLock(30000);
  try {
    const form = FormApp.getActiveForm();
    if (!form) throw new Error("Phải mở Apps Script từ chính Google Form đăng ký.");
    const ssid = form.getDestinationId();
    if (!ssid) throw new Error("Form chưa liên kết bảng phản hồi.");
    const ss = SpreadsheetApp.openById(ssid);
    const items = form.getItems().filter(i => i.getTitle().trim() === "Tuần bắt đầu");
    if (items.length !== 1) throw new Error("Không tìm thấy duy nhất câu hỏi Tuần bắt đầu.");
    const iid = items[0].getId();
    const sheets = ss.getSheets().filter(sh => {
      const u = sh.getFormUrl();
      // Trang phan hoi lien ket voi form; khong cham vao tab thu cong.
      return u && (u.includes(form.getId()) || u.split("?")[0] === form.getPublishedUrl().split("?")[0]);
    });
    if (sheets.length !== 1) throw new Error("Không xác định duy nhất trang phản hồi liên kết. Không xóa dữ liệu.");
    const sh = sheets[0];
    const values = sh.getDataRange().getValues();
    const headers = values[0].map(v => String(v).trim());
    if (headers.filter(v => v === "Tuần bắt đầu").length !== 1) throw new Error("Thiếu cột Tuần bắt đầu.");
    const col = headers.indexOf("Tuần bắt đầu");
    const cutoff = mocTuanHienTai_();
    const responses = form.getResponses();
    const ids = [];
    let invalidForm = 0, invalidSheet = 0;
    responses.forEach(r => {
      const a = r.getItemResponses().find(x => x.getItem().getId() === iid);
      const day = ngayISO_(a ? a.getResponse() : null, MUI_GIO);
      if (!day) invalidForm++;
      else if (day < cutoff) ids.push(r.getId());
    });
    const rows = [];
    for (let i=1; i<values.length; i++) {
      if (values[i].every(v => v === "")) continue;
      const day = ngayISO_(values[i][col], ss.getSpreadsheetTimeZone());
      if (!day) invalidSheet++;
      else if (day < cutoff) rows.push(i+1);
    }
    console.log("Mốc giữ lại: " + cutoff + "; Form cũ: " + ids.length + "; dòng Sheet cũ: " + rows.length +
                "; ngày không hợp lệ (giữ nguyên): Form " + invalidForm + ", Sheet " + invalidSheet);
    if (!xoa) return;
    // Form xoa phan hoi khong xoa dong trong Sheet. Xoa rieng tung nguon.
    ids.forEach(id => form.deleteResponse(id));
    // Xoa tu duoi len, kiem tra lai gia tri ngay truoc khi xoa.
    rows.reverse().forEach(row => {
      const day = ngayISO_(sh.getRange(row,col+1).getValue(), ss.getSpreadsheetTimeZone());
      if (day && day < cutoff) sh.deleteRow(row);
    });
    console.log("Hoàn tất dọn nguyện vọng cũ.");
  } finally {
    lock.releaseLock();
  }
}

function xemTruocDonNguyenVong() { donNguyenVong_(false); }
function donNguyenVongCu() { donNguyenVong_(true); }

function batDonTuDong() {
  ScriptApp.getProjectTriggers().filter(t => t.getHandlerFunction() === "donNguyenVongCu")
    .forEach(t => ScriptApp.deleteTrigger(t));
  ScriptApp.newTrigger("donNguyenVongCu").timeBased()
    .onWeekDay(ScriptApp.WeekDay.MONDAY).atHour(1).inTimezone(MUI_GIO).create();
}
