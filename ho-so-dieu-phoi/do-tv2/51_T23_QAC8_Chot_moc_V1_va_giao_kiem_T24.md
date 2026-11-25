# 51 · DO TV2 · Chốt mốc hợp đồng V1 và giao kiểm tích hợp T24

**25/11/2026 · B0.** Công nhận T23-QAC-8 PASS trong phạm vi sửa và chốt mốc hợp đồng V1 tại f1daf561ff987cb8cc43936db178f6de023c937a, tree e99631e7954527d185c0389b828ca3f798043897. QAC7-F1 và phần kỹ thuật MT-06-09 đã đóng. QAC-7 FAIL trên 0dcd9759 giữ theo lịch sử. PR #38 mở, base f72e384741c9ee42bb153a47376990457fc70141. CI 45552344380 PASS 3/3, FX-0 67/67. DO kiểm lại 21/21 mục SHA-256 của bằng chứng QAC-8 và diff IMP-10 đúng 2 tệp +28/−1. Số +29 trong hồ sơ 49 là nhầm tổng dòng chạm.

T22 37e3146dff264d8e3568642f4fba766e008979a9 là mốc tham chiếu của QA. QA ghi 10/10 dòng F-02 đủ căn cứ kỹ thuật. DO TV1 nhận đối chiếu ma trận và giữ trạng thái T22 theo thứ tự triển khai hiện hành. Leader nhận bốn mục MT-06-04, MT-06-09, MT-06-10, MT-09-01 để xác nhận trạng thái quản trị. 12 dòng ngoài F-02 theo owner. Đối chiếu bảng 10 dòng theo đúng ID và SHA trước khi cập nhật: bảng đính kèm QAC-8 vẫn dẫn c0cb28b/QAC-6 và liệt kê MT-06-09 ở phần chờ quyết định.

## Task tiếp theo · T24-QAC-4 · QA_TESTER TV2 · Kiểm tích hợp V1

Cặp ghim: T24 86d91ded1c52284bed045ec0f67e831124d7627a, tree 04d9a4948f7673713cb72555c98cb54dfc01ad2f, và T23 f1daf561ff987cb8cc43936db178f6de023c937a. DO xác minh ref T24 trên GitHub và tái chạy oracle từ Git archive: FX-1…FX-7 và file hashes đều PASS. Verdict tích hợp chờ đối chiếu contract với fixture trên cả cặp.

1. So delta T23 từ cặp dùng trong T24-QAC-3. Chạy oracle T24 và checker T23, tái kiểm 17 điểm tích hợp QAC-3 theo phần bị ảnh hưởng, ghi căn cứ kế thừa phần còn lại.
2. Tập trung FX-1 lượng/giá/phí, FX-3 hai chiều/fee theo fx_from/điểm giữa ROUND_HALF_UP, FX-4 ID upload–commit và lần nhập lại, FX-6 cutoff 14:44/14:45/14:46 cùng ca B2. Với FX-2/5/7 ghi mapping fixture → operation/JSON path → expected/actual hoặc căn cứ kế thừa. Kiểm tác động LĐ-V2-01…04 và phân biệt bằng chứng contract planned với runtime.
3. Bàn giao verdict tích hợp PASS/FAIL/BLOCKED, SHA/tree, từng sai lệch và nguồn. Sai lệch fixture chuyển DO TV2 để phối hợp Leader và TV3. Khi PASS, trình Leader chốt T24 và thứ tự PR T24 → PR #38 → PR tracker backend; thao tác PR/merge theo ủy quyền của Chủ dự án.

## Manifest tổng T23

Base f72e384741c9ee42bb153a47376990457fc70141, nền QAC-6 c0cb28b327fda6132acfd9b21604e29be28753ee, nền QAC-7 0dcd9759de9c620f6a433aa67ebfcd7480843c1d, head f1daf561ff987cb8cc43936db178f6de023c937a. Bằng chứng QAC-8: C:/iprm-t23-qac8-evidence/SHA256SUMS.txt (21/21), manifest IMP-10: C:/workspace/iprm-t23-imp9-evidence/SHA256SUMS.txt (18/18 đã xác minh tại hồ sơ 50), CI run 45552344380. SHA-256 dưới đây tính từ Git blob của 19 file đổi so với base.

```text
efcd95f5fae9856331adf75db514d7f0a55ece54737c639decd95a51d29c27ac  .github/workflows/ci.yml
4468a6da813c5faf6525bf3180b4116946fde6eeb39fba2082ab2b7aa632fe51  Ke_hoach_v2/03_Hop_dong_API_v2.md
544fb829d112302b4ccec252d0a4e68401766b8a51a67ae43bc7dcaa4fce0801  backend/app/cli.py
c9bd8936f469d982ca5dfb481e809949bb4e8c692d7fa130fd6b7b97fc1a7256  backend/app/main.py
924cfc132e6e6430103592fd43b82b2d2e9fbcafa10090aff0b3e1916fcf4b7d  backend/app/market_data/twelvedata.py
753c92ee5573c8f9f32bf00f38ed97bc44d1035df5604070b80d4d8dbf7cd640  backend/app/worker.py
6ebf60a7d82ce0239427a614bbcb986a79e9ce985704cb329bac6f1b6c5a0b0a  backend/pyproject.toml
ec887f01191dab4856c90833229bf6db383c5d4b947d4c2d24ca5c1a5dfc2147  backend/tests/test_openapi_runtime_t08.py
e661d7479b79bc71ad0f5026ad023eb2dd7a3d8bec00f099666a6eb48d840907  backend/tests/test_openapi_runtime_t11.py
a240c6afffd3299fbb1736f360b92dbdd0212d4b3aa6aacc1f5965f291e9959c  backend/uv.lock
bcf1bd658f3c8e4e741fa89d6c4e8fac1174e9f04985aa94c169d48d909d7360  deploy/demo-flow.ps1
8c901c2b9984dc0c74891d8dd039f5cc900dc4b01a5e815fc22f45ef390f5673  docs/hop-dong/fx-examples-map.md
224fe9dbfd12709ff1a4f96aece66b61d88cc9f9b28806fd77738e24607cf7cb  docs/hop-dong/fx-map.md
b879b442e52da1b0419345b786c68cd3d37fb46c630a054fb47f07983783d402  docs/hop-dong/kiem_tra_f02_mt1604.py
4ea636849f01380a849d634f329a1885932f1644b0f636c67c1eb5219ecefdd1  docs/hop-dong/kiem_tra_mau.py
c6e9f355d29109f7926e637f7933850094bc34378748df1000da1b869a822a45  docs/hop-dong/mau/v2.json
e2a310593acec65caad1fa33a735f1c5b8ea71fe5411383732cd0d15053a422a  docs/hop-dong/openapi.yaml
965eade3803fe5106cd8bc842480da465db7ec35ff294aa63ea9ec39af4c00ca  docs/tv2/architecture-v2.md
9d7397093b8469488525be427ce0a9f5d98dbb34eba051beb723ca348040c952  docs/tv2/erd-v2.md
```
