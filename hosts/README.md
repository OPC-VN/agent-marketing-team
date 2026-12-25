# Chọn ứng dụng AI (host)

"Host" là ứng dụng chạy AI agent. Cách dễ nhất: dán prompt trong
[INSTALL.md](../INSTALL.md#prompt-copy-dán) vào ứng dụng bạn đang dùng; agent tự làm theo.

| Bạn dùng | Skill nạp bằng | Hướng dẫn |
|---|---|---|
| Claude Code | plugin của repo | [Claude Code](claude/README.md) |
| Codex (CLI và desktop) | plugin của repo | [Codex](codex/README.md) |
| Google Antigravity | OpcOS cài hộ, hoặc agent đọc thẳng `skills/` | [Antigravity](antigravity/README.md) |
| Claude Desktop (tab chat) | — | [Không hỗ trợ](claude-desktop/README.md) |

## Cách repo này gắn với host

- **Một thư mục skill.** Skill chỉ nằm ở [`../skills/`](../skills/); repo không có bản chép riêng cho
  host nào. Mở thư mục repo thôi thì host **chưa** thấy skill.
- **Cài plugin.** Manifest `.claude-plugin/` và `.codex-plugin/` trỏ cùng thư mục `skills/`; lệnh cài ở
  [INSTALL.md](../INSTALL.md) mục 8. Host giữ **bản sao trong cache**, bản đó không tự cập nhật theo
  `git pull` (cách cập nhật: INSTALL.md mục 11).
- **Không có máy chủ MCP.** Bộ cài của repo không ghi vào `~/.claude*`, `~/.codex/` hay `~/.gemini/`;
  chỉ lệnh cài plugin của host ghi vào đó.
- **Kiểm thật chỉ có trong phiên mới.** `doctor` ghi `NOT_CHECKED` cho từng host: nó không mở ứng
  dụng AI được. Mở phiên mới tại thư mục repo và hỏi danh sách skill — phải có `campaign-pipeline`,
  `content-production`, `hook-writer`, `thread-writer`.
- **Script chạy từ repo, nội dung ở trạm.** Mọi skill gọi script trong `scripts/` của bản clone; kênh,
  chiến dịch, bài nằm ở trạm (`workspaces/` hoặc thư mục bạn chỉ định) — xem
  [docs/WORKSPACE.md](../docs/WORKSPACE.md).
