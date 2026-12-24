# agent-marketing-team với Claude Code

Muốn agent cài giúp: dán prompt trong [INSTALL.md](../../INSTALL.md#prompt-copy-dán) vào Claude Code.
Tự cài: làm theo mục 2–9 của [INSTALL.md](../../INSTALL.md).

- **Skill:** nạp qua plugin, từ thư mục [`skills/`](../../skills/):
  `claude plugin marketplace add OPC-VN/agent-marketing-team` rồi
  `claude plugin install agent-marketing-team@agent-marketing-team`. Mở thư mục repo thôi thì chưa có
  skill. Plugin còn mang một subagent chỉ-đọc `marketing-strategist` (thư mục `agents/`).
- **Mở đúng chỗ:** khởi động Claude Code **trong thư mục repo** để script chạy từ bản clone. Hỏi "liệt
  kê skill của plugin agent-marketing-team" để kiểm; phải thấy 14 skill.
- **Cập nhật:** Claude giữ bản sao trong cache, không tự theo `git pull`:
  `claude plugin marketplace update agent-marketing-team` rồi
  `claude plugin update agent-marketing-team@agent-marketing-team`, sau đó mở phiên mới.
- **Luật làm việc:** agent đọc [`AGENTS.md`](../../AGENTS.md) — ba cổng duyệt của người, không tự đăng.
