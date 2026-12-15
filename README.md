# 🎓 FPT Polytechnic Udemy Business Automation Suite

Công cụ tự động hóa hoàn thành khóa học và lộ trình học tập trên nền tảng **Udemy Business FPT Polytechnic** (`https://fpl.udemy.com/`).

Hệ thống được thiết kế theo kiến trúc module sạch (**Core Engine / GUI / UI Dashboard / Unit Tests**), sử dụng **Playwright Persistent Context** (hỗ trợ đăng nhập Google OAuth mượt mà không bị Google chặn bảo mật), cơ chế **Smart Fast-Forward / Scrubbing** kích hoạt Heartbeat API an toàn, cuộn đọc tự nhiên tài liệu, tự động làm trắc nghiệm và điều hướng liên tục giữa các khóa học trong Lộ trình học tập (**Learning Paths**).

---

## 🌟 TÍNH NĂNG NỔI BẬT

1. **Anti-Detection & Tương thích Google OAuth**:
   - Sử dụng hồ sơ trình duyệt lưu trữ cục bộ (`./user_data_dir`).
   - Tự động nhận diện Google Chrome hoặc Microsoft Edge đã cài sẵn trên máy.
   - Vô hiệu hóa cờ tự động hóa (`--disable-blink-features=AutomationControlled`, loại bỏ `--enable-automation`).
   - Chỉ cần đăng nhập tài khoản Google một lần duy nhất, phiên đăng nhập được lưu vĩnh viễn cho các lần chạy sau.

2. **Cơ chế Tua Video Thông Minh (Smart Fast-Forward & Heartbeat Safe)**:
   - Không nhảy thẳng tới 100% (tránh bị hệ thống Udemy từ chối ghi nhận tiến độ).
   - Tự động nhận diện thời lượng video, seek mượt mà đến vị trí tối ưu (~94% hoặc `duration - 3.2s`) kết hợp dispatch sự kiện `timeupdate`, `seeking`, `seeked` và click thanh tiến trình (`progress-bar`).
   - Tăng tốc độ phát (`playbackRate = 2.0x` hoặc `4.0x`), tắt âm thanh tự động (`muted = true`).
   - Tích hợp **Fallback Progressive Seek** (50% ➔ 85% ➔ 97%) nếu sau 8 giây chưa nhận được dấu tick tím hoàn thành.

3. **Mô phỏng Đọc Tài Liệu Tự Nhiên (Natural Reading Simulation)**:
   - Tự động cuộn trang lên xuống nhẹ nhàng qua nhiều bước trong khoảng thời gian cấu hình (mặc định 12s).
   - Kích hoạt sự kiện cuộn trên cả `window` và container văn bản nội dung.

4. **Tự Động Giải Bài Trắc Nghiệm / Quiz**:
   - Tự động bấm bắt đầu làm bài, chọn đáp án, kiểm tra và chuyển tiếp câu hỏi.
   - Hỗ trợ làm lại và thử đáp án cho đến khi đạt điểm yêu cầu và tích hoàn thành.

5. **Duyệt Lộ Trình Học Tập Tự Động (Learning Path End-to-End Traversal)**:
   - Quét tiến độ tổng thể của Lộ trình học tập (`Tiến độ % hoàn thành`).
   - Tự động nhận diện và bỏ qua các khóa học đã có tick tím; mở khóa học chưa hoàn thành đầu tiên.
   - Duyệt từng phần (Section Accordion): tự động mở rộng các phần chưa xong, bỏ qua các phần đã đạt `X/X`.
   - Khi hoàn thành tất cả các phần trong một khóa học, tự động bấm **`< Quay lại lộ trình`** để chuyển tiếp sang khóa học tiếp theo cho đến khi lộ trình đạt **100%**.

6. **Giao Diện Kép (Dual Mode Control)**:
   - **Spatial 3D Controller (Mặc định)**: Giao diện Three.js WebGL + CSS3D Tilt Cards qua WebView2 mượt mà, phản hồi thời gian thực.
   - **Classic Desktop Controller (Fallback)**: Tkinter / CustomTkinter gọn gàng cho các máy không có WebView2.
   - **In-Page Floating HUD**: Widget nổi trực tiếp trên trang Udemy hiển thị trạng thái đang xử lý.

---

## 📁 CẤU TRÚC THƯ MỤC DỰ ÁN (MODULAR ARCHITECTURE)

