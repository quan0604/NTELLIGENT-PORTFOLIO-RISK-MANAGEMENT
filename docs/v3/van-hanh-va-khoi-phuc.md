# F02 · Vận hành, sao lưu và khôi phục

## Kết quả và phạm vi

Diễn tập ngày 16/12/2026 trên PostgreSQL 17, ba database và sáu volume riêng. Candidate là `d65e12e7b2ffcc896fb13bdca21b91108407afdc`. Nguồn ứng dụng rollback là commit `5fd0a1dc95a843db3854119260b40ad99b360223`, có một head `0017_google_login`. Image được build từ bản xuất Git của thư mục backend tại commit này, gắn nhãn revision tương ứng. Image ID khi chạy là `sha256:3dd4f2e6341800a61ae98ea66f9bf13d915e3ec4dff5ac4557d2a7c18e1edf53`.

Kết quả kỹ thuật PASS cho dữ liệu giả. Nguồn ở 0017, bản phục hồi được nâng lên 0020, bản rollback giữ ở 0017 và chạy ứng dụng cũ. Không thực hiện thao tác ghi trên website, không dùng dữ liệu website, không gửi thư hoặc gọi AI thật. Mọi tài nguyên Docker của lượt diễn tập đã được dọn. Việc áp dụng trên website cần phê duyệt riêng và kiểm lại đích thực tế.

## Kiểm đích trước khi thao tác

Chạy bộ lệnh G và xác nhận branch, HEAD, index, hai tệp untracked đã có từ F00. Dừng nếu HEAD thay đổi trong lúc diễn tập.

~~~powershell
git branch --show-current
git rev-parse HEAD 'HEAD^'
git log -4 --oneline
git diff --cached --name-status
git status --short --untracked-files=all
git ls-remote origin refs/heads/main refs/heads/v3/thi-truong
docker version --format '{{.Server.Version}}'
docker compose version
Get-Volume | Where-Object DriveLetter | Select-Object DriveLetter,SizeRemaining
~~~

Chọn tên project ngẫu nhiên, thư mục tạm ngoài Git và một subnet chưa dùng. Kiểm tra toàn bộ Docker networks, các tuyến mạng trực tiếp của host và listener trước khi tạo tài nguyên. Các cổng 8443, 9443, 9080, 9025, 19448 thuộc môi trường được bảo vệ. Cổng 5439 chỉ dành cho pytest với schema riêng từng ca. Không chạy lệnh thay đổi vào các stack này.

~~~powershell
$Project = 'iprm-f02-' + [guid]::NewGuid().ToString('N').Substring(0,8)
$Root = Join-Path $env:TEMP $Project
New-Item -ItemType Directory -Path $Root | Out-Null
$EmptyEnv = Join-Path $Root 'empty.env'
New-Item -ItemType File -Path $EmptyEnv | Out-Null
docker ps -a --format '{{.ID}}|{{.Names}}|{{.Image}}|{{.Status}}|{{.Ports}}'
docker network ls
docker volume ls
$NetworkIds = @(docker network ls -q)
docker network inspect --format '{{.Name}}|{{range .IPAM.Config}}{{.Subnet}} {{end}}' @NetworkIds
netstat -ano -p tcp | Select-String 'LISTENING'
~~~

Chụp ID container và image, trạng thái, tên volume gắn vào container, ID và subnet network, tag image, cùng listener của V2, V3, Mailpit, PG thử và preview. Chỉ dùng các trường inspect cần thiết, không xuất biến môi trường hoặc Compose đã nội suy. Lượt thực tế có khoảng 52,7 GB trống trên ổ C. Subnet 172.30.241.0/24 bị trùng với 172.30.0.0/16 nên đã chọn 10.222.241.0/24 sau khi kiểm lại. Cổng thử là 19561, 19562, 19563 và 19564 trên loopback. Nếu tên, subnet hoặc cổng trùng, chọn lại trước khi chạy.

## Dựng môi trường diễn tập

