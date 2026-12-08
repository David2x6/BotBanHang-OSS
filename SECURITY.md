# Bảo mật

Project nhận báo cáo bảo mật cho mã trên nhánh `main`. Không có cam kết thời gian phản hồi hoặc hỗ trợ vận hành.

## Báo cáo lỗ hổng

Sử dụng chức năng **Security → Report a vulnerability** của repository nếu có. Nếu không thấy tùy chọn này, liên hệ người duy trì qua thông tin liên hệ công khai trên hồ sơ GitHub. Không đưa nội dung khai thác, token hoặc dữ liệu người dùng vào issue công khai.

Mô tả phiên bản/commit bị ảnh hưởng, tác động, cách tái hiện trên dữ liệu giả và giải pháp nếu có. Loại bỏ token, API key, số tài khoản thật và nội dung sản phẩm khỏi báo cáo.

## Triển khai

- Giữ bí mật `BOT_TOKEN`, `SEPAY_TOKEN` và `ADMIN_PASSWORD`; dùng khóa riêng cho từng môi trường.
- Nếu khóa từng xuất hiện trong mã nguồn công khai hoặc log chia sẻ, thu hồi tại nhà cung cấp và cấp khóa mới. Xóa khỏi file không vô hiệu hóa khóa cũ.
- Dùng HTTPS và mật khẩu quản trị ngẫu nhiên, duy nhất. Giới hạn truy cập dashboard bằng mạng riêng hoặc reverse proxy nếu phù hợp.
- Không phục vụ thư mục project như static files: dữ liệu JSON ở thư mục gốc có thể chứa số dư, lịch sử và nội dung sản phẩm.
- Sao lưu dữ liệu vào nơi riêng tư, cập nhật dependencies và đối soát giao dịch ngân hàng thường xuyên.
- JSON không cung cấp transaction hoặc khóa phân tán. Chỉ chạy một worker; chuyển sang database có transaction trước khi mở rộng.
