# Role48 (GPU.7.2 Fresh) · Kết quả đối chứng âm Dev

Đã kiểm tra 384 khối, 16.128 lượt học và 2.688 cặp trên cùng backend GPU.7.2 (`cuda_gpu72`). Cặp số 6 là đánh giá chính. Các lượt xoay chỉ dùng chẩn đoán.

## Đối chiếu chéo với archive CPU gốc được bảo toàn

- Archive CPU: `D:\User\HUCE\HK1_2627\3. MLOps+\Code\evolving-kg-drift\outputs\role48_dev_20261220_v1` (PIN `46649f96e9aeea56e2fecd529d7ee04dd623deca93a81ae5b0a600311355782c`).
- Số khối đã đối chiếu liên tiếp: **157** (`T01_degree_A_0` → `T01_random_B_12`).
- Khớp từng bit: **6594/6594** mô hình (`comparison_sha256 = 6dbe0263bd66ee1c2a211613eb251c968e9b717eff29eabf0b4dac063a9e31cf`).

## Sai lệch vị trí lặp lại giữa A và B

| Mốc | Họ | Hiệu A | Hiệu B | p hiệu chỉnh | Kết luận |
|---|---|---:|---:|---:|---|
| T01 | degree | -0.2602 | 0.0290 | 1.0 | NOT_ESTABLISHED |
| T01 | random | -0.1811 | -0.1758 | 0.8366232675346493 | NOT_ESTABLISHED |
| T02 | degree | 0.4019 | -0.3405 | 1.0 | NOT_ESTABLISHED |
| T02 | random | 0.2122 | -0.1166 | 1.0 | NOT_ESTABLISHED |

Đồng thuận dấu ở 9/24 đối chiếu, p hoán vị mô tả 0.80270.

## Hiệu chuẩn theo nhóm bậc gốc

| Phương án | Đạt | Chưa kết luận | Trượt rõ |
|---|---:|---:|---:|
| B1 | 14 | 7 | 3 |
| equal_mass | 13 | 10 | 1 |
| QR | 15 | 9 | 0 |
| EB | 4 | 18 | 2 |
| EB_group | 4 | 20 | 0 |

## EB chính và đối chiếu cơ chế

Các hiệu tính bằng điểm phần trăm. Đổi trọng số là trung bình equal_mass trừ B1 qua bảy vị trí. Hiệu vị trí là cặp 6 trừ trung bình sáu cặp còn lại.

| Mốc, họ, lần, bậc | EB | CI 95% | Đổi trọng số | Vị trí B1 | Vị trí EB |
|---|---:|---:|---:|---:|---:|
| T01 degree A 0 | 2.47% | 1.56% – 3.88% | -1.71 | -1.69 | -3.62 |
| T01 degree A 1 | 1.33% | 0.79% – 2.23% | -3.01 | -2.66 | -4.05 |
| T01 degree A 2 | 0.32% | 0.05% – 1.86% | -5.36 | -3.66 | -3.34 |
| T01 degree B 0 | 6.60% | 3.80% – 11.23% | -1.70 | +0.30 | +1.31 |
| T01 degree B 1 | 5.93% | 3.13% – 10.98% | -2.77 | -0.60 | +1.78 |
| T01 degree B 2 | 3.69% | 1.26% – 10.29% | -4.99 | +0.80 | +0.99 |
| T01 random A 0 | 4.43% | 3.28% – 5.96% | -0.92 | -0.13 | -0.79 |
| T01 random A 1 | 3.09% | 1.89% – 5.03% | -1.60 | -0.83 | -1.18 |
| T01 random A 2 | 1.12% | 0.33% – 3.75% | -2.84 | -2.14 | -0.80 |
| T01 random B 0 | 4.12% | 2.87% – 5.90% | -0.98 | -0.72 | -1.26 |
| T01 random B 1 | 3.09% | 1.90% – 5.00% | -1.73 | -1.32 | -1.23 |
| T01 random B 2 | 1.12% | 0.50% – 2.48% | -2.98 | -0.43 | -0.77 |
| T02 degree A 0 | 9.55% | 6.00% – 14.86% | +0.00 | +1.66 | +5.03 |
| T02 degree A 1 | 9.55% | 5.54% – 15.96% | -0.88 | +2.22 | +5.03 |
| T02 degree A 2 | 8.15% | 4.12% – 15.51% | -2.12 | +6.27 | +4.48 |
| T02 degree B 0 | 2.60% | 1.75% – 3.84% | +0.00 | -1.57 | -2.82 |
| T02 degree B 1 | 1.53% | 0.92% – 2.52% | -0.96 | -1.82 | -3.31 |
| T02 degree B 2 | 0.54% | 0.22% – 1.31% | -2.45 | -4.17 | -3.67 |
| T02 random A 0 | 6.69% | 3.95% – 11.11% | +0.00 | +0.48 | +1.83 |
| T02 random A 1 | 6.98% | 3.72% – 12.72% | -1.02 | +1.15 | +2.77 |
| T02 random A 2 | 7.43% | 3.64% – 14.57% | -1.84 | +2.79 | +3.58 |
| T02 random B 0 | 4.62% | 3.05% – 6.94% | +0.00 | -0.77 | -0.88 |
| T02 random B 1 | 4.51% | 2.70% – 7.46% | -0.90 | -0.28 | -0.35 |
| T02 random B 2 | 3.89% | 1.91% – 7.78% | -2.03 | +0.36 | -0.33 |

Xem effects.csv để đọc CI ghép cặp và tương tác. Chưa kiểm tra can thiệp dương, panel, T07 hay tập khóa. Không cấp chứng nhận G3.