Tạo file Compose tạm trong thư mục ngoài Git. Đặt tên image PostgreSQL riêng bằng cách gắn tag vào image postgres:17 đã có. Dùng cùng image nội dung cho ba instance, mỗi instance có volume dữ liệu và báo cáo riêng. Mẫu dưới đây chỉ dùng cho mạng và cổng loopback của diễn tập. Chọn subnet và cổng sau khi kiểm xung đột. Xóa các biến Compose kế thừa có thể đổi đích và luôn truyền file env rỗng.

~~~yaml
services:
  source:
    image: ${F02_PG_IMAGE}
    environment:
      POSTGRES_USER: iprm_f02
      POSTGRES_DB: iprm_f02
      POSTGRES_HOST_AUTH_METHOD: trust
    ports: ["127.0.0.1:19561:5432"]
    volumes: ["source_data:/var/lib/postgresql/data", "source_reports:/data/reports"]
  restore:
    image: ${F02_PG_IMAGE}
    environment:
      POSTGRES_USER: iprm_f02
      POSTGRES_DB: iprm_f02
      POSTGRES_HOST_AUTH_METHOD: trust
    ports: ["127.0.0.1:19562:5432"]
    volumes: ["restore_data:/var/lib/postgresql/data", "restore_reports:/data/reports"]
  rollback:
    image: ${F02_PG_IMAGE}
    environment:
      POSTGRES_USER: iprm_f02
      POSTGRES_DB: iprm_f02
      POSTGRES_HOST_AUTH_METHOD: trust
    ports: ["127.0.0.1:19563:5432"]
    volumes: ["rollback_data:/var/lib/postgresql/data", "rollback_reports:/data/reports"]
volumes:
  source_data:
  source_reports:
  restore_data:
  restore_reports:
  rollback_data:
  rollback_reports:
networks:
  default:
    name: ${F02_NETWORK}
    ipam:
      config:
        - subnet: 10.222.241.0/24
~~~

Chế độ trust chỉ dùng trong môi trường thử cô lập, đóng cổng ngay sau diễn tập. Tạo image ứng dụng cũ từ Git archive, không reset hoặc tạo worktree. Kiểm tra commit nguồn và head của image trước khi dùng.

~~~powershell
$env:F02_PG_IMAGE = "${Project}-postgres:17"
$env:F02_NETWORK = "${Project}-net"
$Compose = Join-Path $Root 'compose.yaml'
$Dc = @('compose','--env-file',$EmptyEnv,'-p',$Project,'-f',$Compose)
$Legacy = '5fd0a1dc95a843db3854119260b40ad99b360223'
$LegacyImage = "${Project}-legacy:0017"
$Zip = Join-Path $Root 'legacy.zip'
git archive --format=zip --output=$Zip $Legacy backend
if ($LASTEXITCODE -ne 0) { throw 'Archive failed' }
Expand-Archive -LiteralPath $Zip -DestinationPath (Join-Path $Root 'legacy')
docker image tag postgres:17 $env:F02_PG_IMAGE
docker build --label "org.opencontainers.image.revision=$Legacy" -t $LegacyImage (Join-Path $Root 'legacy/backend')
docker image inspect --format '{{.Id}}|{{index .Config.Labels "org.opencontainers.image.revision"}}' $LegacyImage
docker run --rm --entrypoint alembic $LegacyImage heads
docker @Dc config --quiet
docker @Dc up -d --pull never
$Source = (docker @Dc ps -q source).Trim()
$Restore = (docker @Dc ps -q restore).Trim()
$Rollback = (docker @Dc ps -q rollback).Trim()
~~~

Kiểm mã thoát sau từng lệnh. Xác nhận mỗi container thuộc đúng project, port và volume theo tên project, PostgreSQL đã sẵn sàng và DB còn trống trước khi migrate. Không dùng `docker inspect` toàn bộ cấu hình môi trường.

