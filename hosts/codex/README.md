# agent-marketing-team với Codex

Muốn agent cài giúp: dán prompt trong [INSTALL.md](../../INSTALL.md#prompt-copy-dán) vào Codex (CLI
hoặc desktop). Tự cài: làm theo mục 2–9 của [INSTALL.md](../../INSTALL.md).

- **Skill:** nạp qua plugin, từ thư mục [`skills/`](../../skills/):
  `codex plugin marketplace add OPC-VN/agent-marketing-team` rồi
  `codex plugin add agent-marketing-team@agent-marketing-team`. Mở thư mục repo thôi thì chưa có skill.
- **Mở đúng chỗ:** chạy `codex` trong thư mục repo; bản desktop thì mở repo làm project và tin cậy
  (trust) thư mục. Hỏi "liệt kê skill của plugin agent-marketing-team" để kiểm; phải thấy 14 skill.
- **Sandbox:** nếu sandbox của Codex chặn `winget`/`pip` hay ghi ra ngoài thư mục, đưa đúng lệnh cho
  người dùng tự chạy trong PowerShell — không đổi thiết lập sandbox.
- **Cập nhật:** bản trong cache không tự theo `git pull`. Codex giữ bản chụp riêng của marketplace
  nên phải làm mới nó trước, nếu không sẽ cài lại bản cũ:
  `codex plugin marketplace upgrade agent-marketing-team`, rồi
  `codex plugin remove agent-marketing-team@agent-marketing-team` rồi
  `codex plugin add agent-marketing-team@agent-marketing-team`.
- **Luật làm việc:** agent đọc [`AGENTS.md`](../../AGENTS.md) — ba cổng duyệt của người, không tự đăng.
