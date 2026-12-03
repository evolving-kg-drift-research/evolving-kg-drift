# M1-S46-EVIDENCE-RECONCILIATION-01 — Đối soát ngoại tuyến 24 membership đã khóa

Ngày: 2026-12-03 (Asia/Bangkok). Phạm vi duy nhất: [reconciliation_scope.json](../M1-S46-PREEXEC-01/reconciliation_scope.json) (`24` membership, `0` trùng lặp). `network_requests: 0`; không sửa gói `m1_s46_ready_02`, không chạy Stage 4.6, không tạo nhãn review nội dung.

Hồ sơ máy đọc đầy đủ kèm locator và SHA-256 bytes gốc cho từng ca nằm tại [reconciliation_records.json](reconciliation_records.json).

## 1. Tổng hợp kết quả 24 ca

| Nhóm | Số ca | Hiện trạng | Đánh giá khả năng giải quyết | Hành động đề xuất |
|---|---:|---|---|---|
| Publication — `PUBLICATION_INVALID_JSONLD` (Tuổi Trẻ) | 5 | **PENDING** | **5/5 có bằng chứng ngày rõ trong bytes gốc** (`meta article:published_time` + `datePublished` thô trong JSON-LD + `span` hiển thị khớp tuyệt đối, tất cả nằm trong cửa sổ `2025-03-01`–`2026-08-31`) | Lập phương án riêng cập nhật parser `publication_content_review_v3` (chấp nhận `meta article:published_time` khi xác minh ownership qua `<link rel="canonical">`), chạy lại có kiểm soát. |
| Publication — `PUBLICATION_MISSING_OR_UNOWNED` (VnExpress) | 11 | **PENDING** | **11/11 có bằng chứng ngày rõ trong bytes gốc** (không có JSON-LD nhưng `<meta itemprop="datePublished" name="pubdate">` khớp 100% với `<meta name="its_publication">` và `<link rel="canonical">`, tất cả nằm trong cửa sổ) | Đưa vào cùng phương án parser `publication_content_review_v3` (bổ sung nhánh xác minh `meta pubdate` + `its_publication` gắn `canonical`). |
| Body quality — `UNVERIFIED_ARTICLE_REGION_HOLD` (Tuổi Trẻ longform/magazine) | 4 | **PENDING (HOLD)** | **4/4 có thân bài đầy đủ trong bytes gốc** (`6.209`–`7.989` ký tự, `52`–`67` đoạn `<p>`), chỉ thiếu selector title/sapo do bố cục magazine/longform | Giữ `HOLD` hiện tại (không bỏ qua guard); lập phương án riêng xác minh vùng bài longform/magazine. |
| Body quality — `TITLE_SAPO_ONLY` (Tuổi Trẻ infographic/video) | 4 | **PENDING** | **0/4 có thân bài văn bản đầy đủ** (`167`–`264` ký tự, bài infographic/hình ảnh/video) | Giữ `PENDING` (hoặc loại có căn cứ ở Stage 4.6 vì thiếu nội dung văn bản); tuyệt đối không dùng `full_body_reviewed=true` để vượt guard. |
| **Tổng cộng** | **24** | **24 PENDING** | **20/24 có thể giải quyết qua phương án parser/vùng bài riêng; 4/24 giữ pending/loại do bản chất non-text** | Chưa áp dụng lên dữ liệu thật cho tới khi phương án được duyệt. |

## 2. Chi tiết 16 ca Publication