~~~powershell
docker port $Source 5432/tcp
docker inspect --format '{{range .Mounts}}{{.Name}}:{{.Destination}};{{end}}' $Source
docker exec $Source pg_isready -h 127.0.0.1 -U iprm_f02 -d iprm_f02
docker exec $Source psql -U iprm_f02 -d iprm_f02 -Atc 'select current_database(),current_user'
~~~

Lặp lại kiểm tra với restore và rollback, đối chiếu lần lượt 19562 và 19563. Đặt URL chỉ trong tiến trình chạy lệnh. Không nạp `.env` website. Khi chạy từ backend, xác nhận `.env` không tồn tại tại đó.

~~~powershell
$env:SECRET_KEY = [guid]::NewGuid().ToString('N') + [guid]::NewGuid().ToString('N')
$env:IPRM_AI_PROVIDER = 'stub'
$env:IPRM_SMTP_URL = ''
$env:DATABASE_URL = 'postgresql+psycopg://iprm_f02@127.0.0.1:19561/iprm_f02'
Set-Location backend
uv run --locked --offline alembic upgrade 0017_google_login
~~~

Tạo dữ liệu bằng SQL theo schema 0017. Lượt diễn tập tạo hai người dùng, hai danh mục, một mã XNYS, bốn giao dịch và một báo cáo XLSX có thật. Mật khẩu tài khoản thử được băm Argon2. Tệp XLSX được tạo bằng openpyxl và SHA256 được ghi vào report_jobs. Không dùng ORM hiện tại để ghi vào schema cũ. Dữ liệu giao dịch của A gồm nạp 1000, mua 2 x 100 với phí 2 và rút 50. B nạp 500. Số dư tiền mặt được tính từ giao dịch, A còn 748 và 2 đơn vị tài sản, B còn 500.

Sao chép tệp báo cáo vào volume nguồn bằng `docker cp`. Ghi metadata với đường dẫn tương đối `fixture.xlsx`, trạng thái done, format xlsx và SHA256 của tệp. Kiểm tra khóa ngoại và số dòng sau khi commit dữ liệu. Không chạy worker hoặc ứng dụng ghi trên nguồn. Xác nhận không còn truy vấn đang chạy trước khi sao lưu.

### Tạo dữ liệu giả theo schema 0017

Lượt thực tế dùng psycopg để ghi trong một transaction. SQL tương đương dưới đây chạy được bằng psql trên container nguồn đã kiểm danh tính. Tạo tệp SQL tạm ngoài Git, dùng hash mật khẩu thử mới và SHA256 của tệp XLSX vừa tạo. Chỉ đưa các giá trị thử vào lệnh này.

~~~powershell
$env:F02_FIXTURE_PASSWORD = [guid]::NewGuid().ToString('N') + [guid]::NewGuid().ToString('N')
$PasswordHash = (uv run --locked --offline python -c "import os; from argon2 import PasswordHasher; print(PasswordHasher().hash(os.environ['F02_FIXTURE_PASSWORD']))").Trim()
$Report = Join-Path $Root 'fixture.xlsx'
uv run --locked --offline python -c "from openpyxl import Workbook; import sys; w=Workbook(); s=w.active; s.title='Fixture'; s.append(['Portfolio','Deposits','Buy cost','Cash']); s.append(['F02 A',1000,202,748]); s.append(['F02 B',500,0,500]); w.save(sys.argv[1])" $Report
$FileSha = (Get-FileHash -Algorithm SHA256 $Report).Hash.ToLowerInvariant()
docker cp $Report "$($Source):/data/reports/fixture.xlsx"
~~~

Tệp SQL tạm sử dụng biến psql `password_hash` và `file_sha`.

