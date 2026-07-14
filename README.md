# Offline Writing Assistant

Ứng dụng Windows viết bằng Python/PySide6 để kiểm tra ngữ pháp tiếng Anh, giải thích lỗi bằng tiếng Việt và viết lại theo bốn giọng văn. Nội dung chỉ được gửi đến các tiến trình trên `127.0.0.1`; sau khi chuẩn bị runtime/model, ứng dụng hoạt động không cần mạng.

## Tính năng MVP

- LanguageTool local: highlight lỗi, gợi ý và Accept/Ignore từng lỗi.
- Giải thích tiếng Việt bằng rule cố định hoặc Qwen3-4B local.
- Ba phương án cho Natural, Formal, Professional và Friendly.
- English US/UK, CUDA tự động với CPU fallback.
- Tải model 2.50 GB có resume, kiểm tra dung lượng và SHA-256.
- Không ghi nội dung người dùng vào diagnostic log.

## Cài đặt phát triển trên Windows

Yêu cầu Python 3.11 hoặc 3.12. `llama-cpp-python` hiện có wheel CUDA thuận tiện nhất trên các phiên bản Python này.

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -e ".[dev]"
```

Chuẩn bị Java 17 và LanguageTool 6.6 đã pin checksum:

```powershell
.\scripts\bootstrap_runtime.ps1
```

Cài backend LLM. CPU hoạt động trên mọi máy:

```powershell
pip install llama-cpp-python==0.3.16 `
  --extra-index-url https://abetlen.github.io/llama-cpp-python/whl/cpu
```

Với NVIDIA/CUDA 12.4:

```powershell
pip install llama-cpp-python==0.3.16 `
  --extra-index-url https://abetlen.github.io/llama-cpp-python/whl/cu124
```

Chạy app:

```powershell
python -m offline_writing_assistant
```

Lần đầu, nhấn **Download model**. Model được lưu mặc định tại `%LOCALAPPDATA%\OfflineWritingAssistant\models`. Có thể thay thư mục trong Settings.

## Runtime tùy chỉnh

Trong development, app tìm runtime theo thứ tự:

- Java: biến `LANGUAGETOOL_JAVA`, `resources/java/bin/java.exe`, rồi `java` trong `PATH`.
- LanguageTool: biến `LANGUAGETOOL_HOME`, rồi `resources/languagetool`.
- Có thể dùng một LanguageTool server đã chạy bằng `LANGUAGETOOL_URL=http://127.0.0.1:8081`; địa chỉ không phải loopback sẽ bị từ chối để bảo vệ tính offline.

## Kiểm thử

```powershell
pytest
ruff check .
```

Test core không cần Java, model hoặc GPU. Integration smoke test với LanguageTool được tự động skip nếu runtime chưa được bootstrap.

## Đóng gói

Bootstrap runtime trước, sau đó chạy:

```powershell
.\scripts\build_windows.ps1
```

Script dùng `pyside6-deploy` ở chế độ standalone và copy Java/LanguageTool vào thư mục `resources` cạnh executable. Model không nằm trong bộ cài và được tải riêng với revision/SHA-256 cố định.

## Quyền riêng tư và giới hạn

- Chỉ chức năng tải model tạo kết nối Internet.
- App giới hạn 500 từ/lần và chỉ hỗ trợ plain text trong MVP.
- Đề xuất LanguageTool/LLM có thể không chính xác hoặc đổi sắc thái; luôn đọc lại trước khi sử dụng.
- LanguageTool core là LGPL-2.1-or-later, Qwen3-4B là Apache-2.0 và Temurin tuân theo giấy phép của Eclipse Adoptium. Khi phân phối, giữ các license/notice của dependency trong installer.

