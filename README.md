# BotBanHang

[![CI](https://github.com/David2x6/BotBanHang-OSS/actions/workflows/ci.yml/badge.svg)](https://github.com/David2x6/BotBanHang-OSS/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)
![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)

**Bot bán hàng tự động trên Telegram**, viết bằng Python, aiogram và FastAPI. Khách xem sản phẩm, nạp tiền bằng chuyển khoản VietQR và nhận sản phẩm số qua tin nhắn. SePay gửi webhook để cập nhật số dư; người quản trị theo dõi hoạt động trên dashboard có đăng nhập.

## Tính năng

- Danh mục sản phẩm, giá bán và tồn kho cập nhật trực tiếp từ file JSON.
- Ví người dùng, lịch sử 5 giao dịch gần nhất và giao hàng tự động.
- Tạo mã VietQR với nội dung `NAP <telegram_user_id>`.
- Webhook SePay có kiểm tra API key, tài khoản nhận, chiều giao dịch, số tiền và giao dịch trùng.
- Lệnh quản trị để nhập hàng, điều chỉnh giá và gửi thông báo cho khách.
- Dashboard HTTP Basic authentication, hiển thị tồn kho, số dư và giao dịch gần nhất.
- Cấu hình qua biến môi trường; không cần thiết lập database server.

## Yêu cầu

- Python **3.11 trở lên** và Git. CI kiểm tra Python 3.11–3.14.
- Bot Telegram được tạo qua [@BotFather](https://t.me/BotFather), cùng ID Telegram của người quản trị.
- Tài khoản ngân hàng có kết nối [SePay](https://sepay.vn/) nếu sử dụng nạp tiền tự động.
- URL HTTPS công khai khi nhận webhook từ SePay.

## Cài đặt nhanh

```bash
git clone https://github.com/David2x6/BotBanHang-OSS.git
cd BotBanHang-OSS
python -m venv .venv
```

Kích hoạt môi trường:

```powershell
# Windows PowerShell
.\.venv\Scripts\Activate.ps1
Copy-Item .env.example .env
Copy-Item examples/data.json data.json
Copy-Item examples/items.json items.json
```

```bash
# Linux / macOS
source .venv/bin/activate
cp .env.example .env
cp examples/data.json data.json
cp examples/items.json items.json
```

Các lệnh sao chép dành cho lần cài mới. Với cửa hàng đang hoạt động, giữ nguyên dữ liệu hiện có.

```bash
python -m pip install -r requirements.txt
```

Điền thông tin thật trong `.env`, rồi chạy:

```bash
python main.py
```

Mở `http://127.0.0.1:8080/` để kiểm tra ứng dụng, `/admin-pika` để đăng nhập quản trị. Mở cuộc trò chuyện với bot và gửi `/start`.

Nếu sử dụng [uv](https://docs.astral.sh/uv/), sau khi chuẩn bị `.env` và dữ liệu mẫu, chạy `uv sync --locked` và `uv run --locked python main.py`. File `uv.lock` khóa phiên bản thư viện cho cách cài này.

## Cấu hình

| Biến | Ý nghĩa | Mặc định |
| --- | --- | --- |
| `BOT_TOKEN` | Token bot từ BotFather | Bắt buộc |
| `ADMIN_ID` | ID Telegram dạng số của người quản trị | Bắt buộc |
| `SHOP_NAME` | Tên cửa hàng trong bot và dashboard | `BotBanHang` |
| `BANK_ID` | Mã ngân hàng dùng cho VietQR, ví dụ `MB` | Bắt buộc |
| `BANK_ACCOUNT` | Số tài khoản nhận tiền | Bắt buộc |
| `ACCOUNT_NAME` | Tên chủ tài khoản | Bắt buộc |
| `SEPAY_TOKEN` | API key xác thực webhook | Bắt buộc |
| `ADMIN_USERNAME` | Tên đăng nhập dashboard | `admin` |
| `ADMIN_PASSWORD` | Mật khẩu dashboard, ít nhất 16 ký tự | Bắt buộc |
| `HOST` | Địa chỉ web server lắng nghe | `127.0.0.1` |
| `PORT` | Cổng web server | `8080` |

Biến môi trường đã được thiết lập trên server được ưu tiên hơn file `.env`. File dữ liệu và `.env` được đọc theo vị trí project, không phụ thuộc thư mục chạy lệnh.

## Sản phẩm và kho hàng

Sửa `data.json` để khai báo danh mục. `id` phải là chuỗi duy nhất, `price` là số nguyên dương tính bằng VND:

```json
[
  { "id": "demo-product", "name": "Sản phẩm minh họa", "price": 10000 }
]
```

Kho `items.json` ban đầu là `[]`. Tài khoản quản trị có thể thêm một đơn vị hàng bằng Telegram:

```text
/add demo-product NOI_DUNG_SAN_PHAM
```

Mỗi đơn vị hàng có dạng:

```json
{ "product_id": "demo-product", "content": "NOI_DUNG_SAN_PHAM", "is_sold": 0 }
```

Sau khi bán, `is_sold` chuyển thành `1`. Các file `users.json`, `transactions.json` và `history.json` được tạo khi phát sinh dữ liệu. Thư mục `examples/` chỉ chứa dữ liệu minh họa; dữ liệu vận hành ở thư mục gốc được `.gitignore` loại khỏi Git.

## Kết nối SePay

1. Triển khai ứng dụng trên server có HTTPS và lưu trữ bền vững. Nếu dùng reverse proxy, chuyển tiếp đến cổng `8080`; tùy môi trường có thể cần `HOST=0.0.0.0`.
2. Tạo webhook trong SePay trỏ đến `https://<ten-mien-cua-ban>/sepay-webhook`, sử dụng phương thức `POST`.
3. Chọn xác thực API key, đặt khóa trùng với `SEPAY_TOKEN`. Ứng dụng chờ header `Authorization: Apikey <SEPAY_TOKEN>`.
4. Cấu hình tài khoản nhận trùng `BANK_ACCOUNT`. Bot chỉ cộng tiền khi `transferType` là `in`, số tiền là số nguyên dương và nội dung có `NAP <telegram_user_id>`.
5. Kiểm tra bằng một giao dịch nhỏ trên môi trường thử nghiệm. Cùng một ID giao dịch gửi lại trong điều kiện chạy bình thường sẽ không cộng tiền lần hai.

Telegram sử dụng **long polling**; endpoint trên chỉ nhận webhook ngân hàng. Chạy một process, một worker cho mỗi bot. Không chạy đồng thời nhiều bản dùng chung `BOT_TOKEN` và không cấu hình Telegram webhook song song với polling.

## Lệnh Telegram

| Lệnh / nút | Quyền | Chức năng |
| --- | --- | --- |
| `/start`, `/help` | Mọi người | Menu và hướng dẫn |
| 🛒 Danh mục | Mọi người | Xem sản phẩm, mua hàng |
| 💰 Số dư | Mọi người | Xem số dư và Telegram ID |
| 📜 Lịch sử | Mọi người | Xem 5 giao dịch gần nhất |
| ➕ Nạp tiền | Mọi người | Nhận thông tin chuyển khoản VietQR |
| `/add <id> <noi_dung>` | Admin | Thêm một đơn vị hàng |
| `/sale <phan_tram>` | Admin | Giảm giá toàn bộ danh mục |
| `/tanggia <phan_tram>` | Admin | Tăng giá toàn bộ danh mục |
| `/send <noi_dung>` | Admin | Gửi thông báo tới người dùng đã đăng ký |

## Cấu trúc

```text
BotBanHang/
├── main.py                 # Bot Telegram, dashboard và webhook
├── config.py               # Đọc và kiểm tra cấu hình
├── .env.example            # Mẫu cấu hình, không chứa khóa thật
├── examples/               # Danh mục mẫu và kho rỗng
├── tests/                  # Kiểm thử cấu hình, xác thực và nạp tiền
├── .github/                # CI và biểu mẫu đóng góp
├── pyproject.toml          # Metadata, dependencies, lint và test
├── requirements*.txt       # Cài đặt bằng pip
└── uv.lock                 # Phiên bản thư viện đã khóa cho uv
```

## Kiểm thử và đóng góp

```bash
python -m pip install -r requirements-dev.txt
python -m ruff check .
python -m ruff format --check .
python -m pytest -q
```

Kiểm thử dùng dữ liệu tạm và mô phỏng Telegram; không gửi tin nhắn hay xử lý tiền thật. Xem [CONTRIBUTING.md](CONTRIBUTING.md) để gửi issue hoặc pull request và [SECURITY.md](SECURITY.md) để báo lỗi bảo mật.

## Lưu ý vận hành

- Dùng HTTPS cho dashboard và webhook. HTTP Basic không mã hóa thông tin đăng nhập khi truyền qua HTTP.
- Không chia sẻ `.env`, dữ liệu khách hàng, nội dung sản phẩm hay bản sao lưu. Thu hồi và tạo lại mọi token từng bị công khai.
- Bản này lưu dữ liệu bằng JSON, phù hợp triển khai nhỏ với một process. Các lần ghi vào nhiều file không có giao dịch nguyên tử; sự cố giữa lúc cập nhật có thể làm lệch số dư hoặc tồn kho. Với cửa hàng thật, cần sao lưu, đối soát và cân nhắc chuyển sang database có transaction.
- Lịch sử giữ tối đa 1.000 bản ghi; thống kê dashboard dựa trên phần lịch sử còn lưu. Chỉ số tổng tiền nạp không phải lợi nhuận hay doanh thu kế toán.
- Chỉ sửa file dữ liệu khi đã dừng ứng dụng. Nên dùng server chạy liên tục với ổ đĩa bền vững; việc ping trang trạng thái không bảo đảm bot hoạt động 24/7 trên mọi nền tảng.
- Chỉ phân phối sản phẩm mà bạn có quyền cung cấp và tuân thủ điều khoản của các dịch vụ liên quan.

## Giấy phép

Phát hành theo [MIT License](LICENSE). Bạn có thể sử dụng, chỉnh sửa, phân phối và sử dụng thương mại; giữ lại thông báo bản quyền và giấy phép theo điều kiện MIT.