~~~sql
BEGIN;
INSERT INTO users(id,email,password_hash,display_name) VALUES
('00000000-0000-0000-0000-000000000001','f02-1@example.com',:'password_hash','F02 1'),
('00000000-0000-0000-0000-000000000002','f02-2@example.com',:'password_hash','F02 2');
INSERT INTO portfolios(id,user_id,name,base_currency,last_sequence,created_at,updated_at) VALUES
('10000000-0000-0000-0000-000000000001','00000000-0000-0000-0000-000000000001','F02 A','USD',3,now(),now()),
('10000000-0000-0000-0000-000000000002','00000000-0000-0000-0000-000000000002','F02 B','USD',1,now(),now());
INSERT INTO assets(symbol,name,asset_type,currency,exchange)
VALUES ('F02TEST','Fixture asset','stock','USD','XNYS');
INSERT INTO transactions(id,portfolio_id,sequence,trade_date,type,asset_id,quantity,price,amount,fee,created_by) VALUES
('20000000-0000-0000-0001-000000000001','10000000-0000-0000-0000-000000000001',1,'2026-11-01','deposit',NULL,NULL,NULL,1000,0,'00000000-0000-0000-0000-000000000001'),
('20000000-0000-0000-0001-000000000002','10000000-0000-0000-0000-000000000001',2,'2026-11-01','buy',(SELECT id FROM assets WHERE symbol='F02TEST' AND exchange='XNYS'),2,100,NULL,2,'00000000-0000-0000-0000-000000000001'),
('20000000-0000-0000-0001-000000000003','10000000-0000-0000-0000-000000000001',3,'2026-11-01','withdrawal',NULL,NULL,NULL,50,0,'00000000-0000-0000-0000-000000000001'),
('20000000-0000-0000-0002-000000000001','10000000-0000-0000-0000-000000000002',1,'2026-11-01','deposit',NULL,NULL,NULL,500,0,'00000000-0000-0000-0000-000000000002');
INSERT INTO report_jobs(id,portfolio_id,period_kind,period_start,period_end,format,status,file_path,file_sha256,created_by,finished_at,iprm_version)
VALUES ('30000000-0000-0000-0000-000000000001','10000000-0000-0000-0000-000000000001','month','2026-11-01','2026-11-30','xlsx','done','fixture.xlsx',:'file_sha','00000000-0000-0000-0000-000000000001',now(),'fixture-0017');
COMMIT;
~~~

Sau khi lưu SQL thành `seed.sql` trong thư mục tạm, chạy vào đúng container nguồn. Kiểm mã thoát và không lưu mật khẩu thử vào Git.

~~~powershell
docker cp (Join-Path $Root 'seed.sql') "$($Source):/tmp/seed.sql"
docker exec $Source psql -U iprm_f02 -d iprm_f02 -v ON_ERROR_STOP=1 -v "password_hash=$PasswordHash" -v "file_sha=$FileSha" -f /tmp/seed.sql
if ($LASTEXITCODE -ne 0) { throw 'Seed failed' }
~~~

Đối chiếu khóa và số dư bằng truy vấn chỉ đọc trên từng đích. Các truy vấn dưới đây cũng dùng sau restore và migration.

~~~sql
SELECT version_num FROM alembic_version;
SELECT id, user_id, name, base_currency, last_sequence FROM portfolios ORDER BY id;
SELECT portfolio_id, sequence, type, asset_id, quantity, price, amount, fee, created_by
FROM transactions ORDER BY portfolio_id, sequence;
SELECT p.id, sum(CASE t.type WHEN 'deposit' THEN t.amount
    WHEN 'withdrawal' THEN -t.amount WHEN 'buy' THEN -(t.quantity*t.price+t.fee)
    WHEN 'sell' THEN t.quantity*t.price-t.fee ELSE 0 END) AS cash
FROM portfolios p JOIN transactions t ON t.portfolio_id=p.id GROUP BY p.id ORDER BY p.id;
SELECT id, portfolio_id, created_by, status, format, file_path, file_sha256 FROM report_jobs ORDER BY id;
SELECT count(*) FROM transactions t LEFT JOIN portfolios p ON p.id=t.portfolio_id WHERE p.id IS NULL;
~~~

## Điều kiện sao lưu dành cho F10

Các bước dưới đây là quy trình bổ sung cho F10, cần Chủ dự án duyệt trước khi áp dụng trên website. Lượt F02 đã diễn tập với dữ liệu giả và không có tiến trình ghi trên nguồn. Chưa diễn tập tình huống chèn lỗi cho các điều kiện bổ sung này.

