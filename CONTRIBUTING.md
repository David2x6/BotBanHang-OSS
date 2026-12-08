# Đóng góp cho BotBanHang

Cảm ơn bạn đã quan tâm đến project. Bạn có thể báo lỗi, đề xuất tính năng, cải thiện tài liệu hoặc gửi pull request.

## Bắt đầu

1. Fork repository và tạo nhánh từ `main`, ví dụ `fix/webhook-validation`.
2. Cài Python 3.11+, tạo môi trường ảo và chạy `python -m pip install -r requirements-dev.txt`.
3. Chuẩn bị `.env` theo README nếu chạy ứng dụng. Test tự thiết lập cấu hình giả và dữ liệu tạm.
4. Thay đổi tập trung vào một vấn đề, kèm kiểm thử khi thay đổi logic.

## Trước khi gửi pull request

```bash
python -m ruff check .
python -m ruff format --check .
python -m pytest -q
git diff --check
```

Mô tả vấn đề, cách tái hiện, thay đổi và cách kiểm chứng. Cập nhật README khi thay đổi cách cài đặt, cấu hình hoặc sử dụng. Không đưa token, `.env`, dữ liệu ngân hàng thật, dữ liệu khách hàng hoặc nội dung kho hàng vào commit, ảnh chụp hay log.

Nếu phát hiện lỗ hổng, làm theo [SECURITY.md](SECURITY.md), tránh tạo issue công khai chứa chi tiết khai thác hoặc dữ liệu nhạy cảm.

## Phong cách

- Dùng Ruff để kiểm tra và định dạng Python.
- Ưu tiên thông báo dễ hiểu, thay đổi nhỏ và tên rõ nghĩa.
- Chỉ bổ sung dependencies khi cần, đồng thời cập nhật `pyproject.toml`, `requirements*.txt` và `uv.lock` bằng `uv lock`.
- Đóng góp được phát hành cùng giấy phép MIT của project.