| # | `membership_id` | Nguyên nhân | `raw_sha256` (12 ký tự) | Bằng chứng ngày trong bytes gốc (UTC+07:00) | Kết luận |
|---:|---|---|---|---|---|
| 1 | `membership_1234458b00dda928d8e538037aaa83e6` | `PUBLICATION_INVALID_JSONLD` | `74ef7cd51154` | `2026-08-28T13:33:00+07:00` (meta + raw JSON-LD + span) | Có thể giải quyết (v3) — giữ `PENDING` |
| 2 | `membership_817eae4417b799def1a4c8266db4bf91` | `PUBLICATION_INVALID_JSONLD` | `18d8aaf1a57d` | `2025-10-28T20:26:00+07:00` (meta + raw JSON-LD + span) | Có thể giải quyết (v3) — giữ `PENDING` |
| 3 | `membership_e47b23ba635433288414baf020d6c45f` | `PUBLICATION_INVALID_JSONLD` | `9a3b2438fb95` | `2026-08-04T22:35:00+07:00` (meta + raw JSON-LD + span) | Có thể giải quyết (v3) — giữ `PENDING` |
| 4 | `membership_f4f5281533e2fb892159be645889cc71` | `PUBLICATION_INVALID_JSONLD` | `969b4f1dd5a3` | `2025-05-31T19:00:00+07:00` (meta + raw JSON-LD + span) | Có thể giải quyết (v3) — giữ `PENDING` |
| 5 | `membership_fa39fdfb89c20f045054718533ca4322` | `PUBLICATION_INVALID_JSONLD` | `049d898a5396` | `2026-08-18T13:53:00+07:00` (meta + raw JSON-LD + span) | Có thể giải quyết (v3) — giữ `PENDING` |
| 6 | `membership_1e8a83ce4c722fdd16af7d5014a18634` | `PUBLICATION_MISSING_OR_UNOWNED` | `1995235385d7` | `2026-03-31T09:34:58+07:00` (`pubdate` + `its_publication`) | Có thể giải quyết (v3) — giữ `PENDING` |
| 7 | `membership_27284f993e84ab47721545509fd4e554` | `PUBLICATION_MISSING_OR_UNOWNED` | `d3128e6b0328` | `2026-01-01T06:00:00+07:00` (`pubdate` + `its_publication`) | Có thể giải quyết (v3) — giữ `PENDING` |
| 8 | `membership_3fdca121ae8332de3e71ee4a5a3d8cdb` | `PUBLICATION_MISSING_OR_UNOWNED` | `d3ff10a93cdb` | `2025-12-03T06:00:00+07:00` (`pubdate` + `its_publication`) | Có thể giải quyết (v3) — giữ `PENDING` |
| 9 | `membership_64260be4d88cb1c94a8930f2f8a8613b` | `PUBLICATION_MISSING_OR_UNOWNED` | `2a0a6d0e8d49` | `2025-12-29T06:00:00+07:00` (`pubdate` + `its_publication`) | Có thể giải quyết (v3) — giữ `PENDING` |
| 10 | `membership_6a8acf37e59b910bf33b95e6fa6253a6` | `PUBLICATION_MISSING_OR_UNOWNED` | `b71c8dad2bd7` | `2025-12-31T06:00:00+07:00` (`pubdate` + `its_publication`) | Có thể giải quyết (v3) — giữ `PENDING` |
| 11 | `membership_739c9fb426ac310655567b4314a70eb7` | `PUBLICATION_MISSING_OR_UNOWNED` | `6426485114a6` | `2026-01-31T06:00:00+07:00` (`pubdate` + `its_publication`) | Có thể giải quyết (v3) — giữ `PENDING` |
| 12 | `membership_78d34961eec8f840b32958f45fb7bc5f` | `PUBLICATION_MISSING_OR_UNOWNED` | `f1c52b60f393` | `2026-03-12T17:56:02+07:00` (`pubdate` + `its_publication`) | Có thể giải quyết (v3) — giữ `PENDING` |
| 13 | `membership_7ad00f3848d1c3ff79e40ca20887e5ee` | `PUBLICATION_MISSING_OR_UNOWNED` | `0e431b00a887` | `2026-01-31T06:00:00+07:00` (`pubdate` + `its_publication`) | Có thể giải quyết (v3) — giữ `PENDING` |
| 14 | `membership_bb154757c7040581dc53e292090be614` | `PUBLICATION_MISSING_OR_UNOWNED` | `ebabd20533c5` | `2026-01-12T06:00:00+07:00` (`pubdate` + `its_publication`) | Có thể giải quyết (v3) — giữ `PENDING` |
| 15 | `membership_ce72a74fb701fabeb29f4c5ad96749ca` | `PUBLICATION_MISSING_OR_UNOWNED` | `cfe2e219b6bd` | `2026-01-29T06:00:00+07:00` (`pubdate` + `its_publication`) | Có thể giải quyết (v3) — giữ `PENDING` |
| 16 | `membership_f764b0c81058a08430ea4a2b167aaaaf` | `PUBLICATION_MISSING_OR_UNOWNED` | `2458dd3aa9d9` | `2025-07-16T18:09:30+07:00` (`pubdate` + `its_publication`) | Có thể giải quyết (v3) — giữ `PENDING` |