### Dừng ghi xuyên suốt

1. Xác minh đúng project, container, database, volume báo cáo và người phụ trách. Lập danh sách mọi nguồn ghi vào DB hoặc volume, gồm backend, worker tạo báo cáo, tác vụ maintenance, feed, lịch chạy tự động và kết nối bên ngoài nếu có. Xác định các tài khoản có quyền ghi và đường kết nối qua pool hoặc trực tiếp.
2. Theo kế hoạch đã duyệt, chặn tiếp nhận thao tác ghi mới, tạm dừng nguồn ghi và lịch chạy, chặn kết nối ghi mới từ bên ngoài. Chờ transaction và tác vụ báo cáo đang chạy kết thúc. Kiểm tra cả file đang ghi trên volume và các tiến trình có thể mở lại file. Xác nhận cơ chế chặn vẫn có hiệu lực khi tiến trình tự khởi động lại.
3. Kiểm tra các phiên DB bằng tài khoản có đủ quyền quan sát. Truy vấn chỉ đọc sau đây liệt kê cả phiên `active`, `idle in transaction` và kết nối `idle` do pool giữ. Kiểm tra riêng hàng đợi và kết nối phía pool. Đối chiếu từng phiên với quyền ghi và nguồn kết nối đã lập danh sách. Kiểm tra cả transaction đã chuẩn bị nếu hệ thống sử dụng chúng.

~~~sql
SELECT pid, usename, application_name, client_addr, state, xact_start, wait_event_type
FROM pg_stat_activity
WHERE datname = current_database() AND pid <> pg_backend_pid()
ORDER BY xact_start NULLS LAST, pid;

SELECT gid, owner, prepared FROM pg_prepared_xacts
WHERE database = current_database();
~~~

4. Kết quả `pg_stat_activity` tại một thời điểm chỉ hỗ trợ kiểm tra. Phải duy trì biện pháp chặn ghi đã duyệt cho DB và volume, xác nhận không còn transaction, phiên có khả năng ghi hoặc tác vụ báo cáo đang ghi. Chỉ giữ các kết nối cần thiết đã xác minh là chỉ đọc, gồm kết nối sao lưu. Nếu cần xử lý phiên còn treo, thực hiện theo phê duyệt vận hành.
5. Ghi thời điểm bắt đầu dừng ghi sau khi đã xác nhận các điều kiện trên. Giữ trạng thái dừng ghi trong suốt quá trình tạo dump và tar, theo dõi cơ chế chặn và ghi thời điểm kết thúc. Chỉ mở lại ghi theo quyết định vận hành đã duyệt. Nếu không bảo đảm hoặc mất trạng thái dừng ghi, dừng sao lưu, đánh dấu bộ sao lưu `INVALID` và báo người phụ trách.

### Trạng thái bộ sao lưu

| Trạng thái | Điều kiện |
|---|---|
| `INCOMPLETE` | Thiếu dump hoặc tar. Dump đơn lẻ chỉ giữ để chẩn đoán, không đủ dùng để rollback. |
| `INVALID` | Archive hoặc checksum lỗi, hoặc không bảo đảm được khoảng dừng ghi. Không sử dụng bộ này để phục hồi. |
| `COMPLETE` | Có đủ dump và tar cùng backup ID, cùng khoảng dừng ghi đã xác nhận, đã kiểm SHA256. |
| `RESTORE_VERIFIED` | Đã phục hồi thử bộ `COMPLETE` vào đích riêng và đối chiếu DB, nội dung báo cáo thành công. |

Lưu cùng backup ID thời điểm bắt đầu và kết thúc dừng ghi, tên hai archive, SHA256 và kết quả kiểm. Kiểm dump bằng `pg_restore --list`, tar bằng `tar -tf`, tính lại SHA256 sau khi sao chép. Nếu một archive thất bại, tạo lại cả cặp trong cùng khoảng dừng ghi còn được bảo đảm. Nếu phải mở lại ghi, bắt đầu khoảng dừng ghi và backup ID mới. Không ghép archive từ hai thời điểm khác nhau. F10 chỉ được dùng bộ `RESTORE_VERIFIED` sau khi Chủ dự án duyệt.

