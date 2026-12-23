# Grype · metadata ba image GHCR (07fa52b) và baseline 64173a3

## Công cụ và DB

| Mục | Giá trị |
|---|---|
| Scanner | `anchore/grype:0.124.0` (build `2026-12-17`, Git `f28c64817b91`) |
| Syft đi kèm | `v1.58.0` |
| DB schema | `v6.1.11` |
| DB built | `2026-12-23T06:20:21Z` |
| DB URL | `https://grype.anchore.io/databases/v6/vulnerability-db_v6.1.11_2026-12-23T00:18:35Z_1798006821.tar.zst` |
| Debian provider | captured `2026-12-23T00:19:03Z` |
| Alpine provider | captured `2026-12-23T00:18:51Z` |
| NVD | captured `2026-12-23T00:20:06Z` |
| GitHub advisories | captured `2026-12-23T00:19:04Z` |
| KEV | captured `2026-12-23T00:18:58Z` |
| EPSS | captured `2026-12-23T00:18:59Z` |

Lệnh và phạm vi: quét `registry:ghcr.io/...@sha256:<index>` trực tiếp trên digest GHCR,
`--platform linux/amd64`, scope mặc định `squashed`, output JSON đầy đủ. Không dùng
`--only-fixed`, `--ignore-states`, VEX hay rule ignore nào; không tắt rule để làm scan xanh.
Không dùng scan của image build cục bộ hay image SHA khác.

## Baseline 64173a3 — ba báo cáo tái lập từ digest GHCR

| Dịch vụ | Registry index digest | Platform manifest digest | Grype report SHA-256 | Matches | Unique CVE/advisory | Critical | High | Critical/High (match/id) |
|---|---|---|---|---|---|---|---|---|
| backend | `sha256:6c95819aa919caa8b12a11a1378f294b6a7b80e63da5a4d10146010450ac56ac` | `sha256:bc45cbd542285a89021d1771293a1b0199849c38ea5384b23919c3e0361d2181` | `f3535e7eee7b3da29ea7a6a208943008e391cc9191930a3138eb95cb64f3e7cb` | 484 | 234 | 8 | 120 | 128 / 53 |
| frontend | `sha256:ae489c58e0e3551c319277ac11dbd96b8764c0c75e4ce974d42172dc98ec8a1e` | `sha256:014e4af32845f366ef30e4e232c55e6e25d789ca0299a2c4e65ad4f38c8d14cb` | `67fbe56d20240e2063a93a892f37e977e317d69ff8aae6e7d87ec8ecc2622171` | 290 | 216 | 30 | 126 | 156 / 120 |
| edge | `sha256:a4c317e7b7276b9f8a52c78355ad3524a247bf772d245f592e142a8255d94b90` | `sha256:8f27affd141b2d0f95a1a34e88b54afa2d23d40e72f68410ca53123085d17d31` | `d6c18f6a9bca79a0fa9c1146c243c3fe58e1ac057ad10c4e5c8c0d37be8a388c` | 208 | 176 | 18 | 94 | 112 / 99 |

Thời điểm scan: backend `2026-12-23T13:45:25Z`, frontend `2026-12-23T13:34:10Z`,
edge `2026-12-23T13:46:56Z`.

## Image mới 07fa52b — ba báo cáo trên digest cuối

| Dịch vụ | Registry index digest | Platform manifest digest | Attestation manifest digest | Grype report SHA-256 | Matches | Critical | High |
|---|---|---|---|---|---|---|---|
| backend | `sha256:f891e507dd97154dac7e4e1b218989c157272960a297c2ad95a45f08a8375bbd` | `sha256:f969f6aa423350e67545a1e62b80cf56c9593b0c9017d0ccc5523987c41b0331` | `sha256:765fe3a4089497cbd745be045a6ca474033b02b3cb26e8b3961517a3ceb8a2b8` | `b19af2817ae5bb017b12a45a02d0c069a8283183961420384ad2c280a591c3a7` | 221 | 2 | 64 |
| frontend | `sha256:f22e26aa0dbf0fe43901ea500135f6cb44e51c9a3804636c8cd54a1761a47b43` | `sha256:c4f30ddf0847e62bee24aa465c755c5e0c18995911dc5f32cc18d65500e4d048` | `sha256:5a06ecad97d75569773dba3a6d3cdb1baa1b21c912db0b5bb106783b306f33be` | `9dc8c9cee140a8aa4b03aff97d3dbd274617ce23c03ee5c67b9fbc1fb26f44b6` | 0 | 0 | 0 |
| edge | `sha256:05b27c7c0f6f84578df617d95f25fde7218a43c52a6d77d1194b8958fa04b922` | `sha256:9d56bb59e646ae391b0f1f8410c27154a9fcbb6571748318d2300715b30a5c87` | `sha256:ca29af88b56e49a0fb9c446cd1b1a5028f6ff415e23da75f32af97a3ec4ccd69` | `41809c00ebedbada5ec13a3eede3f971e47601a6ed02e6985c9e6844b45396c5` | 0 | 0 | 0 |

Thời điểm scan: backend `2026-12-23T13:53:42Z`, frontend `2026-12-23T13:45:30Z`,
edge `2026-12-23T13:47:24Z`.

## SBOM / provenance image mới

| Dịch vụ | SBOM SHA-256 | SBOM bytes | Provenance SHA-256 | `verify-packages` |
|---|---|---|---|---|
| backend | `c14e9cfba85da404cf794476ca2620e9b23e97a42185395a742b8bd019420d05` | 1.220.048 | `861cb748199f1f7a03f8291165b6c79ee1dd417ca729189bb3657236d75fe6fb` | PASS (pypi 60/60, deb 87/87) |
| frontend | `537cc59a8924eaf44502a8b1ce4bccb3b4fdf4658b295addc166477aef64fa71` | 293.380 | `14f6f9b7b156d30434f7bebf9ca789cdc82b3d95cdb05ec581a7636a8a3aaaca` | PASS (apk 31/31) |
| edge | `881b52151398aa1ea3cac66054120e2f5b66c7833033ea5c945fc198001d766f` | 484.749 | `d48885f5f69696b6dd535c003f5dd187a4a67365a62cc17219ebdbbfe8ece12e` | PASS (apk 72/72) |

SHA-256 của SBOM là SHA-256 nội dung file CycloneDX; SHA-256 của provenance là SHA-256 blob đã commit
(LF theo `.gitattributes`). Các bản provenance trong working tree Windows có thể dùng CRLF trước khi Git
chuẩn hóa; khi đối chiếu phải dùng đúng blob đã commit, không dùng hash tạm của bản checkout.

SBOM được tạo bằng `anchore/syft:v1.58.0` trực tiếp từ `registry:ghcr.io/...@sha256:<platform manifest>`,
`--platform linux/amd64`; `metadata.component.name/version` của SBOM là repository và platform manifest digest
(ví dụ backend: `ghcr.io/quan0604/iprm-backend` / `sha256:f969f6...`), không phải hash tar `docker save`.
Provenance ghi registry index digest, platform manifest digest, attestation manifest digest, revision label,
rootfs layers, SBOM SHA-256, kết quả `verify-packages` và metadata scan.