## 3. Chi tiết 8 ca Chất lượng Body

| # | `membership_id` | `body_variant_id` | Nguyên nhân | Độ dài body / `<p>` HTML | Kết luận |
|---:|---|---|---|---:|---|
| 1 | `membership_1ed3d7c39c05bb7f862d0eb836c3654e` | `bodyvariant_5a0f9d1cbb494706ff08bdc71e930f85` | `TITLE_SAPO_ONLY` | 167 ký tự / 36 `<p>` | Giữ `PENDING` (non-text/ngắn) |
| 2 | `membership_31648bbdd964d278a056c866d1e9b473` | `bodyvariant_b1375eb1657e260197a5754c75675aa9` | `TITLE_SAPO_ONLY` | 264 ký tự / 37 `<p>` | Giữ `PENDING` (Infographic) |
| 3 | `membership_99239d0a9557942e8aaece16f8fc6771` | `bodyvariant_634f169ba2f3d9c94aa2c327ed578a1a` | `TITLE_SAPO_ONLY` | 231 ký tự / 37 `<p>` | Giữ `PENDING` (Infographic/video) |
| 4 | `membership_9e9712902a6c5f218bfcc3d6fb9208e8` | `bodyvariant_3273a2e7a817ca1421e2343e4c138837` | `TITLE_SAPO_ONLY` | 260 ký tự / 37 `<p>` | Giữ `PENDING` (Infographic/hướng dẫn) |
| 5 | `membership_8da49bb26e0fb184537422885cad6daa` | `bodyvariant_5c4e829341fd028603879a93756ba2be` | `UNVERIFIED_ARTICLE_REGION_HOLD` | 7.989 ký tự / 67 `<p>` | Giữ `HOLD/PENDING` — có thể giải quyết qua xác minh vùng longform |
| 6 | `membership_a1497e158316a5510f9769becfdeeff8` | `bodyvariant_01f02a0e5e3f2f9d3bc0ede961ce4a01` | `UNVERIFIED_ARTICLE_REGION_HOLD` | 6.862 ký tự / 62 `<p>` | Giữ `HOLD/PENDING` — có thể giải quyết qua xác minh vùng longform |
| 7 | `membership_e7b301be2749b69ea0df9fdb205b4299` | `bodyvariant_cd51ad24848157e527a2ca8a4c14a8ad` | `UNVERIFIED_ARTICLE_REGION_HOLD` | 6.209 ký tự / 65 `<p>` | Giữ `HOLD/PENDING` — có thể giải quyết qua xác minh vùng longform |
| 8 | `membership_fb7ec77981994b87efbb84f031a19123` | `bodyvariant_1669e67bb8db14e3a858aa59361d5e72` | `UNVERIFIED_ARTICLE_REGION_HOLD` | 7.260 ký tự / 52 `<p>` | Giữ `HOLD/PENDING` — có thể giải quyết qua xác minh vùng longform |
