# Báo cáo Day 14 — Nguyễn Hữu Đăng — 2A202603300

> Sao chép file này thành `report/individual/<MSSV>_<HoTen>.md` (không dấu), ví dụ `2A20260000_NguyenVanAn.md`.

- Mã học viên dùng với `--student`: `2A202603300`
- `seed_tag` trong `frames_A.txt`: `82ac3100fd`

## 1. Dự đoán trước sweep (bước 5b)

Ghi **trước** khi chạy `scripts/pp_sweep.py`, rồi commit và push ngay (lịch sử commit là bằng chứng thời điểm viết). Không sửa phần này sau khi có kết quả.

- Tham số tôi nghĩ giảm công sửa nhiều nhất: `score_thr`
- Vì sao (nhìn ảnh BEV tập A: box thừa nhiều hay box sót nhiều?): Trong ảnh `s05f20` (và tổng 3 frame tập A phải xóa tới 41 box thừa, riêng `s05f20` xóa 25/34 box), có lẽ `score_thr` mặc định (0.1) quá thấp khiến mô hình nhận nhầm nhiều box nhiễu. Tăng `score_thr` sẽ lọc bớt các box điểm tin cậy thấp phải xóa.

## 2. Tập A: sửa tay và tune

| Cấu hình | Xóa | Thêm | Sửa | Chi phí |
|---|---:|---:|---:|---:|
| Gốc | 41 | 6 | 1 | 18.8 |
| `best_config.json` | 4 | 12 | 1 | 13.7 |

- Tham số đã đổi trong `best_config.json`: `score_thr: 0.1 -> 0.5` (`min_points` giữ `0`).
- Kết quả leave-one-out (dán các dòng `scripts/pp_sweep.py` in ra):
  - `s03f01: cấu hình chọn {'score_thr': '0.5', 'min_points': '0'} → 4.8 (tốt nhất có thể 3.8)`
  - `s04f49: cấu hình chọn {'score_thr': '0.5', 'min_points': '0'} → 2.0 (tốt nhất có thể 0.6)`
  - `s05f20: cấu hình chọn {'score_thr': '0.3', 'min_points': '10'} → 10.3 (tốt nhất có thể 6.9)`
- Cấu hình có ổn định trên từng frame không? Vì sao tôi vẫn chọn (hoặc không chọn) nó: Cấu hình `score_thr=0.5` giúp giảm tổng chi phí trên tập A (`18.8 → 13.7`), nhưng không ổn định đồng đều trên từng frame: theo leave-one-out, `s03f01` tăng nhẹ (`4.3 → 4.8`, oracle `3.8`), `s04f49` đạt `2.0` (oracle `0.6`), còn `s05f20` lại chọn cấu hình khác (`score_thr=0.3, min_points=10` → `10.3`, oracle `6.9`). Vì 3 frame tune còn ít nên vẫn giữ `best_config.json` để kiểm tra tiếp trên 12 frame độc lập của tập B.

## 3. Trước/sau (bước 8)

![so sánh](../../d14_2A202603300/compare/s05f20.jpg)

- `scripts/pp_compare.py` báo giảm 27% công sửa trên tập A.
- Dự đoán ở mục 1 đúng hay sai? Giải thích bằng số box xóa/thêm/sửa: Dự đoán là đúng: khi tăng ngưỡng `score_thr` (`0.1 → 0.5`), việc xóa ít hơn hẳn (`41 → 4`, giảm hơn 80%), dù số box thêm có tăng gấp đôi (`6 → 12`) và sửa giữ nguyên (`1 → 1`), tổng chi phí vẫn giảm `27%` (`18.8 → 13.7`).

## 4. Tập B

Số đo từ `scripts/pp_prelabel.py --frames d14_2A202603300/frames_B.txt --config d14_2A202603300/best_config.json --gt d14_2A202603300/ref_B.json`:

| Xóa | Thêm | Sửa | Chi phí |
|---:|---:|---:|---:|
| 35 | 32 | 15 | 50.0 |

- Loại box tốn công sửa nhất ở tập B: Thêm các box bị sót (`32` box × `1.0` = `32.0`, chiếm `64%` tổng chi phí `50.0`), nhiều hơn đáng kể so với xóa box thừa (`35` × `0.3` = `10.5`) và sửa box (`15` × `0.5` = `7.5`), chủ yếu do `score_thr=0.5` lọc chặt hơn và model KITTI dễ sót `Pedestrian`/`Cyclist` hoặc vật ở xa.

## 5. Giới hạn

- Chỉ tune trên 3 frame tập A nên cấu hình dễ bị overfit (thể hiện qua kết quả leave-one-out không đồng đều giữa các frame và sang tập B phải thêm tới `32` box).
- Model PointPillars huấn luyện trên KITTI (3 lớp `Car`, `Cyclist`, `Pedestrian`, LiDAR 64 tia phía trước) nên không nhận diện trực tiếp `Truck`/`Bus` (phải suy luận theo kích thước) và hay sót người đi bộ/xe đạp trên dữ liệu VF.
- Công thức `0.3·xóa + 1.0·thêm + 0.5·sửa` chỉ là trọng số quy ước, chưa phản ánh trực tiếp thời gian hoặc số thao tác thực tế khi sửa trên CVAT.

## Bonus (Hướng 2 — PointPillars trong CVAT qua Nuclio)

- **Thư mục function:** `bonus/pp-nuclio/` (`main.py`, `function.yaml`, tên function: `pp-2a202603300`, chạy trên CVAT Docker kèm Nuclio `1.16.3`).
- **Task kiểm tra:** `D14-2A202603300-Bonus-Nuclio` (`task_id=72`, gọi qua `POST /api/lambda/requests` với `threshold=0.1`).
- **Đối chiếu với `d14_2A202603300/pred_A.json` (offline):**

| Frame | Box CVAT | Box offline (`pred_A`) | Trùng tâm ≤ 0,5 m | Ghi chú |
|---|---:|---:|---:|---|
| `s03f01` | 21 | 20 | 20 | Khớp 20/20 box offline, lệch 1 box ngưỡng thấp |
| `s04f49` | 19 | 20 | 18 | Lệch nhẹ do intensity khôi phục từ `rgb` PCD là xấp xỉ |
| `s05f20` | 35 | 34 | 32 | Lệch nhẹ do intensity khôi phục từ `rgb` PCD là xấp xỉ |
| **Tổng** | **75** | **74** | **70** | |

- *(Lưu ý: Mở `http://localhost:8080/tasks/72` quay video ngắn màn hình 3D cuboid do Nuclio sinh ra để nộp kèm theo yêu cầu của `bonus/huong-dan-model-3d.html`.)*