## Sao lưu và phục hồi

Script `deploy/backup.ps1` mặc định chọn `COMPOSE_PROJECT_NAME` hoặc `iprm-demo`. Trên Windows nó gọi WSL Ubuntu và `backup.sh`. Script shell dùng `-f compose.yaml` trong thư mục deploy, có thể nạp cấu hình mặc định và không tự áp dụng overlay V3. Cả dump và tar có thể trỏ sai project hoặc volume nếu không xác minh. Không gọi script với mặc định. Lượt diễn tập dùng container ID và đích riêng tường minh.

~~~powershell
docker exec $Source psql -U iprm_f02 -d iprm_f02 -Atc "select count(*) from pg_stat_activity where datname=current_database() and pid<>pg_backend_pid() and state='active'"
docker exec $Source pg_dump -U iprm_f02 -d iprm_f02 -Fc -f /tmp/fixture.dump
docker exec $Source pg_restore --list /tmp/fixture.dump
docker exec $Source tar -C /data/reports -cf /tmp/reports.tar .
docker exec $Source tar -tf /tmp/reports.tar
docker cp "${Source}:/tmp/fixture.dump" (Join-Path $Root 'fixture.dump')
docker cp "${Source}:/tmp/reports.tar" (Join-Path $Root 'reports.tar')
Get-FileHash -Algorithm SHA256 (Join-Path $Root 'fixture.dump'),(Join-Path $Root 'reports.tar')
~~~

Dừng nếu còn tác vụ ghi, archive không đọc được hoặc lệnh trả mã khác 0. Dùng file trong container và `docker cp` cho dữ liệu nhị phân. Tránh chuyển stdout nhị phân qua toán tử `>` của Windows PowerShell.

Đích restore và rollback phải có database mới, volume trống và danh tính đã kiểm tra. Không dùng `--clean` hay ghi đè nguồn.

~~~powershell
foreach ($Dest in @($Restore,$Rollback)) {
    docker cp (Join-Path $Root 'fixture.dump') "${Dest}:/tmp/fixture.dump"
    docker cp (Join-Path $Root 'reports.tar') "${Dest}:/tmp/reports.tar"
    docker exec $Dest pg_restore --exit-on-error --no-owner --no-privileges -U iprm_f02 -d iprm_f02 /tmp/fixture.dump
    if ($LASTEXITCODE -ne 0) { throw 'Restore failed' }
    docker exec $Dest tar -C /data/reports -xf /tmp/reports.tar
    if ($LASTEXITCODE -ne 0) { throw 'Report restore failed' }
}
~~~

PowerShell yêu cầu cú pháp `${Dest}` hoặc `$($Dest)` khi có dấu hai chấm sau biến. Kiểm SHA256 và mở báo cáo bằng thư viện đọc XLSX. Đối chiếu cả khóa, quan hệ và tổng tiền, không chỉ số dòng.

| Đối chiếu | Nguồn 0017 | Restore 0017 | Sau migration 0020 | Rollback 0017 |
|---|---:|---:|---:|---:|
| users | 2 | 2 | 2 | 2 |
| portfolios | 2 | 2 | 2 | 2 |
| transactions | 4 | 4 | 4 | 4 |
| report_jobs | 1 | 1 | 1 | 1 |
| Tiền mặt A / B | 748 / 500 | 748 / 500 | 748 / 500 | 748 / 500 |
| Số lượng A / B | 2 / 0 | 2 / 0 | 2 / 0 | 2 / 0 |
| Quan hệ mồ côi danh mục / giao dịch / báo cáo | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 |

