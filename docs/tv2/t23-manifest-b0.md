# Manifest tổng T23 · B0

| Mốc | Commit |
|---|---|
| Base trước T23 | `f72e384741c9ee42bb153a47376990457fc70141` |
| QAC-6 | `c0cb28b327fda6132acfd9b21604e29be28753ee` |
| QAC-7, trước bản sửa phí FX | `0dcd9759de9c620f6a433aa67ebfcd7480843c1d` |
| QAC-8, mốc OpenAPI và mẫu V1 | `f1daf561ff987cb8cc43936db178f6de023c937a` |
| Head PR #38, IMP-11 | `0d79bd8819c5718342ca48575459c76bddbb218b` |
| T24 đã vào main | `65949496b528482400bf0d3ff9c7ef647104e0a7` |
| Merge T23 trên main | `d512f528922ffebb7a85f17ed7b1df6cecba622f` |

## Bằng chứng

- T23-QAC-8 PASS ở phần sửa phí FX. DO TV2 xác minh 21/21 mục trong manifest bằng chứng QA và 18/18 log IMP-10 theo hồ sơ 50–51. Delta IMP-11 sửa hai dòng ở một tệp ánh xạ, giữ OpenAPI và mẫu V1. T24-QAC-5 PASS, khép IP-13 theo LĐ-V2-06. [Hồ sơ 55](https://chatgpt.com/library?file_id=libfile_35c3a0b6948481918525af2f4d112862&account_id=personal)
- [PR #38](https://github.com/quan0604/NTELLIGENT-PORTFOLIO-RISK-MANAGEMENT/pull/38) và [CI của head PR](https://github.com/quan0604/NTELLIGENT-PORTFOLIO-RISK-MANAGEMENT/actions/runs/45558563684) có 3/3 job PASS, FX-0 demo-flow 67/67. CI sau merge trên `d512f528` được ghi tại [run 45561735836](https://github.com/quan0604/NTELLIGENT-PORTFOLIO-RISK-MANAGEMENT/actions/runs/45561735836).
- [PR #39](https://github.com/quan0604/NTELLIGENT-PORTFOLIO-RISK-MANAGEMENT/pull/39) mang fixture T24 `8c83e27`. Oracle FX-1…7 và hashes PASS trên bản xuất sạch đúng SHA, theo hồ sơ 55 và LĐ-V2-08.

| Job trên `main` · `d512f528` | Kết quả run `45561735836` |
|---|---|
| Backend, hợp đồng và FX-0 tĩnh | PASS. Pytest 1.108 test, checker 54/54. |
| Frontend | PASS. 82/82 test. |
| FX-0 demo-flow | PASS. Log ghi 67/67 bước, từ chối đúng chứng chỉ không tin cậy và sai hostname. |

- Manifest bằng chứng QAC-8 (SHA-256): 268201f4f97c919b31e5e7d8c0ea4ff27da938f77dbf2e7bb580c1e582b943c0
- Manifest log IMP-10 (SHA-256): 2d636e8e905f4cf0b766889cf734484bf985a166e5e815b72b251177495621d8

## SHA-256 đối với toàn bộ delta T23

Tính từ byte Git blob tại head PR #38 cho 19 tệp thay đổi so với base. Các blob này khớp nội dung khi T23 đã merge vào `main`.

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
5bca1442fb759e5f8f38a1eb8195c7181e5c5411148d4f3a01b62e06287a4332  docs/hop-dong/fx-examples-map.md
224fe9dbfd12709ff1a4f96aece66b61d88cc9f9b28806fd77738e24607cf7cb  docs/hop-dong/fx-map.md
b879b442e52da1b0419345b786c68cd3d37fb46c630a054fb47f07983783d402  docs/hop-dong/kiem_tra_f02_mt1604.py
4ea636849f01380a849d634f329a1885932f1644b0f636c67c1eb5219ecefdd1  docs/hop-dong/kiem_tra_mau.py
c6e9f355d29109f7926e637f7933850094bc34378748df1000da1b869a822a45  docs/hop-dong/mau/v2.json
e2a310593acec65caad1fa33a735f1c5b8ea71fe5411383732cd0d15053a422a  docs/hop-dong/openapi.yaml
965eade3803fe5106cd8bc842480da465db7ec35ff294aa63ea9ec39af4c00ca  docs/tv2/architecture-v2.md
9d7397093b8469488525be427ce0a9f5d98dbb34eba051beb723ca348040c952  docs/tv2/erd-v2.md
```
