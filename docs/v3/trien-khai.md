# F11 · Chuẩn bị staging V3 và vận hành

## Trạng thái và giới hạn

F11 chuẩn bị cấu hình mẫu, quy trình và kiểm tra cục bộ. Staging thực chưa được cấp hạ tầng, tên miền, ngân sách hoặc quyền triển khai. Mọi lệnh trong phần **Triển khai sau phê duyệt** là hướng dẫn cho người vận hành sau khi Chủ dự án duyệt đích cụ thể. Chưa chạy các lệnh đó trên staging.

Mốc đầu vào F10 là `50a5212f64b98d69e5e1cd4bacb91947e9239f4b`. [CI của mốc này](https://github.com/quan0604/NTELLIGENT-PORTFOLIO-RISK-MANAGEMENT/actions/runs/50256984378) hoàn tất thành công. CI không chứng minh staging đã triển khai. F10 dùng TLS tự ký. Google OAuth thật và SMTP thật vẫn chưa được kiểm trên staging.

Mốc chuẩn bị staging F11-FIX2 là `bbe27aef2cfc10fded85b55f31f3fc2e8dc4ece4` (preflight fail-closed đã qua QA) với [CI tương ứng](https://github.com/quan0604/NTELLIGENT-PORTFOLIO-RISK-MANAGEMENT/actions/runs/50342446052). Phương án hạ tầng khuyến nghị, dự toán có điều kiện và thiết kế ingress trình Chủ dự án duyệt nằm ở mục **Phương án khuyến nghị trình duyệt** bên dưới; chưa có quyết định nào trong các mục đó được coi là đã duyệt.

### Đối chiếu chỉ đọc ngày 18/12/2026

| Mục | Quan sát tại máy kiểm |
|---|---|
| V3 `9443` / `9080`, Mailpit `9025` | Các container backend, worker, maintenance, feed, frontend, edge, PostgreSQL và Mailpit đang healthy. Health HTTPS trả `200` khi bỏ qua lỗi trust. Entry `/assets/index-DhwOal0t.js` chứa `mountV3`, không chứa `mountV2`. |
| V2 `8443` | Health trả `200` khi bỏ qua lỗi trust. Entry `/assets/index-Deb9za78.js` chứa `mountV2`. |
| TLS | `curl` kiểm trust nghiêm ngặt tại `localhost:9443` và `localhost:8443` đều exit `60`, CA chưa được tin cậy trên máy kiểm. |
| Revision DB | V3 `0021_password_reset_tokens`, V2 `0010_price_rules`. Chỉ đọc `alembic_version`. |
| OAuth | `/api/v1/auth/providers` của V3 trả `google=false`. Chưa thực hiện đăng nhập Google thật. |
| Image V3 | Backend `sha256:68a84c49deaeac8340a65412dfe227368710a66a4b1ca1f9f6e52031b918e0f1`; feed `sha256:865e6ea99bd98c9061b74807f9ffaf785e873a58f1d1e32dc697ef0aad096743`. Hai ID khác nhau. |
| Frontend và edge V3 | Image ID lần lượt `sha256:13062dd99c4da8bceaefa887d7c2d913ff8b81d2ef2f18f13f56c1989db539df` và `sha256:03f9c8c1eba205550d992ec2b069f15396ae4a722fc42af9f35c9d230dc6c78b`. Nhãn revision frontend quan sát được là `d5fb0119cf5c6a94cba03474ccc841bbe037fa87`; edge không có nhãn revision. |

Fingerprint SHA256 của 179 tệp Python trong `app` và `migrations` của backend và feed đều là `edcd448ca6d98819742b53c3f8020cfeb21bf05aac1783cc93551d0a972a7a93` theo cùng thuật toán sắp xếp đường dẫn tương đối và nội dung. Kết quả này xác nhận tập tệp đã so khớp. Hai image vẫn có ID khác nhau và chưa có bằng chứng digest registry hoặc provenance chứng minh chúng đồng nhất. Image ID backend đang được container sử dụng không truy xuất được qua `docker image inspect` bằng ID tại lượt kiểm này. Không recreate stack để làm khớp ID.

Kiểm lại read-only ngày 19/12/2026: V3 `9443` và V2 `8443` đều health `200` khi bỏ qua trust, kiểm trust nghiêm ngặt vẫn lỗi chứng chỉ tự ký như cũ, V3 `/api/v1/auth/providers` trả `google=false`, tên entry trùng ảnh chụp 18/12 (`index-DhwOal0t.js` cho V3, `index-Deb9za78.js` cho V2), mọi container của các stack hiện hữu healthy và không thay đổi image/cấu hình/dữ liệu nào.

Các ID và trạng thái trên là ảnh chụp tại thời điểm kiểm. Trước mọi thao tác staging, lấy lại trạng thái và xác minh SHA, digest, revision. Health của tiến trình feed không chứng minh dữ liệu đang mới.

## Quyết định cần Chủ dự án

| Quyết định | Phương án để xem xét | Trạng thái và người chốt |
|---|---|---|
| Nhà cung cấp và vùng dữ liệu | VM tự quản trên AWS EC2, Azure VM hoặc Google Compute Engine. Chọn vùng theo yêu cầu lưu trú dữ liệu, độ trễ, khả năng vận hành và quyền truy cập. | Chưa chọn · Chủ dự án và phụ trách hạ tầng |
| Máy và lưu trữ | Đề xuất điểm khởi đầu để đo tải là VM 4 vCPU, 8 GiB RAM, đĩa bền có mã hóa cho PostgreSQL và báo cáo. Dung lượng chọn theo kích thước DB, tăng trưởng, snapshot và khoảng trống khôi phục. Số đo một thời điểm của V3 cục bộ không phải phép đo tải staging. | Chưa chốt · Hạ tầng xác nhận loại đĩa, IOPS, dung lượng và kết quả thử tải |
| Ngân sách | Tính VM theo giờ chạy, đĩa, snapshot, egress, ingress/TLS, DNS, kho image, log, SMTP và thuế. Chốt trần tháng và người nhận cảnh báo chi phí. | Chưa có báo giá hoặc ngân sách được duyệt |
| Domain, DNS, TLS | Chọn hostname riêng, chủ DNS, chứng chỉ CA được máy khách tin cậy, nơi giữ và luân chuyển khóa. Ingress chỉ chuyển tiếp tới edge loopback trên cùng VM. | Chưa có hostname hoặc quyền đổi DNS |
| Google OAuth | Web client thử riêng trong Google Cloud, danh sách test users, callback chính xác theo hostname đã duyệt. Người được ủy quyền trực tiếp nhập thông tin Google. | Chưa cấp client hoặc quyền kiểm thật |
| SMTP | Chọn sandbox có STARTTLS, sender và danh sách người nhận thử được duyệt. Giới hạn nhận/gửi tại sandbox. | Chưa chọn nhà cung cấp, chưa gửi thư |
| Backup và phục hồi | Đề xuất backup hằng ngày và trước mỗi nâng cấp, giữ 14 ngày, bản sao mã hóa ở nơi độc lập. Mục tiêu đề xuất RPO 24 giờ, RTO 4 giờ cần diễn tập và phê duyệt. | Chưa duyệt lịch, retention, RPO/RTO hoặc người trực |
| Giám sát và vận hành | Đề xuất cảnh báo API lỗi liên tiếp, worker thất bại, feed stale, đĩa trên 75% và 85%, backup quá hạn, TLS sắp hết hạn. Chọn ngưỡng, người nhận, thời gian trực và quy trình xử lý. | Chưa phê duyệt · Người vận hành và Chủ dự án |

Nguồn tham khảo ngày 18/12/2026 gồm [AWS EC2 pricing](https://aws.amazon.com/ec2/pricing/), [Azure Pricing Calculator](https://azure.microsoft.com/en-us/pricing/calculator/), [Google Cloud VM pricing](https://cloud.google.com/products/compute/pricing) và [Google OAuth cho ứng dụng web](https://developers.google.com/identity/protocols/oauth2/web-server). Chưa lập báo giá do thiếu vùng, cấu hình cuối, thời gian chạy và lưu lượng. Người phụ trách lưu dự toán có ngày, tiền tệ, giả định và link bộ tính giá trước khi duyệt.

Tổng dự toán tháng bằng số giờ VM nhân đơn giá tại vùng đã chọn, cộng đĩa, dung lượng snapshot và bản sao, lưu lượng ra, ingress, DNS, registry, log, SMTP và thuế. So sánh phương án chạy liên tục với lịch tắt staging đã duyệt. Kiểm dự toán theo mức tăng trưởng và thời gian khôi phục trước khi chốt trần.

### Phương án khuyến nghị trình duyệt (19/12/2026)

Chưa có hostname, vùng, ngân sách hay quyền nào được suy đoán là đã duyệt. Mọi con số dưới đây là **ước tính có điều kiện** để Chủ dự án chọn và chốt trần trước khi cấp phát; giá tại ngày tra, chưa gồm thuế, phải xác nhận lại trên trang giá/máy tính của tài khoản thật ở thời điểm duyệt.

**Khuyến nghị:** một VM Linux tự quản đặt tại **Singapore** (`asia-southeast1` trên Google Cloud hoặc `ap-southeast-1` trên AWS — gần Việt Nam về độ trễ, vùng dữ liệu thử được nêu rõ để Chủ dự án xác nhận), chạy liên tục trong cửa sổ kiểm (hoặc tắt theo lịch nếu Chủ dự án chọn tiết kiệm), kèm reverse proxy trên chính VM làm ingress. Lý do: toàn bộ stack staging là Docker Compose một máy (8 service, không publish cổng nào ngoài edge loopback), nên VM đơn là đúng quy mô; tách dịch vụ managed (RDS/Cloud SQL, load balancer) chỉ thêm chi phí và lệch khỏi cấu hình đã kiểm mà không cần cho staging thử. Registry ảnh riêng (ECR/Artifact Registry của cùng nhà cung cấp) chứa image theo digest; bucket object mã hóa cùng vùng chứa backup với vòng đời xóa sau 14 ngày.

| Hạng mục | Khuyến nghị | Lựa chọn thay thế |
|---|---|---|
| Máy | GCP `e2-standard-2` (2 vCPU/8 GiB) nếu chưa có sẵn quan hệ tài khoản; đủ cho test thủ công ít người dùng song song (tổng hạn mức RAM của 8 container là 2.816 MiB ≈ 2,75 GiB theo cấu hình hợp nhất — trong đó migrate 512 MiB chỉ chạy tạm thời, ổn định khoảng 2,25 GiB — cộng hệ điều hành/Docker/ingress và page cache trên VM 8 GiB) | AWS `m5.large` (2 vCPU/8 GiB) nếu Chủ dự án đã có tài khoản AWS; hoặc nâng 4 vCPU/16 GiB (`e2-standard-4` / `m6i.xlarge`) nếu cần diễn tập tải — mọi lựa chọn đều on-demand, không cam kết dài hạn |
| Lưu trữ | Đĩa mã hóa của nhà cung cấp: gốc ~30 GB + dữ liệu PostgreSQL/báo cáo ~50 GB (tổng ~80 GB); snapshot hằng ngày, bản backup `pg_dump -Fc` + tar báo cáo mã hóa lên bucket riêng, giữ 14 ngày | Tách đĩa dữ liệu riêng để thay đĩa độc lập; không dùng đĩa cục bộ không mã hóa |
| Mạng/ingress | Chỉ mở 443 công cộng; 22 chỉ từ IP của người vận hành, khóa SSH; reverse proxy trên host (Caddy/nginx) kết thúc TLS công khai rồi chuyển tới `https://127.0.0.1:<cổng edge>` (xem thiết kế ingress bên dưới) | Tắt VM theo lịch ngoài giờ kiểm (tiết kiệm tiền điện toán, vẫn trả đĩa/snapshot) — cần lịch cố định và chấp nhận gián đoạn |
| TLS/DNS | Chủ domain cấp subdomain staging + quyền sửa DNS (bản ghi A, TTL 300 khi thiết lập); chứng chỉ Let's Encrypt cấp/gia hạn tự động bằng **DNS-01** (khuyến nghị — xem mục TLS bên dưới), phân phối chỉ đọc tới cả ingress trên host và edge qua `IPRM_STAGING_TLS_DIR` | TLS-ALPN-01 qua Caddy làm ingress chỉ khi DNS không có API; CA nội bộ không dùng cho OAuth thật vì callback phải là hostname tin cậy công khai |
| OAuth/SMTP thử | Google Cloud Web client riêng (External/Testing, test users do Chủ dự án cấp), secret chỉ nhập trên VM qua env-file; SMTP sandbox có STARTTLS, người nhận là hộp thử đã duyệt | Không có lựa chọn thay thế dùng OAuth/SMTP thật trong lần kiểm này |

**Dự toán có điều kiện — CHƯA CHỐT, không phải báo giá hay trần đã duyệt (USD/tháng, chưa gồm thuế/phí, đối chiếu giá chính thức ngày 19/12/2026; phải xác nhận lại trên trang giá của tài khoản/vùng thật tại thời điểm duyệt):**

Đơn giá dùng để tính (đã đối chiếu theo **đúng vùng Singapore**): điện toán on-demand Linux — GCP `e2-standard-2` $0,0827/giờ, `e2-standard-4` $0,1653/giờ (`asia-southeast1`); AWS `m5.large` $0,12/giờ, `m6i.xlarge` $0,24/giờ (`ap-southeast-1`). Đĩa: AWS gp3 **$0,096/GB-tháng tại Singapore** (không dùng giá $0,08 của `us-east-1`); GCP pd-balanced ~$0,11/GB-tháng tại Singapore. Snapshot lưu trữ: AWS EBS snapshot tại Singapore $0,05/GB-tháng theo dung lượng đã lưu; GCP không có một mức snapshot duy nhất cho mọi vùng/loại — tra SKU ngày 19/12/2026 cho thấy Standard snapshot storage công bố $0,000068493/GiB-giờ (≈$0,05/GiB-tháng ở mức cơ sở us-central1 trên trang Disk and image pricing) trong khi Balanced PD *Instant* Snapshot tại `asia-southeast1` là $0,11/GiB-tháng, nên ước tính GCP dùng khoảng thận trọng $0,05–0,11/GiB-tháng cho snapshot thường của đĩa balanced tại Singapore và **CHƯA CHỐT** mức chính xác cho tới khi chọn loại snapshot (standard hay instant) trên tài khoản thật. Đơn vị: GCP tính theo GiB tường minh, AWS ghi GB trong bảng giá — bảng dùng chung số giả định cho cả hai nên sai số chuyển đổi đơn vị tối đa ~7% trên thành phần đĩa/snapshot đã nằm trong các khoảng làm tròn. Địa chỉ IPv4 công cộng: **cả hai nhà cung cấp đều tính $0,005/giờ ≈ $3,65/tháng cho mỗi địa chỉ đang dùng** (AWS tính cả địa chỉ nhàn rỗi; GCP tính $0,01/giờ cho static để không/giữ chỗ chưa gắn). Registry: $0,10/GB-tháng (ECR mọi vùng gồm Singapore; Artifact Registry sau 0,5 GiB đầu miễn phí/toàn tài khoản thanh toán). Bucket backup: S3 Standard Singapore $0,025/GB-tháng; GCS regional Singapore cùng bậc ~$0,02/GB-tháng. Egress: AWS Singapore $0,12/GB cho bậc đầu sau **100 GB miễn phí đầu tiên trên toàn tài khoản AWS**; GCP mặc định **Premium tier** tính theo đích (xuất sang APAC trừ Hàn/Indonesia $0,12/GiB bậc đầu sau 1 GiB đầu của SKU đích), còn **Standard tier** (chỉ khi chọn tường minh lúc tạo IP) miễn 200 GiB đầu trên toàn tài khoản rồi $0,085/GiB — ước tính dưới đây giả định Premium tier làm cận thận trọng. Hạn miễn phí của mọi nhà cung cấp đều tính **trên toàn tài khoản**, có thể đã bị dùng bởi tài nguyên khác, nên bảng tính **theo giá gộp trước khi trừ hạn miễn** trừ dòng egress ghi rõ điều kiện.

| Thành phần / tháng | GCP `e2-standard-2` chạy liên tục 730 giờ | AWS `m5.large` chạy liên tục 730 giờ | GCP tắt theo lịch ~264 giờ | AWS tắt theo lịch ~264 giờ |
|---|---|---|---|---|
| Điện toán (730 giờ, hoặc 264 giờ khi tắt theo lịch) | ~60,4 | ~87,6 | ~21,8 | ~31,7 |
| IPv4 công cộng tĩnh (giữ địa chỉ/DNS ổn định khi tắt máy) | ~3,7 | ~3,7 | ~3,7 (static gắn VM đã dừng vẫn tính tại GCP; Elastic IP giữ chỗ vẫn tính tại AWS) | ~3,7 |
| Đĩa ~80 GB (tính cả khi VM dừng, đến khi xóa) | ~8,8 | ~7,7 | ~8,8 | ~7,7 |
| Snapshot, dung lượng đã lưu giả định trung bình ~50 GB/GiB (GCP theo khoảng SKU ở trên) | ~2,5–5,5 | ~2,5 | ~2,5–5,5 | ~2,5 |
| Registry, giả định lưu ~5 GB nhiều lớp dùng chung | ~0,5 | ~0,5 | ~0,5 | ~0,5 |
| Bucket backup, giả định lưu trung bình ~30 GB trong 14 ngày (chưa gồm request không đáng kể) | ~0,6 | ~0,8 | ~0,6 | ~0,8 |
| Egress, giả định ~50 GB/tháng ra Internet | ~0–6 (Premium ~$0,12/GiB; Standard trong hạn 200 GiB miễn phí/toàn tài khoản thì ~0) | ~0–6 (trong hạn 100 GB miễn phí/toàn tài khoản thì ~0, vượt thì $0,12/GB) | ~0–2 | ~0–2 |
| **Tổng các thành phần trên (chưa thuế/phí)** | **~76–85** | **~103–109** | **~38–43** | **~47–49** |

Phương án 4 vCPU/16 GiB chạy liên tục chỉ thay dòng điện toán bằng GCP ~120,7 hoặc AWS ~175,2, các dòng còn lại giữ nguyên: tổng tương ứng **~137–146 (GCP)** / **~190–196 (AWS)**, chưa thuế/phí. Tắt theo lịch mà dùng IP ephemeral (tự giải phóng khi dừng ở cả hai nhà cung cấp) thì bỏ dòng IPv4 nhưng mỗi lần khởi động lại phải cập nhật bản ghi DNS và chờ lan truyền DNS (TTL 300 vẫn cần vài phút chờ), đồng thời không truy cập được trong giờ tắt — chỉ chọn khi Chủ dự án chấp nhận và có thao tác cập nhật DNS tự động/đã duyệt; khuyến nghị giữ IP tĩnh cho staging có OAuth vì hostname/callback phải ổn định. Domain có sẵn coi như 0 trong tháng đầu (gia hạn ~10–15 USD/năm nếu mua mới); Let's Encrypt và SMTP sandbox ở hạn miễn phí/thấp không cộng trong bảng.

**Về trần:** các tổng trên **chưa gồm thuế và phí thanh toán** (thuế suất tùy thực thể sở hữu tài khoản thanh toán). Mọi con số như “~120 USD cho liên tục / ~60 USD cho tắt theo lịch” ở bản trước chỉ là **đề xuất để Chủ dự án chốt**, nay ghi rõ là **CHƯA CHỐT và chưa gồm thuế**: nếu Chủ dự án đặt trần cứng, giá trị trần phải được định nghĩa là tổng hóa đơn thực tế (gồm thuế/phí) và cài thành ngân sách/cảnh báo cứng ngay trong tài khoản trước khi cấp phát; vượt trần hoặc chạm ngưỡng cảnh báo 80% phải dừng và báo lại, không tự nâng. Nguồn đối chiếu ngày 19/12/2026: [AWS EC2](https://aws.amazon.com/ec2/pricing/), [AWS EBS](https://aws.amazon.com/ebs/pricing/), [AWS VPC (IPv4)](https://aws.amazon.com/vpc/pricing/), [AWS ECR](https://aws.amazon.com/ecr/pricing/), [AWS S3](https://aws.amazon.com/s3/pricing/), [Google Cloud Compute Engine](https://cloud.google.com/compute/all-pricing), [Google Disk and image pricing](https://cloud.google.com/compute/disks-image-pricing), [Google VPC network pricing](https://cloud.google.com/vpc/network-pricing), [Google Artifact Registry](https://cloud.google.com/artifact-registry/pricing). Biến còn thiếu để thành báo giá: nhà cung cấp/vùng được duyệt, số giờ chạy và loại IP, lưu lượng egress thật theo đích, kích thước DB/ảnh/snapshot thật, thực thể thanh toán và thuế áp dụng.

**Thiết kế ingress tới edge loopback (không sửa code trong lần chuẩn bị này):**

- Reverse proxy trên host nghe 443 công cộng; **SNI lạ bị từ chối ngay ở handshake TLS** (client chỉ thấy lỗi handshake/alert, chưa có mã HTTP nào) — đây là lớp bảo vệ đầu tiên khi không có chứng chỉ mặc định cho tên lạ. Nếu handshake qua được (SNI khớp một server đã cấu hình) nhưng `Host` lạ, server mặc định trả **HTTP 421**; hai hiện tượng này phải phân biệt khi nghiệm thu (xem kiểm TLS bên dưới), không gộp thành một. Chuyển tiếp HTTPS tới edge tại `127.0.0.1:<IPRM_STAGING_HTTPS_PORT>` và xác minh chứng chỉ edge bằng CA hệ thống (edge dùng cùng chứng chỉ công khai gắn chỉ đọc); đặt `X-Forwarded-For` (IP khách thật), `X-Forwarded-Proto: https`, `X-Forwarded-Host: <hostname>`.
- IP thật cho rate-limit và audit: edge hiện **ghi đè** `X-Forwarded-For` bằng `$remote_addr` của chính nó (loopback/ingress) — giữ nguyên vì đây là chốt an toàn để backend chỉ tin peer trong mạng `iprm_api` và Internet không giả mạo được header. Hệ quả phải chấp nhận khi nghiệm thu: **giới hạn đăng nhập theo IP tại edge là một thùng dùng chung** cho mọi khách (khớp theo địa chỉ ingress/loopback), còn giới hạn theo IP thật đặt **tại ingress trên host** (theo `$remote_addr` trước chuyển tiếp, áp cho đường đăng nhập) mới phân biệt được từng khách. Nhật ký kiểm toán của ứng dụng sẽ ghi IP của ingress/loopback, không phải IP khách thật; IP thật chỉ có ở log access đã khử của chính ingress trên host — bằng chứng đối chiếu phải lấy ở đó, không kết luận “mất IP khách” hay “có IP khách trong audit app”. Muốn edge tự dùng IP thật thì phải sửa mẫu Nginx edge + test — ngoài phạm vi lần chuẩn bị này, chỉ ghi nhận để Điều phối quyết nếu cần.
- `FORWARDED_ALLOW_IPS` của backend giữ theo subnet `iprm_api` như overlay hiện tại; ingress không nằm trong dải này. HSTS bật tại ingress sau khi TLS/hostname ổn định (edge giữ mặc định 0); cookie Secure/HttpOnly/SameSite do backend phát hành, callback Google là `https://<hostname>/api/v1/auth/google/callback` khớp `IPRM_PUBLIC_BASE_URL`.

**Cấp và gia hạn TLS với firewall chỉ mở 443 (F-STG-01):**

- **Khuyến nghị: DNS-01 bằng certbot** (hoặc lego) với plugin của đúng nhà cung cấp DNS đã duyệt. Thử thách DNS-01 không cần mở cổng vào nào (kể cả 80) — firewall vẫn chỉ mở 443 công cộng đúng như phương án, và hoạt động độc lập với việc ingress là nginx hay Caddy. Điều kiện bắt buộc: Chủ dự án duyệt nhà cung cấp DNS có API và cấp token ở **phạm vi tối thiểu mà nhà cung cấp đó thực tế hỗ trợ** — mục tiêu là chỉ được tạo/sửa bản ghi TXT `_acme-challenge.<hostname>` trong đúng zone, không xóa zone hay đổi bản ghi khác, **nhưng phạm vi tới từng record chỉ là mục tiêu đàm phán, không mặc định khả thi**: có nhà cung cấp cho phép theo từng bản ghi, có nơi chỉ cấp được theo cả zone hoặc theo nhóm quyền DNS rộng hơn. Nếu chỉ cấp được theo zone (hoặc rộng hơn), phải ghi đúng phạm vi thực tế, zone và quyền kèm theo vào hồ sơ trình duyệt để Chủ dự án chấp nhận rủi ro tương ứng của token nằm trên VM, không tự suy giảm thành “quyền tối thiểu” khi thực tế rộng hơn. Token nằm trong tệp trên VM với quyền `0600` của root, ngoài Git, không in ra log/chat; ghi rõ cách thu hồi/xoay token. DNS chưa có API hoặc chưa duyệt phạm vi/token thì **không** tự chuyển sang cơ chế khác và không tự tạo token hay thay DNS.
- Lựa chọn thay thế có điều kiện: **TLS-ALPN-01 qua Caddy làm ingress** (Caddy xử lý thử thách `acme-tls/1` trực tiếp trên 443 mà không cần token DNS) — chỉ chọn khi ingress là Caddy và Chủ dự án chấp nhận thêm Caddy vào thiết kế; với nginx trên host, TLS-ALPN-01 phải tự định tuyến thử thách nên không khuyến nghị. HTTP-01 bị loại vì đòi mở 80.
- Một nguồn cấp duy nhất: Let's Encrypt cho hostname staging (điều kiện dùng: DNS phân giải đúng về VM tại thời điểm thử thách, giới hạn cấp của CA được tôn trọng). Phân phối bằng deploy-hook của certbot sau mỗi lần cấp/gia hạn thành công: cài `fullchain.pem` → `<TLS_DIR>/cert.pem` (`0644`) và `privkey.pem` → `<TLS_DIR>/key.pem`, thư mục TLS chỉ có quyền cho các tiến trình cần đọc. Quyền của key **theo đúng ingress được chọn**, không giả định mọi dịch vụ đều chạy root: với **nginx trên host**, tiến trình master chạy root nên key `0600` chủ root và thư mục `0700` root là đủ; với **Caddy trên host**, tiến trình thường chạy user riêng (ví dụ `caddy` theo systemd, không mặc định root) nên key phải để `0640` chủ root thuộc đúng group mà user chạy ingress thuộc về (ví dụ group `ssl-cert` trên Debian/Ubuntu) hoặc ACL tối thiểu cho đúng user đó, thư mục `0750` cùng group — tuyệt đối không mở key `0644`. Master của edge đọc key qua mount khi khởi động/reload; kiểm quyền bằng cách chạy đúng user của ingress thử đọc key (`sudo -u <user ingress> test -r <TLS_DIR>/key.pem`) và xác nhận user không liên quan không đọc được. Nếu ingress là **Caddy tự quản chứng chỉ** (Caddy tự làm ACME kể cả DNS-01 qua libdns provider), chứng chỉ nằm trong thư mục dữ liệu của Caddy với quyền của user đó; khi ấy chỉ một nguồn quản lý hostname (không chạy certbot song song) và cần bước đồng bộ riêng: sao chép cặp chứng chỉ từ thư mục dữ liệu của Caddy sang `<TLS_DIR>` với quyền như trên mỗi lần Caddy gia hạn, rồi reload edge — chưa đồng bộ xong thì chưa coi là gia hạn hoàn tất ở hop edge. Sau khi thay tệp: `nginx -t` rồi reload ingress trên host, và reload edge bằng `dc exec edge nginx -s reload` qua wrapper đã kiểm (hoặc restart riêng edge nếu reload lỗi) — cả hai hop đều phải nhận chứng chỉ mới trước khi coi gia hạn là xong. Kiểm tra định kỳ bằng `certbot renew --dry-run` trên môi trường staging của ACME trước ngày chạy thật (không cấp chứng chỉ thật trong bước chuẩn bị này) và timer `certbot renew` hằng ngày trên VM.
- Kiểm cả hai hop, không dùng `-k` làm bằng chứng trust: (1) hop công khai — `openssl s_client -connect <hostname>:443 -servername <hostname>` cho `Verify return code: 0` và đúng hostname, rồi `curl --fail` không `-k` tới `https://<hostname>/api/v1/health` trả 200; (2) SNI lạ, ví dụ `openssl s_client -connect <IP VM>:443 -servername <host lạ>`, cho lỗi handshake (không có mã HTTP) — phân biệt với (3) SNI đúng hostname staging nhưng header `Host` lạ: `curl --resolve <hostname staging>:443:<IP VM> -H 'Host: <host lạ>' https://<hostname staging>/` (URL và SNI vẫn là hostname staging, chỉ header `Host` bị thay) trả HTTP 421 từ server mặc định; (4) hop ingress→edge — `openssl s_client -connect 127.0.0.1:<IPRM_STAGING_HTTPS_PORT> -servername <hostname>` cho verify 0, và `curl --cacert <CA hệ thống>` qua đường loopback này trả đúng trạng thái ứng dụng. Sau gia hạn chạy lại cả bốn kiểm và lưu kết quả đã che.

**Stream (SSE) và upload qua ingress (F-STG-02):**

- Đối chiếu edge hiện hữu: đường `= /api/v1/stream` đã tắt đệm (`proxy_buffering off`, `proxy_cache off`, `X-Accel-Buffering: no`), `proxy_connect_timeout 5s`, `proxy_read_timeout 1h`; ứng dụng tự đóng luồng sau 600 giây, gửi ping khi không có khung mới ≥15 giây và thăm dò mỗi 1 giây; trình duyệt dùng `EventSource` tự nối lại khi luồng đóng. Ingress **phải khớp** các giá trị này cho đúng đường stream: tắt buffering/cache và nén cho `text/event-stream`, `proxy_read_timeout`/`send_timeout` 1 giờ (lớn hơn xa khoảng cách ping 15 giây và thời lượng tối đa 600 giây của ứng dụng), HTTP/1.1, không đặt giới hạn tốc độ áp lên đường stream. Không đặt timeout mặc định 60 giây của proxy trước luồng này.
- Upload: edge đặt `client_max_body_size 64k` toàn cục và **3m riêng** cho đường nhập sao kê (`POST /api/v1/portfolios/<id>/imports`, tệp ứng dụng chấp nhận tối đa 2 MB, vượt trả JSON `payload_too_large`). Ingress phải đặt `client_max_body_size` đúng **3m** cho đường này (không lớn hơn) và `client_body_timeout` đủ cho tốc độ upload thử đã duyệt; các đường còn lại giữ 64k như edge.
- Tiêu chí nghiệm thu trên staging thật (đến nay **CHƯA KIỂM**, chỉ áp dụng sau khi có staging được duyệt): mở stream qua hostname công khai thấy khung đến ngay (không bị dồn), luồng nhàn rỗi nhận ping trong ≤ ~15 giây, ứng dụng đóng chủ động quanh 600 giây rồi trình duyệt tự reconnect thành luồng mới mà không tải lại trang/checkpoint đúng; upload tệp 2 MB hợp lệ thành công, tệp vượt 3 MB qua ingress trả **413 JSON `payload_too_large`** (không phải trang lỗi mặc định của ingress); ghi lại thời gian, mã trạng thái và kết quả đã che cho từng ca.

**Trình tự triển khai và cổng duyệt** (chi tiết lệnh ở các mục dưới; bước 🔒 cần quyền/quyết định/chi phí riêng và dừng chờ duyệt):

1. 🔒 Chủ dự án duyệt phương án này: nhà cung cấp, vùng, hostname + quyền DNS, trần chi phí, lịch chạy, người trực/cảnh báo, cửa sổ triển khai.
2. 🔒 Cấp VM, VPC/firewall, đĩa mã hóa, bucket backup, registry — chi phí bắt đầu từ đây; ghi danh sách tài nguyên dự kiến và chi phí tối đa vào nhật ký ngoài Git trước khi tạo.
3. 🔒 DNS A trỏ hostname về VM; cấp chứng chỉ bằng DNS-01 (token DNS giới hạn tối đa đã được duyệt) và phân phối xuống ingress + thư mục TLS của edge kèm reload cả hai; kiểm SNI/Host/trust ở cả hai hop như mục TLS (không `-k`).
4. Dựng image từ SHA đã kiểm, đẩy registry, kéo về VM theo digest, đối chiếu `docker image inspect`/revision; env-file bí mật chỉ nhập trên VM.
5. `staging_preflight` đạt → PostgreSQL → migrate → backend/worker/maintenance/feed/frontend/edge (mục 2 của runbook) → kiểm health, revision, entry `mountV3`; feed mặc định `simulated` có nhãn rõ, không hiển thị như live; qua ingress công khai kiểm cả tiêu chí stream/upload ở mục F-STG-02.
6. 🔒 SMTP sandbox: kiểm quên mật khẩu tới người nhận thử đã duyệt; thư lỗi phải có cảnh báo.
7. 🔒 OAuth thử: chạy ma trận 8 kịch bản ở cuối tài liệu với test users (người được ủy quyền tự nhập Google); bằng chứng đã che, không lưu code/token/secret.
8. Backup → phục hồi thử vào project/DB/volume mới → đối chiếu → diễn tập rollback bằng digest cũ + bản `RESTORE_VERIFIED`; ghi RPO/RTO đo thật.

**Điều kiện dừng ngay (không tự xử lý để vượt qua):** sai project/DB/volume/image/tên đích; preflight thất bại ở bất kỳ điểm nào; TLS không tin cậy hoặc sai hostname; callback lệch hostname đã duyệt; nguồn `simulated` bị hiển thị/đối chiếu như live hoặc health feed xanh mà quote stale không cảnh báo; lỗi đối chiếu DB/báo cáo sau migrate/restore; lộ secret trong log/ảnh/bằng chứng; chi phí vượt trần đã duyệt.

**Thông tin Chủ dự án cần cung cấp để chốt:** nhà cung cấp và vùng dữ liệu chấp nhận được (gồm xác nhận dữ liệu thử đặt tại Singapore); hostname staging và người sở hữu/quyền sửa DNS; tài khoản cloud hoặc ủy quyền cấp phát; trần chi phí tháng và người nhận cảnh báo chi phí; lịch chạy liên tục hay tắt theo giờ; danh sách tài khoản Google thử và người nhận SMTP thử; người trực + kênh cảnh báo; cửa sổ triển khai và người phê duyệt rollback.

## Cấu hình mẫu và ranh giới

`deploy/compose.v3.staging.yaml` chỉ dùng cùng `compose.yaml` và `compose.v3.yaml`, trên Docker Compose từ 2.24.4. Tạo project staging riêng bằng `-p`. Các volume và network do project quản lý, không trỏ tới volume website. Chỉ edge publish HTTPS trên `127.0.0.1`; ingress được duyệt trên host chịu trách nhiệm công khai HTTPS. PostgreSQL và hộp thư không publish cổng. Không chồng `compose.mail.yaml` hoặc `compose.v3.mail.yaml` cho staging này.

Overlay xóa `build`, đặt `pull_policy: never` và yêu cầu tham chiếu image theo biến. Người vận hành kiểm dạng `registry/repository@sha256:<64 hex>` và provenance trước khi chạy. Cùng một image backend theo digest được dùng cho migrate, backend, worker, maintenance và feed. Image frontend phải build `VITE_UI=v3`, xóa `VITE_UI_V2` và kiểm entry JS thực có `mountV3`. Không sử dụng tag `local` làm mốc phát hành.

Các biến được cấp từ tệp bí mật staging riêng ngoài Git qua `--env-file` trên host đã duyệt. Giới hạn quyền đọc cho người vận hành. Không dùng `deploy/.env` của website. `SECRET_KEY` và `POSTGRES_PASSWORD` cần giá trị ngẫu nhiên riêng, với mật khẩu DB dạng URL-safe do Compose ghép vào URL. Không đặt khóa vào lệnh, lịch sử shell, ảnh hoặc log. Tham chiếu cần chuẩn bị gồm

- `IPRM_STAGING_BACKEND_IMAGE`, `IPRM_STAGING_FRONTEND_IMAGE`, `IPRM_STAGING_EDGE_IMAGE`, `IPRM_STAGING_POSTGRES_IMAGE`
- `IPRM_STAGING_PUBLIC_BASE_URL` là origin HTTPS đã duyệt, không có path hoặc dấu `/` cuối
- `IPRM_STAGING_HTTPS_PORT`, `IPRM_STAGING_TLS_DIR`, `IPRM_STAGING_API_SUBNET`, `IPRM_STAGING_DATA_SUBNET`, `IPRM_STAGING_WEB_SUBNET`
- `IPRM_STAGING_GOOGLE_CLIENT_ID` và `IPRM_STAGING_GOOGLE_CLIENT_SECRET` chỉ cấp cùng nhau sau khi duyệt OAuth
- `IPRM_STAGING_SMTP_URL`, `IPRM_STAGING_SMTP_FROM`, `IPRM_STAGING_SMTP_USER`, `IPRM_STAGING_SMTP_PASSWORD` chỉ cấp cho sandbox đã duyệt. Overlay bật STARTTLS. Khi URL trống, chức năng gửi thư chưa được xác minh.
- `IPRM_STAGING_HSTS_MAX_AGE` mặc định 0. Chỉ bật sau khi xác minh hostname và TLS ổn định.

Thư mục TLS phải có `cert.pem` và `key.pem` khớp nhau, chứng chỉ chứa hostname staging, chuỗi CA đầy đủ và còn hạn. Edge mount chỉ đọc, bỏ bước tự sinh chứng chỉ demo, dừng khi thiếu hoặc lỗi chứng chỉ. Kiểm tra Nginx trước khởi động. Kiểm tra trust và hostname bằng client thực sau khi ingress hoạt động. Overlay tắt access log và log lỗi chứa request ở cấp server Nginx, đồng thời tắt access log Uvicorn của backend. Thiết lập ingress và hệ thống quan sát chỉ ghi trường đã cho phép, loại query, cookie và token. Kiểm log ứng dụng, mail và ingress bằng dấu thử trước khi mở truy cập. Không tải trace chưa khử dữ liệu lên CI.

Feed mặc định `simulated`, AI `stub` và không truyền khóa AI. Gắn nhãn nguồn mô phỏng trong giao diện. Chỉ thay chế độ feed theo quyết định riêng về nguồn dữ liệu, egress và giám sát freshness. Nếu ingress đứng trước Nginx, địa chỉ mà rate limit của edge thấy có thể là địa chỉ proxy. Cần giới hạn theo IP khách tại ingress đã duyệt và kiểm header tin cậy, tránh chấp nhận `X-Forwarded-For` từ Internet.

## Kiểm cục bộ đã thực hiện

RED kiểm cấu hình staging ban đầu còn kế thừa build và thiếu ràng buộc môi trường. GREEN kiểm tệp YAML và cấu hình Compose hợp nhất với biến giả cố tình đặt giá trị không an toàn. Các phép kiểm xác nhận image, build, cổng, subnet, TLS chỉ đọc, AI stub, feed simulated, origin, proxy và SMTP staging. Một ca kiểm thiếu image bắt buộc phải thất bại khi chạy Compose. Không nạp `.env` website và không in cấu hình hợp nhất chứa secret.

Đã chạy lệnh khởi động edge lấy từ cấu hình hợp nhất bằng một container thử cục bộ, `--network none`, không publish cổng, với image ID edge đã ghi ở trên. Chứng chỉ tự ký chỉ dùng cho phép kiểm Nginx này. Thư mục TLS trống làm container thoát khác 0. Với cặp chứng chỉ thử có hostname DNS, `nginx -t` trả 0. Container và thư mục khóa thử đã được dọn. Phép kiểm này chưa chứng minh trust CA, DNS, OAuth, SMTP hoặc khả năng truy cập staging.

### Kết quả tại máy kiểm ngày 18/12/2026

| Phép kiểm | Kết quả thực tế |
|---|---|
| RED và GREEN cấu hình | Bản mẫu ban đầu có 2 lỗi, 1 đạt, exit 1. Sau sửa đạt 3/3, exit 0. Bổ sung kiểm tắt log thất bại 1/1 trước sửa, rồi tệp deploy đạt 50, bỏ qua 11, exit 0. |
| Kiểm cấu hình Compose | Compose hợp nhất dùng biến giả, không nạp `.env` website. Bộ kiểm runbook chấp nhận cấu hình hợp lệ và từ chối image tag, HTTP origin, cổng DB công khai. |
| B · `alembic heads`, kiểm hợp đồng | Exit 0. Một head `0021_password_reset_tokens`. Hợp đồng đạt 57/57 ca tự kiểm. |
| B · `pytest -r sxfE --tb=short` | Hai lượt đều 3.102 đạt, 12 bỏ qua, 1 xfail, exit 0. Lượt cuối sau chỉnh cấu hình chạy 2.534,70 giây tính cả khởi chạy. 11 ca thiếu `sh` trên Windows, 1 ca thiếu biến xuất bằng chứng FX8. Xfail là ngưỡng recall holdout2 đã ghi nhận. Có 20 cảnh báo Pandas về kiểu thời gian. |
| F · `npm.cmd test -- --run` | 675 đạt, 0 lỗi, 0 bỏ qua, exit 0, 13,84 giây. |
| F · build V3, build V2 | Cả hai exit 0, lần lượt 17,34 và 17,59 giây. |
| F · `check:offline`, `test:e2e:typecheck` | Cả hai exit 0, lần lượt 1,06 và 4,81 giây. |
| E · `test:e2e -- --list`, `test:e2e -- --workers=1` | Chọn 258 ca trong 14 tệp. 258 đạt, 0 lỗi, 0 bỏ qua, exit 0. List 2,35 giây, chạy 456,15 giây. Bundle HTTPS trùng SHA256 với bản build V3, có `mountV3` và không có `mountV2`. |
| TLS và log | Origin loopback tự ký trả exit 60 khi kiểm trust nghiêm ngặt. Playwright bỏ qua lỗi TLS theo cấu hình. Edge staging thử nhận HTTP 301 và HTTPS 404 ở đường callback có dấu thử, log không chứa dấu đó. Nginx kiểm cấu hình exit 0. |

F và E chạy trên mã frontend giữ nguyên trong suốt F11. Các lần thăm dò log ban đầu gặp lỗi mã hóa đầu ra Windows, gửi dòng HTTP qua chế độ văn bản và chờ upstream không tồn tại. Sau khi sửa bộ thăm dò, phép kiểm HTTP/HTTPS và log thành công. Các lần lỗi được lưu cùng bằng chứng cục bộ ngoài Git. Không có kiểm OAuth, SMTP hay TLS staging thật.

Origin HTTPS thử đã dừng và cổng đã đóng. Vai trò PostgreSQL thử đã xóa, không còn container thử có nhãn F11. Mười hai container có trong ảnh chụp đầu vào giữ nguyên ID, image và trạng thái. Ảnh chụp bổ sung trước khi kết thúc E và ảnh sau gồm 26 container, 10 network, 10 volume và 6 listener được so sánh, không có khác biệt. V2 `8443`, V3 `9443/9080`, Mailpit `9025`, PG thử `5439` và preview `19472` còn nghe như đã quan sát. `19448` không có listener. Các tệp untracked ban đầu giữ nguyên SHA256. Bằng chứng chi tiết được lưu ngoài Git.

## Triển khai sau phê duyệt

Các bước dưới đây chưa chạy trên staging. Chỉ thực hiện khi đã có quyết định hạ tầng, SHA, digest, đích và cửa sổ thay đổi được duyệt. Đối với lần nâng cấp staging hiện hữu, làm backup và xác minh restore trước khi chạy migration.

### 1. Chốt đích và cấu hình

Trên host được duyệt, xác nhận Docker context, project, port, network, disk, volume và phiên bản Compose. Đối chiếu subnet với mọi route và network hiện có. Kiểm tra thư mục TLS và chứng chỉ theo hostname. Dừng nếu đích trùng website, preview, hoặc có tài nguyên không xác định chủ sở hữu.

~~~bash
git -C "$REPO" rev-parse HEAD
docker context show
docker compose version
docker ps -a --format '{{.Names}}|{{.Image}}|{{.Status}}|{{.Ports}}'
docker network ls
docker volume ls
ss -ltn
ip -4 route
df -h
~~~

`REPO`, `PROJECT` và `STAGE_ENV` do người vận hành đặt theo đích đã duyệt. `PROJECT` phải khác mọi project V2/V3 hiện hữu; preflight từ chối project trống hoặc `iprm-demo`, kể cả khi quên `-p` và Compose kế thừa `name: iprm-demo` trong `compose.yaml`. `STAGE_ENV` là đường dẫn tuyệt đối tới tệp staging được bảo vệ. Đặt `HOST`, `TLS_DIR` và `IPRM_STAGING_HTTPS_PORT` theo giá trị đã duyệt trong tệp này khi dùng các lệnh kiểm tương ứng. Hostname công khai dùng HTTPS cổng 443 tại ingress. Dùng shell sạch để tránh biến môi trường website ghi đè tệp staging. Các lệnh kiểm sau chỉ xuất trường đã chọn.

~~~bash
staging_preflight() {
  if [ -z "${PROJECT:-}" ] || [ "${PROJECT:-}" = "iprm-demo" ]; then
    printf '%s\n' "staging preflight FAILED: PROJECT trống hoặc trùng iprm-demo" >&2
    return 1
  fi
  env -i PATH="$PATH" HOME="$HOME" docker compose --env-file "$STAGE_ENV" -p "$PROJECT" \
    -f "$REPO/deploy/compose.yaml" -f "$REPO/deploy/compose.v3.yaml" \
    -f "$REPO/deploy/compose.v3.staging.yaml" config --format json \
    | python3 "$REPO/deploy/staging_preflight.py" --project "$PROJECT" >&2
  local pipeline_statuses=("${PIPESTATUS[@]}")
  if [ "${pipeline_statuses[0]:-1}" -ne 0 ] || [ "${pipeline_statuses[1]:-1}" -ne 0 ]; then
    printf '%s\n' "staging preflight FAILED: docker compose config hoặc preflight lỗi" >&2
    return 1
  fi
}
dc() {
  case "${1:-}" in
    up|pull|build|run|create|exec|down|rm|stop|restart|kill)
      if ! staging_preflight; then
        return 1
      fi
      ;;
  esac
  env -i PATH="$PATH" HOME="$HOME" docker compose --env-file "$STAGE_ENV" -p "$PROJECT" \
    -f "$REPO/deploy/compose.yaml" -f "$REPO/deploy/compose.v3.yaml" \
    -f "$REPO/deploy/compose.v3.staging.yaml" "$@"
}
staging_preflight
dc config --quiet
~~~

Trên host Linux đã duyệt, đặt `HOST` và `TLS_DIR` theo hostname và thư mục TLS staging. Kiểm chuỗi tin cậy, hostname, thời hạn và cặp khóa trước khởi động. Cài CA nội bộ vào trust store của client theo chính sách nếu staging dùng CA nội bộ.

~~~bash
set -euo pipefail
openssl x509 -checkend 86400 -noout -in "$TLS_DIR/cert.pem" >/dev/null
openssl verify -purpose sslserver -verify_hostname "$HOST" \
  -CApath /etc/ssl/certs -untrusted "$TLS_DIR/cert.pem" "$TLS_DIR/cert.pem"
cert_pub=$(openssl x509 -in "$TLS_DIR/cert.pem" -pubkey -noout | openssl pkey -pubin -outform DER | sha256sum)
key_pub=$(openssl pkey -in "$TLS_DIR/key.pem" -pubout -outform DER | sha256sum)
test "$cert_pub" = "$key_pub"
unset cert_pub key_pub
~~~

Kiểm cấu hình hiệu lực trong bộ nhớ bằng preflight bắt buộc ở trên. Không lưu hoặc in toàn bộ `config` đã nội suy hay giá trị secret; `deploy/staging_preflight.py` chỉ báo tên service/biến vi phạm. Preflight từ chối image không đúng dạng `repository@sha256:<64 hex thường>`, origin không phải HTTPS origin hợp lệ, Google client ID/secret chỉ cấp một trong hai, project/volume/network không thuộc `PROJECT` kỳ vọng, còn `build`, sai `pull_policy`/cổng, AI không phải stub, feed không phải simulated, hoặc bất kỳ service nào mang giá trị `TWELVE_DATA_API_KEY`/`ANTHROPIC_API_KEY`. Wrapper `dc()` tự gọi preflight trước `up|pull|build|run|create|exec|down|rm|stop|restart|kill` và tự trả mã lỗi (không gọi lệnh Compose) khi preflight thất bại, bất kể shell có `set -e` hay lệnh nằm trong `if`/`&&`/phép gán thay thế lệnh; `staging_preflight` kiểm cả mã thoát của `docker compose config` lẫn của preflight trong pipeline nên không dựa riêng vào errexit, và đưa thông báo preflight ra stderr để stdout của `dc exec` vẫn sạch khi được gán bằng `$()`.  Các lệnh chỉ đọc (`ps`, `config`) vẫn đi qua trực tiếp theo thiết kế. Gọi tường minh dưới đây để thấy cổng chặn trước khi chạm tài nguyên đầu tiên.

~~~bash
set -o pipefail
staging_preflight
~~~

Đối chiếu ba subnet với route thực tế, tên volume và project với tài nguyên hiện có. Chỉ sau phê duyệt mới tải image theo digest. Kiểm `docker image inspect` theo trường ID, RepoDigests và nhãn revision cho từng image. Đối chiếu manifest build với SHA đã kiểm. Không in `docker inspect` toàn bộ môi trường.

### 2. Khởi động có kiểm soát

Các lệnh sau có thể tạo tài nguyên và chạy migration. Người vận hành chỉ chạy trên project staging đã duyệt, sau khi xác nhận database và volume đúng đích. Nếu project đã có dữ liệu, dùng quy trình backup/restore ở dưới trước.

~~~bash
set -euo pipefail
staging_preflight
dc up -d --no-build --pull never --wait --wait-timeout 120 postgres
pg_id=$(dc ps -q postgres)
test -n "$pg_id"
test "$(docker inspect --format '{{index .Config.Labels "com.docker.compose.project"}}' "$pg_id")" = "$PROJECT"
test "$(docker inspect --format '{{range .Mounts}}{{if eq .Destination "/var/lib/postgresql/data"}}{{.Name}}{{end}}{{end}}' "$pg_id")" = "${PROJECT}_iprm_demo_pgdata"
dc exec -T postgres psql -U iprm -d iprm -Atc 'select current_database()'
dc up --no-build --pull never --no-deps --exit-code-from migrate migrate
dc up -d --no-build --pull never --no-deps --wait --wait-timeout 120 backend worker maintenance feed frontend edge
dc ps
dc exec -T postgres psql -U iprm -d iprm -Atc 'select version_num from alembic_version'
~~~

Kiểm revision `0021_password_reset_tokens`, health API, entry JS và DOM V3. Xác minh TLS qua hostname được duyệt bằng `curl --fail --show-error` không dùng `-k`. Với edge loopback, dùng `curl --connect-to "${HOST}:443:127.0.0.1:${IPRM_STAGING_HTTPS_PORT}" "https://${HOST}/api/v1/health"` và kiểm tiếp qua ingress công khai. Kiểm CORS chỉ cho origin đã duyệt, cookie Secure/HttpOnly/SameSite phù hợp, callback đúng `https://${HOST}/api/v1/auth/google/callback`. Không ghi giá trị cookie vào log.

Kiểm dữ liệu nguồn bằng giao diện và trạng thái stream. Đối chiếu thời gian quote mới nhất với ngưỡng `IPRM_FEED_STALE_SECONDS` và chế độ nguồn. Với feed simulated, kiểm nhãn mô phỏng. Với live được duyệt riêng, kiểm mất kết nối và stale/down qua cảnh báo thực. Theo dõi API, worker, feed, DB, dung lượng đĩa và TLS. Health container feed chỉ kiểm tiến trình, cần tín hiệu freshness riêng.

### Tín hiệu giám sát và xử lý

Sau khi được duyệt, cấu hình hệ thống giám sát của hạ tầng gửi cảnh báo đến người trực đã chốt. Kiểm HTTP `/api/v1/health` qua TLS tin cậy, trạng thái container, kết nối PostgreSQL, dung lượng và inode của đĩa DB/báo cáo, tuổi chứng chỉ và thời điểm backup gần nhất. Theo dõi worker qua trạng thái tiến trình, lượt chạy thất bại và thời gian hàng đợi báo cáo. Hàng đợi rỗng có thể không sinh `job_runs`. Đặt cảnh báo theo lịch chạy thực tế đã duyệt. Với feed live, cảnh báo khi thiếu quote, trạng thái `stale`/`down` hoặc tuổi quote vượt ngưỡng; với simulated, theo dõi đúng nhãn và tiến trình tạo dữ liệu thử. Một quote mới của mã khác không xác nhận mọi mã đều mới.

Các truy vấn chỉ đọc dưới đây dùng trên project staging đã xác minh. Chúng trả số đếm và thời điểm, không xuất dữ liệu tài khoản.

~~~bash
dc ps
dc exec -T postgres pg_isready -U iprm -d iprm
dc exec -T postgres psql -U iprm -d iprm -Atc \
  "select job, status, count(*) from job_runs where started_at > now() - interval '15 minutes' group by job, status;"
dc exec -T postgres psql -U iprm -d iprm -Atc \
  "select mode, state, updated_at from feed_status;"
dc exec -T postgres psql -U iprm -d iprm -Atc \
  "select i.symbol, q.state, now() - q.ts from instruments i left join live_quotes q on q.instrument_id=i.id where i.is_active order by i.symbol;"
~~~

Khi có cảnh báo, kiểm đích và thời điểm, kiểm tra trạng thái dịch vụ và dấu hiệu thiếu dung lượng. Ghi mã sự cố và thời gian, chuyển người trực theo ngưỡng đã duyệt. Dừng rollout nếu API, DB, freshness hoặc backup không đạt điều kiện vận hành. Giữ log đã khử dữ liệu để điều tra và áp dụng quyết định rollback ở dưới khi cần.

### 3. Backup, phục hồi và rollback

Áp dụng [runbook F02/F10](van-hanh-va-khoi-phuc.md). Xác định mọi nguồn ghi, dừng tiếp nhận ghi, chờ transaction và tác vụ báo cáo hoàn tất, duy trì dừng ghi trong suốt lúc tạo dump và tar. Kiểm các kết nối `active`, `idle in transaction` và kết nối có quyền ghi. Nếu không bảo đảm được dừng ghi, hủy bộ backup. Chỉ tiếp tục ghi theo quyết định vận hành đã duyệt.

Tạo `pg_dump -Fc` và tar volume báo cáo với cùng backup ID, kiểm `pg_restore --list`, `tar -tf` và SHA256. `INCOMPLETE` khi thiếu archive, `INVALID` khi archive/checksum lỗi, `COMPLETE` khi đủ cặp cùng khoảng dừng ghi và checksum đúng. Chỉ đánh dấu `RESTORE_VERIFIED` sau phục hồi vào DB/volume mới và đối chiếu số dòng, quan hệ, tổng tài chính, hash và khả năng mở báo cáo. Nếu một archive lỗi, tạo lại cả cặp trong cùng khoảng dừng ghi. Bộ backup đơn lẻ chỉ dùng chẩn đoán.

Ví dụ lệnh cho host Linux đã duyệt dưới đây yêu cầu đã hoàn tất bước kiểm đích và dừng ghi theo F02/F10. `BACKUP_DIR` là thư mục riêng, trống, có quyền hạn chế, nằm ngoài Git. `BACKUP_ID` là mã duy nhất do người vận hành cấp. `REPORTS_VOLUME` và `POSTGRES_IMAGE` phải khớp volume của project và image theo digest đã kiểm. Giữ dừng ghi trong suốt quá trình tạo cả hai archive. Khối này dùng các hàm `dc`/`staging_preflight` đã định nghĩa ở mục 1 trong cùng shell (chưa định nghĩa thì khối dừng ngay); nó gọi `staging_preflight` đầu tiên, rồi xác minh nhãn project của volume báo cáo, nhãn project và mount của container PostgreSQL, image của container phải khớp `POSTGRES_IMAGE` theo digest, trước khi `pg_dump` và trước hai đường thô `docker cp`/`docker run` (tar). Tên database lấy bằng phép gán thông thường rồi mới `test`, không đặt `dc exec` trong thay thế lệnh của điều kiện `test`.

~~~bash
(
set -euo pipefail
staging_preflight
umask 077
case "$BACKUP_ID" in ''|*[!a-zA-Z0-9_-]*) exit 1;; esac
test "$REPORTS_VOLUME" = "${PROJECT}_iprm_reports"
if ! [[ "$POSTGRES_IMAGE" =~ @sha256:[0-9a-f]{64}$ ]]; then exit 1; fi
test "$(docker volume inspect --format '{{index .Labels "com.docker.compose.project"}}' "$REPORTS_VOLUME")" = "$PROJECT"
pg_id=$(dc ps -q postgres)
test -n "$pg_id"
test "$(docker inspect --format '{{index .Config.Labels "com.docker.compose.project"}}' "$pg_id")" = "$PROJECT"
test "$(docker inspect --format '{{range .Mounts}}{{if eq .Destination "/var/lib/postgresql/data"}}{{.Name}}{{end}}{{end}}' "$pg_id")" = "${PROJECT}_iprm_demo_pgdata"
test "$(docker inspect --format '{{.Config.Image}}' "$pg_id")" = "$POSTGRES_IMAGE"
db_name=$(dc exec -T postgres psql -U iprm -d iprm -Atc 'select current_database()')
test "$db_name" = iprm
test -d "$BACKUP_DIR"
test ! -e "$BACKUP_DIR/db.dump"
test ! -e "$BACKUP_DIR/reports.tar"
test ! -e "$BACKUP_DIR/SHA256SUMS"
dc exec -T postgres test ! -e "/tmp/${BACKUP_ID}.dump"
trap 'dc exec -T postgres rm -f "/tmp/${BACKUP_ID}.dump"' EXIT
dc exec -T postgres pg_dump -U iprm -d iprm -Fc -f "/tmp/${BACKUP_ID}.dump"
dc exec -T postgres pg_restore --list "/tmp/${BACKUP_ID}.dump" >/dev/null
docker cp "${pg_id}:/tmp/${BACKUP_ID}.dump" "$BACKUP_DIR/db.dump"
docker run --rm --pull never --network none --read-only \
  --mount "type=volume,src=${REPORTS_VOLUME},dst=/reports,readonly" \
  --mount "type=bind,src=${BACKUP_DIR},dst=/backup" \
  --entrypoint tar "$POSTGRES_IMAGE" -C /reports -cf /backup/reports.tar .
tar -tf "$BACKUP_DIR/reports.tar" >/dev/null
(cd "$BACKUP_DIR" && sha256sum db.dump reports.tar > SHA256SUMS && sha256sum -c SHA256SUMS)
)
~~~

Nếu lệnh lỗi, đánh dấu bộ sao lưu `INCOMPLETE` hoặc `INVALID` theo nguyên nhân. Trap chỉ xóa tệp dump tạm của lượt này sau kiểm tra tên và đích. Xác minh đã dọn tệp tạm trước khi kết thúc cửa sổ dừng ghi.

Lưu manifest cùng backup ID, SHA ứng dụng, digest, revision và khoảng dừng ghi. Khi phục hồi, tạo project mới với volume và DB trống theo bước kiểm đích ở trên. Xác nhận project phục hồi khác project nguồn, kiểm nhãn volume/container và checksum trước khi chép dump. Chạy `pg_restore --exit-on-error --no-owner --no-privileges` vào DB mới và giải tar vào volume mới đã kiểm trống. Chỉ khởi động ứng dụng sau khi xác minh dữ liệu. Dùng các lệnh và bảng đối chiếu chi tiết trong runbook F02/F10, thay đích thử bằng đích staging được duyệt.

Khi migration, health hoặc kiểm dữ liệu thất bại, dừng ghi và giữ log đã khử dữ liệu. Người có thẩm quyền quyết định rollback. Dùng image tương thích schema đã ghi trong manifest cùng DB và volume phục hồi riêng từ bộ `RESTORE_VERIFIED`. Kiểm phiên bản schema, dữ liệu và ứng dụng trên đích riêng trước khi chuyển ingress. Dữ liệu phát sinh sau backup có nguy cơ mất, cần quyết định đối chiếu trước khi chuyển. Giữ môi trường lỗi để điều tra theo thời hạn đã duyệt. Chuyển ingress về đích đã xác minh và kiểm lại health, login, báo cáo và quyền tài khoản. Không chạy downgrade phá hủy dữ liệu theo mặc định.

### 4. Restart và diễn tập

Sau phê duyệt cửa sổ thử, tạo dữ liệu giả của tài khoản thử riêng. Ghi số đếm và checksum báo cáo, restart từng dịch vụ được duyệt, kiểm lại DB và volume, đăng nhập lại và mở báo cáo. Thử lỗi backup/restore trên bản sao cô lập. Ghi thời gian thực, trạng thái trước/sau, SHA, digest và người duyệt. Không dùng dữ liệu người dùng làm fixture.

## Google OAuth thật · Ma trận 8 kịch bản

Tất cả các dòng **CHƯA KIỂM**. Chỉ chạy trên staging được duyệt, TLS được tin cậy, client thử và test users riêng. Người được ủy quyền nhập thông tin Google trực tiếp. Ghi mã ca, thời gian, kết quả và bằng chứng đã che dữ liệu. Không lưu authorization code, state, token, cookie, mật khẩu hoặc client secret.

| # | Điều kiện và thao tác | Kết quả mong đợi | Bằng chứng và cleanup sau duyệt |
|---|---|---|---|
| 1 | Tài khoản Google thử mới đồng ý | Về `/#/tong-quan`, đúng một user, `/auth/me` có `google_linked=true` | Ghi số đếm và route đã che. Đăng xuất phiên thử. |
| 2 | Đăng xuất rồi đăng nhập lại cùng Google | Giữ `user.id`, không tạo user trùng | Ghi kết quả so sánh ID đã che. Đăng xuất. |
| 3 | Hủy ở màn đồng ý Google | Về đăng nhập, thông báo `cancelled`, không còn tham số lỗi trên hash, không cấp session | Ghi route và trạng thái cookie dạng có/không. Dọn flow thử. |
| 4 | Email Google trùng tài khoản mật khẩu thử | `email_conflict`, không tự liên kết, `google_sub` vẫn NULL | Đối chiếu DB bằng số đếm và trạng thái đã che. Dọn tài khoản thử theo quyền được duyệt. |
| 5 | Flow hết hạn hoặc cookie flow bị xóa trước callback | Lỗi an toàn, không exchange tạo phiên, xóa cookie flow theo contract recovery | Ghi cách gây hết hạn và status. Dọn flow thử. |
| 6 | Đăng xuất từ Hồ sơ | `/auth/me` trả 401, reload vẫn ở đăng nhập | Ghi status và route. Kết thúc phiên. |
| 7 | Đổi sang tài khoản thử khác | Chỉ hiển thị dữ liệu của tài khoản mới, không lộ dữ liệu phiên cũ | Đối chiếu dữ liệu giả và trạng thái phiên. Đăng xuất cả hai. |
| 8 | Kiểm route V3 và log sau các kết thúc | Giữ route V3, log không có code, state, cookie, token hoặc secret | Kiểm bằng dấu thử đã khử, lưu kết quả tổng hợp. Dọn tài khoản và dữ liệu thử theo quyết định vận hành. |

Kiểm SMTP sandbox riêng bằng luồng quên mật khẩu và cảnh báo tới người nhận thử đã duyệt. Xác nhận thư đến sandbox, link trỏ hostname HTTPS, token dùng một lần, đăng nhập bằng mật khẩu mới và phiên cũ hết hiệu lực theo contract. Kiểm thất bại SMTP có cảnh báo phù hợp. Hiện chưa chạy các kiểm này trên staging.

## Xác thực bằng số điện thoại Việt Nam (eSMS)

- **Điều kiện bật cấu hình**: Đặt `IPRM_PHONE_AUTH_ENABLED=true` để bật đăng nhập bằng số đã xác minh (`POST /api/v1/auth/phone/login`). Khôi phục mật khẩu qua SMS (`phone_password_reset`) cần thêm `IPRM_SMS_PROVIDER=esms`, `IPRM_ESMS_API_KEY`, `IPRM_ESMS_SECRET_KEY`, `IPRM_ESMS_BRANDNAME` và `IPRM_ESMS_BASE_URL` dùng HTTPS. Đăng ký qua điện thoại (`phone_registration`) cần đồng thời cả cổng SMS và SMTP hợp lệ (`IPRM_SMTP_URL`).
- **Trình tự migration**: Chạy `alembic upgrade head` từ `0025_merge_chatbot_fx_heads` lên `0026_v3_phone_auth` trước khi khởi động backend mới. Revision này chỉ mở rộng schema (`users.phone_e164`, `users.phone_verified_at` cho phép null, bảng `phone_challenges` và `phone_rate_buckets`) nên tài khoản email/Google hiện hữu giữ nguyên.
- **Chạy với SMTP/SMS giả trong kiểm thử và dev**: Chỉ đặt `IPRM_SMS_PROVIDER=fake` kèm `IPRM_SMS_ALLOW_FAKE=true` trong môi trường dev/test cô lập (ví dụ cùng Mailpit). Không bật `IPRM_SMS_ALLOW_FAKE=true` trên staging hoặc production.
- **Tắt luồng gửi khi có sự cố**: Đổi `IPRM_SMS_PROVIDER=disabled` (giữ `IPRM_PHONE_AUTH_ENABLED=true`) để ngừng gửi OTP đăng ký/khôi phục mới nhưng vẫn giữ đăng nhập bằng số đã xác minh và mật khẩu hoạt động bình thường.
- **Dọn dữ liệu OTP hết hạn**: Chạy định kỳ `python -m app.maintenance purge-phone-auth` để xóa theo lô `phone_challenges` và `phone_rate_buckets` đã hết hạn (ghi audit `ops.phone_auth_purged`).
- **Rollback ứng dụng với schema mở rộng**: Có thể lùi image backend/frontend về bản trước `0026_v3_phone_auth` mà không cần chạy downgrade phá hủy dữ liệu, vì hai cột điện thoại cho phép null và hai bảng mới không ảnh hưởng truy vấn cũ.
- **Kiểm SMS thật**: Chỉ thực hiện sau khi có tài khoản eSMS, brandname/mẫu OTP đã duyệt và số di động thử được phép nhận tin. Ghi tách biệt kết quả kiểm thử bộ gửi giả và kiểm thử thiết bị thật.

**Cổng bàn giao:** lưu bằng chứng runtime ngoài Git, ghi các mục chưa kiểm và gửi QA độc lập. Chỉ đề nghị nghiệm thu Google sau khi cả tám kịch bản thật được thực hiện hoặc Chủ dự án có quyết định rõ về ngoại lệ. F12 và production cần giao và duyệt riêng.