```text
udemy/
├── core/                        # Engine lõi tự động hóa
│   ├── __init__.py              # Export module UdemyBot & selectors
│   ├── bot.py                   # Playwright automation engine xử lý 5 pha
│   └── selectors.py             # Bộ selector đa tầng, chống rách DOM song ngữ
│
├── gui/                         # Giao diện điều khiển máy tính
│   ├── __init__.py              # Export các hàm launcher GUI
│   ├── spatial_app.py           # Controller 3D Spatial (Three.js WebGL + WebView2)
│   └── classic_gui.py           # Controller cổ điển (CustomTkinter / Tkinter fallback)
│
├── ui/                          # Frontend tài nguyên giao diện 3D Spatial
│   ├── index.html               # Cấu trúc Dashboard điều khiển
│   ├── style.css                # CSS3D Neumorphic & Spatial design
│   ├── app.js                   # Logic render Three.js Orbital Core & telemetry
│   └── three.min.js             # Thư viện đồ họa 3D Three.js WebGL
│
├── dist/                        # Thư mục chứa file EXE đóng gói độc lập
│   └── FPL_Udemy_Automation.exe # File chạy trực tiếp không cần cài Python
├── main.py                      # Điểm khởi chạy ứng dụng chính (Entry point)
├── udemy_automation.spec        # Cấu hình đóng gói PyInstaller
├── test_automation.py           # Test suite tự động với Mock Udemy Server (100% PASS)
├── requirements.txt             # Danh sách thư viện Python phụ thuộc
├── run.bat                      # Script khởi chạy 1-click trên Windows
└── .gitignore                   # Loại trừ file rác, cache và profile trình duyệt khi commit
```

---

## 🚀 HƯỚNG DẪN SỬ DỤNG NHANH

### Cách 1: Sử dụng trực tiếp file EXE (Khuyên dùng)
- Mở thư mục **`dist/`** và nhấp đúp chạy **`FPL_Udemy_Automation.exe`**.
- Không cần cài đặt Python, không cần cài thư viện bên ngoài.

### Cách 2: Khởi chạy từ mã nguồn Python
- Nhấp đúp chuột vào file **`run.bat`**.
- Script sẽ tự động kiểm tra Python, cài đặt thư viện cần thiết (`requirements.txt`) và mở bảng điều khiển Desktop.

### Bước 2: Đăng nhập Google vào FPT Polytechnic Udemy
- Trên giao diện điều khiển, bấm nút **`🌐 1. Mở Trình Duyệt / Đăng Nhập`** (`LAUNCH BROWSER`).
- Trình duyệt Chrome/Edge sẽ mở trang `https://fpl.udemy.com/`.
- Thực hiện đăng nhập bằng tài khoản Google trường FPT của bạn một lần duy nhất (phiên đăng nhập được lưu vào `user_data_dir`).
- Mở Lộ trình học tập mà bạn muốn hoàn thành (URL có dạng `https://fpl.udemy.com/learning-paths/<id>/`).

### Bước 3: Bắt đầu tự động hóa
- Trở lại cửa sổ Desktop Controller, dán link lộ trình và bấm nút **`🚀 2. Bắt Đầu Tự Động Hóa`** (`EXECUTE PIPELINE`).
- Tool sẽ tự động làm toàn bộ các bài học, khóa học cho đến khi tiến độ hiển thị **100% hoàn thành**.
- Bạn có thể nhấn **`⏸️ Tạm Dừng`** (`PAUSE`) hoặc **`⏹️ Dừng Lại`** (`STOP`) bất cứ lúc nào.

---

## 🧪 CHẠY BỘ KIỂM THỬ TỰ ĐỘNG (UNIT TESTS)

Để xác minh toàn bộ các giai đoạn của quy trình tự động hóa hoạt động chính xác 100%:

```bash
python test_automation.py
```

Kết quả kiểm thử thực tế:
```text
test_01_syntax_compilation ... ok
test_02_learning_path_detection_and_course_filtering ... ok
test_03_modal_popup_auto_dismissal ... ok
test_04_section_accordion_expansion ... ok
test_05_video_lecture_seek_and_completion ... ok
test_06_article_lecture_dwell_scroll_and_completion ... ok
test_07_quiz_lecture_auto_solve_and_completion ... ok
test_08_return_to_learning_path_navigation ... ok
test_09_uncompleted_lecture_detection_and_auto_next ... ok

----------------------------------------------------------------------
Ran 9 tests in 17.721s

OK
```