Các UUID người dùng, danh mục, giao dịch, người tạo và báo cáo đã được so sánh trực tiếp. Dữ liệu cũ trước và sau migration khớp. Báo cáo mở được bằng openpyxl và tải được qua ứng dụng rollback.

| Archive lượt cuối | SHA256 |
|---|---|
| dump | `4af3ccc4760680312920ab149abf1528cd0e32e93b469550acec5b44e492d612` |
| tar | `9dee0028ed45ba751cf4106e6b3dd0fcb294c0ec7ab67530e886089a4b6deec0` |
| XLSX nguồn, restore, migration và tải từ rollback | `67a9009431341dd3ee30f69f263a9f0c0b823a21c0798deb38de117b601e7c90` |

## Nâng migration trên bản phục hồi

Xác nhận URL chỉ trỏ đến restore 19562 và database iprm_f02. Chạy từ backend trong môi trường không nạp `.env` website.

~~~powershell
$env:DATABASE_URL = 'postgresql+psycopg://iprm_f02@127.0.0.1:19562/iprm_f02'
uv run --locked --offline alembic heads
uv run --locked --offline alembic current
uv run --locked --offline alembic upgrade head
uv run --locked --offline alembic current
~~~

Lượt thực tế đi qua 0017_google_login → 0018_chart_drawings → 0019_user_prefs → 0020_user_scripts. Chỉ có một head. Kiểm trực tiếp catalog PostgreSQL xác nhận hai cột notify là boolean, NOT NULL, default true và cả hai người dùng cũ đều nhận true. chart_drawings có khóa chính ghép user_id/instrument_id, hai khóa ngoại CASCADE và check version >= 1. user_scripts có khóa chính id, khóa ngoại user_id CASCADE, check tên 1–80 ký tự, code tối đa 32768 byte, kind indicator/strategy và index user_id/updated_at.

Ba bộ test PostgreSQL dùng riêng iprm-v3-pgtest tại 127.0.0.1:5439, database iprm_test. Xác nhận container ID, port mapping, volume và danh tính DB trước khi chạy. Lượt diễn tập tạo một role đăng nhập tạm có quyền CREATE trên database thử, không đọc mật khẩu hiện hữu. Fixture tạo và xóa schema riêng mỗi ca. Role và quyền của nó được thu hồi trong finally.

~~~powershell
# Đặt DATABASE_URL_TEST và DATABASE_URL bằng URL role thử vừa tạo.
# SECRET_KEY dùng giá trị ngẫu nhiên riêng cho tiến trình.
$base = Join-Path $env:TEMP ("iprm-f02-" + [guid]::NewGuid())
uv run --locked --offline pytest tests/test_v3_drawings_pg.py tests/test_v3_user_prefs_pg.py tests/test_v3_user_scripts_pg.py -r sxfE --tb=short --basetemp $base
~~~

Kết quả 31 pass, 0 fail, 0 skip, 0 xfail. Thời gian pytest báo 35,76 giây. Không dùng database website làm fixture.

## Diễn tập rollback

Giữ nguồn và bản restore độc lập. Bản rollback được phục hồi từ cùng dump và tar vào database/volume mới, vẫn ở 0017. Chạy image cũ đã xác định revision trên network riêng, gắn volume báo cáo chỉ đọc và dùng URL `postgresql+psycopg://iprm_f02@rollback:5432/iprm_f02`. Bật secret ngẫu nhiên, AI stub, SMTP trống và không bật OAuth. Cổng ứng dụng thử là 19564 trên loopback. Kiểm health, đăng nhập tài khoản giả, danh mục và tải báo cáo qua API. Cả bốn trả HTTP 200 và SHA256 báo cáo khớp.

### Lệnh chạy ứng dụng rollback thử

Chỉ chạy sau khi kiểm tra volume rollback, revision 0017 và tên network riêng. Dùng image đã xác minh head và nhãn revision ở bước dựng môi trường. Đăng nhập bằng tài khoản giả đã tạo trong bước seed, rồi tải báo cáo qua API. Trong lượt thực tế, health, login, danh sách danh mục và tải tệp đều trả 200.

