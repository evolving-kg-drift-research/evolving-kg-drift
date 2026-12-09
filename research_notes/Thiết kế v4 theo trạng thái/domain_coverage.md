# Phạm vi chủ đề và độ phủ quan hệ v4

## Chủ đề nào cho phép thấy trạng thái thay đổi quanh thực thể đã có?

### Takeaway

Ưu tiên thử **vòng đời phiên bản và hỗ trợ của sản phẩm công nghệ**. Theo dõi một tập hữu hạn nhà cung cấp, dòng sản phẩm, phiên bản và kênh hỗ trợ được xác định trước. Duy trì tin tiếng Việt trong phạm vi bản v4 dự kiến, kiểm khả năng khớp với thông báo chính chủ công khai và chỉ dùng nguồn mới sau khi phương án nguồn được duyệt. Dùng vai trò doanh nghiệp và thương vụ làm kiểm tra phân nhóm nếu có nhiều chuỗi đủ căn cứ.

### Cited Findings

- **Kubernetes API có khoảng tồn tại song song.** Công bố Kubernetes v1.32 ngày 11/12/2024 xác nhận bản này đã ngừng phục vụ API `flowcontrol.apiserver.k8s.io/v1beta3` của FlowSchema và PriorityLevelConfiguration. API `v1` đã có từ v1.29. Có thể theo dõi từng bản Kubernetes và từng phiên bản API qua thông báo phát hành, hướng dẫn migration và tài liệu phiên bản. [Thông báo v1.32](https://kubernetes.io/blog/2024/12/11/kubernetes-v1-32-release/) · [Hướng dẫn migration](https://kubernetes.io/docs/reference/using-api/deprecation-guide/) · [Lịch sử patch được phân phiên bản](https://v1-34.docs.kubernetes.io/releases/patch-releases/)
- **Kênh hỗ trợ rõ nghĩa hơn nhãn “hết hỗ trợ”.** Canonical phân biệt Ubuntu 20.04 hết hỗ trợ tiêu chuẩn với ESM qua Ubuntu Pro. Bản blog hiện hiển thị ngày 21/11/2024 nhưng nói hỗ trợ tiêu chuẩn *đã* kết thúc ngày 31/05/2025, nên ngày trên byline chưa chứng minh nguyên văn hiện tại đã có trước 31/05/2025. Trang release notes còn ghi dự kiến duy trì tới tháng 04/2025. Đây là ví dụ thực về phạm vi support và yêu cầu giữ phiên bản bằng chứng. [Canonical, hỗ trợ tiêu chuẩn và ESM](https://ubuntu.com/blog/ubuntu-20-04-lts-end-of-life-standard-support-is-coming-to-an-end-heres-how-to-prepare) · [Release notes Ubuntu 20.04](https://documentation.ubuntu.com/release-notes/20.04/)
- **Tin tiếng Việt có tín hiệu nhưng cần kiểm phạm vi.** Bài Tuổi Trẻ ngày 04/11/2024 đề cập Windows 10 sắp hết hỗ trợ chuẩn và chương trình mở rộng bảo mật ESU. Bài trong mục “Cần biết”, ghi nguồn TTXVN. Việc hiện diện trên tên miền chưa xác nhận đủ điều kiện vào kho công nghệ hiện có. Microsoft có bảng riêng theo edition, phiên bản và ESU. [Bài Tuổi Trẻ](https://tuoitre.vn/windows-10-su-khoi-dau-cua-cai-ket-20241104152459178.htm) · [Microsoft Windows release health](https://learn.microsoft.com/en-us/windows/release-health/release-information)
- **Lịch vòng đời có thể đổi.** Node.js nêu release 26 theo lịch cũ, release 27 theo lịch mới và các dòng LTS vẫn có giai đoạn chồng lấn. Thông báo OpenAI cập nhật 20/07/2023 đã dời kế hoạch cũ 13/09/2023 sang hỗ trợ ít nhất tới 13/06/2024 cho ba model được nêu. Hồ sơ hiện tại ghi ngày tắt cuối 26/03/2026 cho `gpt-4-0314`. `At least` là cận dưới, chưa đủ căn cứ đóng interval vào ngày đó. Trang tổng hợp hiện tại cung cấp đầu mối, cần chứng minh nguyên văn thông báo qua phiên bản công bố hoặc archive phù hợp. [Node.js Release Working Group](https://github.com/nodejs/Release) · [Thông báo đổi lịch Node.js](https://nodejs.org/en/blog/announcements/evolving-the-nodejs-release-schedule) · [Thông báo OpenAI tháng 6 và cập nhật tháng 7](https://openai.com/index/function-calling-and-other-api-updates/) · [Hồ sơ deprecation OpenAI](https://developers.openai.com/api/docs/deprecations)
- **Chuyển vai trò có thể nhiều người và công bố muộn.** Intel thông báo ngày 02/12/2024 việc Pat Gelsinger nghỉ hiệu lực 01/12 và bổ nhiệm hai đồng CEO tạm quyền David Zinsner và Michelle Johnston Holthaus. Bản thông báo ngày 12/03/2025 nêu Lip-Bu Tan có hiệu lực 18/03. Chức CEO Intel Products của Holthaus và chức đồng CEO Intel Corporation thuộc hai phạm vi. Hồ sơ 8-K cũng nêu ngày quyết định hội đồng 10/03, khác ngày công báo và ngày hiệu lực. [Intel, Gelsinger và đồng CEO](https://www.intc.com/news-events/press-releases/detail/1719/intel-announces-retirement-of-ceo-pat-gelsinger) · [Intel, bổ nhiệm Tan](https://www.intc.com/news-events/press-releases/detail/1730/intel-appoints-lip-bu-tan-as-chief-executive-officer) · [8-K Intel](https://www.intc.com/filings-reports/all-sec-filings/content/0000050863-25-000036/intc-20250310.htm)
- **Thương vụ có trạng thái nhiều pha.** Microsoft phát thông báo dự kiến mua Activision Blizzard ngày 18/01/2022. Hồ sơ công ty ghi hoàn tất ngày 13/10/2023. Cùng một deal có định danh riêng, và chỉ bằng chứng về hoàn tất mới hỗ trợ suy luận quyền sở hữu có hiệu lực. [Thông báo dự kiến](https://news.microsoft.com/source/2022/01/18/microsoft-to-acquire-activision-blizzard-to-bring-the-joy-and-community-of-gaming-to-everyone-across-every-device/) · [Hồ sơ ngày hoàn tất](https://microsoft.gcs-web.com/static-files/c341aabc-d0d9-4608-89e1-906895fd0e45)

### Inferences

| Chủ đề | Đơn vị theo dõi và khả năng biến động | Vai trò đề xuất |
|---|---|---|
| Vòng đời phần mềm, nền tảng hoặc dịch vụ AI | `product_family × support_channel × scope`, cạnh còn hỗ trợ/đang phục vụ có thể thêm, kết thúc hoặc cùng tồn tại. Một phiên bản bị bỏ vẫn được định danh bằng cạnh `version_of`, giúp có thể xếp hạng nhầm một đáp án cũ trong chẩn đoán. | Ưu tiên pilot v4. Bắt đầu với các dòng có tài liệu chính chủ có ngày hiệu lực và bằng chứng phiên bản. Mở nhiều dự án hoặc nhà cung cấp độc lập để tránh một đợt release thông báo hàng loạt quyết định mọi transition. |
| Vai trò lãnh đạo hoặc nhà vận hành | `org × role × scope`, có thay người rõ và có ca tạm quyền hai người. Cần chứng cứ trước, ngày hiệu lực và phạm vi công ty con. | Nhóm câu hỏi bổ sung hoặc thử thách. Tần suất thay theo tổ chức cần đo trước khi dùng làm phần chính của H1. |
| M&A và vòng đời thỏa thuận | `deal_id` cùng actor role, target, phase, và scope nếu nhiều nước hoặc nhiều bên. Trạng thái `announced/signed/closed/cancelled` thay đổi cạnh pha, còn `owns` cần căn cứ riêng. | Thử thách nhiều pha và bằng chứng trễ, khác với quyền sở hữu hiện hành. Báo theo episode giao dịch thay vì số bài. |
| Tin ra mắt hoặc hợp tác nói chung | Nguồn dễ nêu việc ra mắt và kế hoạch hợp tác. Phát biểu “hợp tác” có thể nằm trong một thông báo ký, khai trương hoặc vận hành với các bằng chứng khác nhau. | Dùng làm ngữ cảnh và đối chiếu. Cần thông báo hiệu lực phạm vi hoặc chấm dứt cụ thể mới đo được trạng thái sống của quan hệ hợp tác. |

1. Khung chọn **dòng sản phẩm và cửa sổ từ lịch/roster khả dụng ở đầu kỳ**, cùng tiêu chí có tài liệu công khai đủ cho cả thời điểm ổn định và chuyển trạng thái. Không chọn dòng vì thấy RR xấu, drift mạnh hoặc vì đã biết sau kỳ chắc chắn có một thay thế. Có thể huấn luyện và đo dọc trên miền hẹp, báo rõ tổng thể để không khái quát thành mọi tin công nghệ. Tập thách thức chọn theo loại thay đổi có bằng chứng, công bố quy tắc và kết quả riêng. [Khung v4 và các cổng](../../docs/EVOLVING_KG_DATASET_AND_DRIFT_FRAMEWORK_v4.md) · [Sự thiên lệch do chủ đích chọn các fact thay đổi ở CLARK](https://aclanthology.org/2025.findings-naacl.168/)
2. Nếu nguồn tiếng Việt có mở đầu nhưng thiếu pha kết thúc, ghi rõ mẫu số từng tầng và so chẩn đoán lượng chuỗi hoàn chỉnh do tài liệu chính chủ đóng góp. Hai đường khả thi là mở phạm vi minh bạch qua W1 rồi báo riêng tiếng Việt và tài liệu chính chủ, hoặc giữ corpus tin chỉ nghiên cứu trường hợp và dựng đối chứng vòng đời ở bộ riêng. Trang nói về API có thể là tài liệu công khai dạng HTML. Phương thức thu thập nghiên cứu vẫn theo AGENTS và khóa nguồn. [AGENTS §8–9](../../AGENTS.md) · [Đặc tả pipeline](../../docs/data_pipeline_spec.md)

### Gaps

- Các ví dụ đã xác minh trên trang công khai. Chưa xác minh việc kho raw hiện có lưu được đúng phiên bản trước từng cutoff, số tập đoàn/dòng sản phẩm độc lập, hoặc tính đại diện của bất kỳ danh sách ca nào.
- Chưa có dữ liệu về đầy đủ release, phụ thuộc nhà cung cấp, số chuỗi có tác nhân lặp và số đồng thời state change cùng ngày. Các giá trị này phải qua kiểm kê và pilot trước khi chọn lịch hoặc quy mô.

## Làm sao tăng và định lượng độ phủ của quan hệ?

### Takeaway

Đặt mục tiêu **biểu diễn đúng các mệnh đề cần để trả lời câu, và có đủ bằng chứng theo thời gian để dùng chúng**. Mở số nhãn là một biện pháp sau khi đo chỗ thiếu. Phần nối lõi bền vững và cạnh trạng thái cần đi cùng nhau để QA có cả đường lặp và cơ hội đổi đáp án.

### Cited Findings

- T10 v3.3 có 764/1.098 cạnh thuộc ba nhãn. Trong 35 câu rà tay, 28 dùng `partners_with`, năm thực thể chiếm 23 đáp án. Qua chín chuyển tiếp không có cạnh bị mất. Đây là kết quả Dev của corpus và bộ sinh QA này. Cần phân nhóm nguyên nhân vì chỉ số trên 35 câu không ước lượng tổng thể. [Kiểm toán canonical v3.3 và mẫu QA](<../../reports/Thiết kế lại dữ liệu KG.md>) · [Handoff, L14–L28](../../docs/HANDOFF_20261122_DATASET_REDESIGN.md#L106)
- Pilot X1 khóa mười nhãn cũ và đo trích xuất trong phạm vi đó. Pilot mở v4 đã có thiết kế thử 24 nhóm, theo hai nguồn × ba cửa sổ × bốn nhóm nếu kho đủ. Quy trình dự kiến gán tự do độc lập trước đối chiếu `EXACT/PARTIAL/OUTSIDE/UNRESOLVED`. DWIE là đối chiếu về thiết kế ontology từ dữ liệu, Re-DocRED cho thấy phải tính cả fact bị bỏ sót trong quá trình gán nhãn. [Brief pilot mở](../../docs/superpowers/plans/2026-11-23-v4-pilot-kham-pha-quan-he.md) · [X1](../../configs/x1_reextraction_pilot_v34.yaml) · [DWIE](https://arxiv.org/abs/2009.12626) · [Re-DocRED](https://aclanthology.org/2022.emnlp-main.580/)

### Inferences

1. **Chốt các mẫu câu năng lực trước.** Khởi điểm là “Dòng sản phẩm do X phát hành/duy trì còn phiên bản nào được hỗ trợ ở kênh K tại T?”, “Bản nào của dự án P hiện là bản mặc định thực hiện công việc C, nếu có?”, “Ai đang giữ chức vụ tại tổ chức quản lý sản phẩm P tại T?”. Từ đường hai bước xác định vai, hướng và khoảng hiệu lực cần biểu diễn. Một câu về phiên bản hỗ trợ có thể có tập đáp án, và chỉ dùng “mặc định” nếu nguồn có quy tắc chọn thật.
2. **Dùng ít nhóm nghĩa có thể kiểm chứng.** Các ứng viên trong pilot gồm `version_of(version, product_family)`, `maintains(org, product_family)` để nối dài lịch sử, `supports_at(scope, version)` và `default_version_at(scope, version)` cho tập phiên bản phục vụ/đề xuất mặc định có căn cứ. Biểu diễn `release`, `deprecation_notice`, `end_support`, `migration_recommendation` bằng fact/event phiên bản hóa có vai và ngày. `supports_at` có thể nhiều đối tượng cùng hiệu lực. `default_version_at` chỉ độc quyền nếu chính sách theo scope chứng minh. Lưu ý một API có mặt trong một bản phần mềm cụ thể là thuộc tính của chính phiên bản ấy. Không xóa thuộc tính lịch sử đó khi phiên bản API hết được phục vụ trong một bản mới.
3. **Đo bốn lớp trước và sau đổi ontology.** (1) `C_sem = Σ w_i M_i / Σ w_i D_i` đo tỷ lệ `EXACT` trong mọi mệnh đề thuộc phạm vi có chứng cứ được gán mở. `D_i` gồm nhãn ngoài schema, `w_i = 1/π_i` ở nhóm tin được chọn ngẫu nhiên. Báo bản theo CQ và các tầng, thêm trung bình macro theo CQ có mẫu số và theo tầm quan trọng CQ đã chốt từ thiết kế. (2) Recall trên Gold mở/xác nhận và precision theo claim, giữ sai sót schema tách lỗi extractor. (3) Tỷ lệ fact trạng thái có thể xác định tại cutoff, với bảng active/expired/future/unknown theo phạm vi và kỳ. (4) Tỷ lệ câu–mốc có đường hợp lệ và đủ support. Một quan hệ có nhiều claim vẫn có thể yếu ở lớp thời gian hoặc QA. Mẫu số bằng 0 là không xác định. Tầng ít đếm cần công bố số nhóm tin độc lập và bất định.
4. **Bổ sung theo chỗ đứt gãy.** Lớp `OUTSIDE` nhiều và có bằng chứng đầy đủ thì thêm/tách nhãn theo CQ, kèm luật và phản ví dụ. `PARTIAL` nhiều vì mất scope thì bổ sung vai/qualifier trước khi nghĩ thêm một predicate. Thiếu căn cứ thời gian yêu cầu tìm thông báo đúng phiên bản. Độ tập trung mạnh theo nguồn, theo sản phẩm hoặc theo kỳ thì thay phân tầng hoặc tăng theo dõi cohort, không tạo nghịch đảo, cạnh suy ra và bản sao chỉ để tăng bậc. Đếm một episode có nhiều bản tin là một ca biến động, đồng thời giữ danh sách nguồn chứng minh của ca.

### Gaps

- Chưa có `C_sem` hoặc khoảng tin cậy v4. Mẫu X1 không thể điền giá trị thay thế. Mẫu khai phá dự kiến 24 nhóm giúp thấy lỗ hổng và kiểm chi phí rubric, chưa đủ mặc định để chứng nhận từng nhãn.
- Điều kiện hỗ trợ từng nhãn, trọng số CQ và phép chiếu các role/qualifier vào KG cần được chọn sau Dev và đăng ký trước xác nhận. Cần duyệt riêng câu về nhãn trạng thái quá dễ đoán vì tên phiên bản lộ thông tin thứ tự.

## Nên chọn quy mô và lịch thu thập như thế nào?

### Takeaway

Đo quy mô theo **số slot trạng thái được theo dõi đủ lâu, số episode có căn cứ và số chuyển tiếp còn đủ câu sử dụng sau lọc**. Số bài báo và số bộ ba đứng sau các đơn vị đó.

### Cited Findings

- Protocol hiện có 8–12 snapshot, mục tiêu 10, tuyển chọn bằng thuật toán đã đăng ký và không dùng điểm QA để tối ưu. V3.3 N1 có cấu hình panel thô rất lệch, 1 dòng và 259 dòng ở hai chuyển tiếp được nêu. Chỉ 404 dòng/127 câu/7 cụm hữu dụng. Các cửa sổ cách nhau không đều trong handoff. [Protocol](../../configs/protocol_v1.yaml) · [Handoff v3.3](../../docs/HANDOFF_20261122_DATASET_REDESIGN.md#L109) · [N1 H1](../../outputs/n1_h1_v33/20261117T201007Z_19ea4bcf/h1/n1_h1_report.json)
- PAT-Questions giữ mẫu nhiều bước khi cập nhật đáp án qua hai thời kỳ. TIME-News tạo tập timeline nhiều ngày. Phương pháp của họ gợi các cách lọc trường hợp và phân tách câu, còn chứng minh hiệu lực theo phiên bản biết được tại mỗi cutoff và số chuyển tiếp yêu cầu phải làm cho v4. [PAT-Questions](https://aclanthology.org/2024.findings-acl.777/) · [TIME](https://proceedings.neurips.cc/paper_files/paper/2025/hash/84f1e188c2be52f89f6e206bc37d092d-Abstract-Datasets_and_Benchmarks_Track.html)

### Inferences

1. Roadmap thận trọng là (a) thử 24 nhóm tin độc lập để gán mở nếu tầng đủ, (b) chọn một danh sách thử nhỏ nhiều dòng sản phẩm đồng thời với văn bản và phiên bản nguồn đã có để xác minh chuỗi giữ/swap/kết thúc, (c) lập bảng `scope × transition` ghi `N_slots_known`, `N_slots_verified`, `#adds`, `#expiries`, `#confirmed_swaps`, nguồn bằng chứng, số query đủ support non-OOV. Nếu cần phạm vi truy hồi dài hơn, đưa nhiều độ dài và nhiều kỳ vào mô phỏng Dev. Lịch 10 snapshot là mục tiêu thử trong số ràng buộc đã duyệt. Số anchor/câu và độ dài thực tế là đầu ra của thăm dò khả thi, không lấy từ leaderboard.
2. Dự toán bằng cách đo yield trên mỗi tầng. Ví dụ nếu giả định thăm dò 0,20 episode thay thế độc lập trên một nhóm tin và mục tiêu giả định là 60 episode, cần khoảng 300 nhóm trước khi bù phân tầng và bất định. Các con số chỉ minh họa phép lập ngân sách. Phải đo suất theo nhóm câu chuyện/episode, tránh đếm nhiều tin tường thuật cùng đợt hoặc hai lớp cạnh cùng một thay thế thành nhiều ca độc lập. Cutoff có gap quá ngắn cho luồng evidence hoặc quá dài gom nhiều lần đổi có thể làm mất thông tin, cần báo biến động nội cửa sổ chứ không khẳng định delta ròng đo được mọi chuyển trạng thái.
3. Với từng transition, ghi tỷ lệ slot hoặc thực thể cũ đổi lân cận theo hướng và loại trên tổng đủ quan sát, số đổi trạng thái cùng bậc, số ending theo scope, số đổi do mapping/sửa nguồn. Giữ các strata ổn định có đủ bằng chứng để so. Mỗi tiêu chí chọn kỳ phải mù RR, MRR, drift và kết quả H1. Nếu trong khung lịch/số snapshot được duyệt không thể đủ cụm hữu dụng, báo thiếu khả thi và xử lý bằng thiết kế mới có phê duyệt.

### Gaps

- Chưa biết liệu miền vòng đời có đủ thay thế phân tán ở 8–12 snapshot, đủ graph nối không gian/anchor và đủ `q_id` theo dõi lặp trong nguồn hiện tại. Để chốt quy mô cần ước lượng mất support, phân bố cỡ cụm, phụ thuộc giữa kỳ và Monte Carlo power từ Dev độc lập.
- Phiên bản nguồn nào được coi là công bố đầy đủ, loại chuẩn snapshot calendar nếu đổi và mức yêu cầu mạnh đến đâu cho nhóm hiếm là quyết định của giao thức. Các ví dụ ngoài chỉ là tham chiếu phương pháp.
