# Hệ thống quản lý bãi giữ xe

Đồ án niên luận ngành — ứng dụng desktop quản lý hoạt động bãi giữ xe bằng Python, PyQt6 và PostgreSQL.

## Phạm vi

Bãi xe gồm 300 chỗ, chia thành bốn khu: xe máy (150), xe khách (40), xe tải (70) và container (40). Hệ thống hỗ trợ tài khoản quản lý và nhân viên tại các trạm V1, V2, R1, R2.

### Chức năng quản lý

- Tổng quan tình trạng bãi xe.
- Tra cứu lượt gửi và thanh toán.
- Quản lý nhân viên và tài khoản.
- Quản lý ca làm, phân công bằng OR-Tools CP-SAT.
- Thu nhận nguyện vọng qua Google Forms và đồng bộ lịch qua Google Sheets.
- Chấm công, tính lương theo đơn giá ca.
- Quản lý bảng giá và thẻ RFID.
- Lập biên bản mất thẻ, xử lý sự cố.
- Thống kê doanh thu, chi phí bồi thường, tiền lương và xuất Excel.

### Chức năng tại trạm

- V1: tiếp nhận xe máy; V2: tiếp nhận xe khách, xe tải, container.
- R1: xử lý xe máy ra; R2: xử lý các loại xe còn lại ra.
- Nhập biển số, đọc mã RFID từ thiết bị dạng bàn phím, kiểm tra lượt gửi, thanh toán và đối chiếu.
- Xử lý xe ra khi mất thẻ theo biên bản đã lập.

Camera và mã nhận diện biển số được giữ để hỗ trợ phát triển; chế độ trình diễn sử dụng nhập biển số thủ công và không đánh giá độ chính xác AI.

## Công nghệ

Python 3.12, PyQt6, QFluentWidgets, PostgreSQL, SQLAlchemy, Psycopg, bcrypt, OR-Tools, OpenPyXL, Google Forms API, Google Sheets API; OpenCV, YOLO và EasyOCR cho phần nhận diện thử nghiệm.

## Cấu trúc dự án

```text
app/
  database/        # Kết nối PostgreSQL
  hardware/        # Luồng camera và nhận diện
  services/        # Xử lý nghiệp vụ
  ui/
    auth/          # Đăng nhập
    employee/      # Giao diện tại trạm
    manager/       # Giao diện quản lý
    shared/        # Thành phần dùng chung
models/            # Mô hình nhận diện
scripts/           # Migration, dữ liệu mô phỏng, Apps Script
main.py            # Khởi chạy chính
demo.py            # Trình diễn nhiều trạm
requirements.txt
.env.example
```

## Cài đặt

Yêu cầu Python 3.12, PostgreSQL và cơ sở dữ liệu đã khởi tạo theo bản SQL bàn giao. Repository không tự tạo toàn bộ cấu trúc cơ sở dữ liệu khi chạy ứng dụng.

```bash
git clone https://github.com/Huy16112005/QuanLyBaiXe.git
cd QuanLyBaiXe
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
cp .env.example .env
```

Trên Windows, kích hoạt môi trường bằng `.venv\\Scripts\\activate`. Repository riêng tư yêu cầu quyền truy cập GitHub. Điền thông tin PostgreSQL thực tế vào `.env`, khôi phục bản SQL bàn giao vào cơ sở dữ liệu thích hợp và cấp quyền cho tài khoản kết nối. Không chạy lại migration đã được áp dụng. Kiểm tra kết nối:

```bash
python -m app.database.ket_noi
```

## Khởi chạy

```bash
python main.py
```

Chọn `APP_MODE` và `TRAM_ID` trong `.env` trước khi chạy trạm. Đăng nhập bằng tài khoản đã được cấp quyền.

Trình diễn quản lý và bốn trạm trong cùng cửa sổ:

```bash
python demo.py
```

Chế độ này chỉ chạy với `DB_NAME=quan_ly_bai_xe_test` và tự tắt camera. Sử dụng tài khoản riêng cho mỗi phiên.

## Google Forms và Google Sheets

Bật Forms API và Sheets API trong Google Cloud, tạo OAuth Desktop client, đặt `client_secret.json` vào `data/google_forms/`. Điền các biến QLBX_GOOGLE_* theo `.env.example`. Cấp quyền truy cập biểu mẫu và hai bảng tính (phản hồi và lịch chính thức) cho tài khoản Google sử dụng OAuth. Token được tạo khi cấp quyền, không đưa lên GitHub. Có thể dùng `scripts/don_nguyen_vong.gs` trong Apps Script của biểu mẫu để dọn phản hồi cũ theo lịch.

## Dữ liệu kiểm thử

Các script mô phỏng chỉ dành cho CSDL test. Không sử dụng trên dữ liệu vận hành thực. Xem trước doanh thu mô phỏng:

```bash
python scripts/tao_du_lieu_doanh_thu_demo.py --month 12
```

Chỉ thêm `--apply` khi đã kiểm tra kết quả và muốn ghi dữ liệu. Không chạy lại để thay thế dữ liệu đã có.

## Lưu ý

Không đưa `.env`, token OAuth, hồ sơ khách hàng, ảnh thử nghiệm hay dữ liệu cá nhân lên repository. Thống kê số tiền còn lại sau chi phí chỉ trừ bồi thường và lương, không phải lợi nhuận ròng.
