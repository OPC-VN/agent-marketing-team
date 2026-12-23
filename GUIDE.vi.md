# agent-marketing-team: hướng dẫn dùng

**[Tiếng Việt](GUIDE.vi.md) · [English](GUIDE.md)**

## Khi nào dùng

Lập kế hoạch và sản xuất nội dung marketing cho blog, YouTube, Facebook, trong đó bạn tự duyệt đề tài và việc đăng.

## Bắt đầu

1. Cài theo [INSTALL.md](INSTALL.md), hoặc dán câu lệnh cài trong [README](README.vi.md) vào ứng dụng AI.
2. Chạy `doctor` và đọc từng dòng.
3. Xem trạm mẫu đã điền ở [examples/](examples/) trước khi tạo kênh của mình.

## Luồng thường ngày

1. Nói cho agent biết chiến dịch để làm gì và ai đọc.
2. Agent đề xuất đề tài. **Bạn duyệt** đề tài muốn làm (cổng 1).
3. Agent viết từng bài cho mọi kênh và tự kiểm.
4. **Bạn duyệt** trước khi đăng (cổng 2). Nếu bật cổng 3, bạn còn xem trang web thật trước.
5. Đăng xong, đường dẫn thật được ghi lại. Số đo chưa thu tự động: bạn đọc ở trang phân tích của từng nền tảng và nhập tay, rồi số được ghi vào file chiến dịch.

## Điều nên biết

- Agent không bao giờ tự đặt trạng thái đã duyệt.
- Cài đặt không đăng gì cả.
- Giọng đọc và video là phần thêm, không bắt buộc.
- Sửa trong file Excel xuất ra không quay ngược về nguồn.

## Thư mục được tạo khi cài

Bộ cài tạo trạm nội dung: mặc định `workspaces/` trong repo, hoặc thư mục bạn chọn. Bên trong có `CHANNELS.md`, `AUTHOR.md` và mỗi kênh một thư mục chứa chiến dịch và bài. Bố cục: [STATION_LAYOUT.md](knowledge/toolchains/STATION_LAYOUT.md). Gỡ cài đặt giữ nguyên trạm và `.env`.