~~~powershell
$env:DATABASE_URL = 'postgresql+psycopg://iprm_f02@rollback:5432/iprm_f02'
$App = "$($Project)-app"
docker run -d --name $App --label "f02.owner=$Project" --network $env:F02_NETWORK --mount "type=volume,src=$($Project)_rollback_reports,dst=/data/reports,readonly" -p 127.0.0.1:19564:8000 -e DATABASE_URL -e SECRET_KEY -e COOKIE_SECURE=false -e IPRM_AI_PROVIDER=stub -e IPRM_SMTP_URL= $LegacyImage
if ($LASTEXITCODE -ne 0) { throw 'Rollback app failed' }
~~~

Dùng HTTP client có cookie jar để POST tới `/api/v1/auth/login` và GET tới `/api/v1/portfolios`. Tải `/api/v1/portfolios/10000000-0000-0000-0000-000000000001/reports/30000000-0000-0000-0000-000000000001/file` và đối chiếu SHA256 với report_jobs. Giữ mật khẩu thử trong tiến trình. Không ghi cookie, token hoặc mật khẩu vào log.

Với website, khi có phê duyệt, cần dừng mọi writer và xác nhận thời điểm dừng ghi, lưu cặp backup cùng mốc, kiểm phục hồi trên đích mới, rồi xác nhận image tương thích và dữ liệu trước khi đổi lưu lượng. Giữ DB đã nâng để điều tra. Nếu cần chuyển lại, dừng writer, đối chiếu dữ liệu phát sinh và quyết định cách xử lý trước khi trỏ về đích đã kiểm. Dữ liệu phát sinh sau backup có nguy cơ mất khi quay về snapshot. Không dùng downgrade phá hủy làm phương án mặc định. Chưa diễn tập chuyển lưu lượng website và chưa xác nhận RTO/RPO trên dữ liệu thật.

## Thời gian và dọn dẹp

| Bước | Thời gian đo lượt cuối | Mã thoát |
|---|---:|---:|
| Build image ứng dụng cũ | 11,53 s | 0 |
| Khởi chạy Compose thử | 4,98 s | 0 |
| Upgrade 0017 | 2,42 s | 0 |
| Backup và đọc cấu trúc archive | 0,73 s | 0 |
| Restore vào hai đích | 1,43 s | 0 |
| Upgrade từ 0017 lên head | 1,51 s | 0 |
| Kiểm schema và đối chiếu dữ liệu | 0,57 s và 0,23 s | 0 |
| Kiểm ứng dụng rollback, gồm chờ khởi động | 6,07 s | 0 |
| Pytest PostgreSQL, gồm khởi động runner | 47,99 s | 0 |

Thời gian là số đo trên dữ liệu giả nhỏ, không phải dự báo thời gian khôi phục website. Lượt đầu bị chặn bởi trùng subnet, lượt tiếp theo thiếu mật khẩu PG thử, một lượt dừng do kiểm sai tiền tố container ID. Đã chọn subnet khác, dùng role tạm và sửa kiểm ID. Lượt cuối hoàn thành toàn bộ.

Trong finally, xóa container ứng dụng rollback có nhãn sở hữu của project, chạy down với volumes cho đúng Compose thử, rồi gỡ đúng hai tag image thử. Không xóa cache hay volume của project khác. Kiểm tra không còn container, network, volume, tag hay listener ở 19561–19564. Snapshot tài nguyên được bảo vệ trước/sau không khác biệt về container ID, image ID/tag, trạng thái, volume và network/subnet. V2 8443, V3 9443/9080, Mailpit 9025 và PG 5439 vẫn nghe. Preview 19448 đã dừng trước diễn tập và vẫn dừng sau đó. Role thử đã xóa, số schema t_ còn lại bằng mức trước đó.

Bằng chứng diễn tập chỉ gồm dữ liệu giả. Không đưa dump, tar, secrets hoặc đường dẫn cá nhân vào Git. Dừng tại F02, chờ Independent QA.
