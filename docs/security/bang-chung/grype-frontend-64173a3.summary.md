# Summary: registry-64173a3-frontend.json

- report sha256: `67fbe56d20240e2063a93a892f37e977e317d69ff8aae6e7d87ec8ecc2622171`
- scanner: Grype 0.124.0
- DB schema: v6.1.11
- DB built: 2026-12-23T06:20:21Z
- DB from: https://grype.anchore.io/databases/v6/vulnerability-db_v6.1.11_2026-12-23T00:18:35Z_1798006821.tar.zst?checksum=sha256%3Af5ff66784f60a71d5f4137e0f2cbb8b8e53798a3ccbe85f587c7d8de7c7a4b77
- scan timestamp: 2026-12-23T13:34:10.90719501Z
- target: `ghcr.io/quan0604/iprm-frontend@sha256:ae489c58e0e3551c319277ac11dbd96b8764c0c75e4ce974d42172dc98ec8a1e`
- platform manifest: `sha256:014e4af32845f366ef30e4e232c55e6e25d789ca0299a2c4e65ad4f38c8d14cb`
- distro: alpine 3.21.3

## Counts

- matches: 290
- unique vulnerability ids: 216
- unique packages: 24
- by severity: Critical=30, High=126, Medium=108, Low=25, Unknown=1
- by fix state: =8, fixed=231, unknown=51
- Critical/High: 156 matches, 156 unique (id, package), 120 unique ids

## Critical/High

| Severity | ID | Aliases | Package | Version | Type | Fix state | Fix versions |
|---|---|---|---|---|---|---|---|
| Critical | CVE-2025-15467 |  | libcrypto3 | 3.3.3-r0 | apk | fixed | 3.3.6-r0 |
| Critical | CVE-2025-15467 |  | libssl3 | 3.3.3-r0 | apk | fixed | 3.3.6-r0 |
| Critical | CVE-2025-48174 |  | libavif | 1.0.4-r0 | apk | unknown |  |
| Critical | CVE-2025-49794 |  | libxml2 | 2.13.4-r6 | apk | fixed | 2.13.9-r0 |
| Critical | CVE-2025-49796 |  | libxml2 | 2.13.4-r6 | apk | fixed | 2.13.9-r0 |
| Critical | CVE-2025-9230 |  | libcrypto3 | 3.3.3-r0 | apk | fixed | 3.3.5-r0 |
| Critical | CVE-2025-9230 |  | libssl3 | 3.3.3-r0 | apk | fixed | 3.3.5-r0 |
| Critical | CVE-2026-10536 |  | curl | 8.12.1-r1 | apk | unknown |  |
| Critical | CVE-2026-111497 |  | brotli-libs | 1.1.0-r2 | apk | fixed | 1.1.1-r0 |
| Critical | CVE-2026-11856 |  | curl | 8.12.1-r1 | apk | unknown |  |
| Critical | CVE-2026-18924 |  | curl | 8.12.1-r1 | apk | unknown |  |
| Critical | CVE-2026-19931 |  | curl | 8.12.1-r1 | apk | unknown |  |
| Critical | CVE-2026-31789 |  | libcrypto3 | 3.3.3-r0 | apk | fixed | 3.3.7-r0 |
| Critical | CVE-2026-31789 |  | libssl3 | 3.3.3-r0 | apk | fixed | 3.3.7-r0 |
| Critical | CVE-2026-34182 |  | libcrypto3 | 3.3.3-r0 | apk | fixed | 3.3.7-r1 |
| Critical | CVE-2026-34182 |  | libssl3 | 3.3.3-r0 | apk | fixed | 3.3.7-r1 |
| Critical | CVE-2026-4738 |  | zlib | 1.3.1-r2 | apk | fixed | 1.4-r0 |
| Critical | CVE-2026-63073 |  | libcrypto3 | 3.3.3-r0 | apk | fixed | 3.3.7-r1 |
| Critical | CVE-2026-63073 |  | libssl3 | 3.3.3-r0 | apk | fixed | 3.3.7-r1 |
| Critical | CVE-2026-75803 |  | libcrypto3 | 3.3.3-r0 | apk | fixed | 3.3.7-r1 |
| Critical | CVE-2026-75803 |  | libssl3 | 3.3.3-r0 | apk | fixed | 3.3.7-r1 |
| Critical | CVE-2026-86414 |  | curl | 8.12.1-r1 | apk | unknown |  |
| Critical | CVE-2026-87866 |  | curl | 8.12.1-r1 | apk | unknown |  |
| Critical | CVE-2026-8924 |  | curl | 8.12.1-r1 | apk | fixed | 8.14.1-r3 |
| Critical | CVE-2026-8924 |  | libcurl | 8.12.1-r1 | apk | fixed | 8.14.1-r3 |
| Critical | CVE-2026-8926 |  | curl | 8.12.1-r1 | apk | unknown |  |
| Critical | CVE-2026-8927 |  | curl | 8.12.1-r1 | apk | fixed | 8.14.1-r3 |
| Critical | CVE-2026-8927 |  | libcurl | 8.12.1-r1 | apk | fixed | 8.14.1-r3 |
| Critical | CVE-2026-9079 |  | curl | 8.12.1-r1 | apk | unknown |  |
| Critical | CVE-2026-92388 |  | curl | 8.12.1-r1 | apk | unknown |  |
| High | CVE-2025-49795 |  | libxml2 | 2.13.4-r6 | apk | fixed | 2.13.9-r0 |
| High | CVE-2025-5399 |  | curl | 8.12.1-r1 | apk | fixed | 8.14.1-r0 |
| High | CVE-2025-5399 |  | libcurl | 8.12.1-r1 | apk | fixed | 8.14.1-r0 |
| High | CVE-2025-59375 |  | libexpat | 2.7.0-r0 | apk | fixed | 2.7.2-r0 |
| High | CVE-2025-6021 |  | libxml2 | 2.13.4-r6 | apk | fixed | 2.13.9-r0 |
| High | CVE-2025-61144 |  | tiff | 4.7.0-r0 | apk | unknown |  |
| High | CVE-2025-64720 |  | libpng | 1.6.47-r0 | apk | fixed | 1.6.53-r0 |
| High | CVE-2025-65018 |  | libpng | 1.6.47-r0 | apk | fixed | 1.6.53-r0 |
| High | CVE-2025-66293 |  | libpng | 1.6.47-r0 | apk | fixed | 1.6.53-r0 |
| High | CVE-2025-69419 |  | libcrypto3 | 3.3.3-r0 | apk | fixed | 3.3.6-r0 |
| High | CVE-2025-69419 |  | libssl3 | 3.3.3-r0 | apk | fixed | 3.3.6-r0 |
| High | CVE-2025-69420 |  | libcrypto3 | 3.3.3-r0 | apk | fixed | 3.3.6-r0 |
| High | CVE-2025-69420 |  | libssl3 | 3.3.3-r0 | apk | fixed | 3.3.6-r0 |
| High | CVE-2025-69421 |  | libcrypto3 | 3.3.3-r0 | apk | fixed | 3.3.6-r0 |
| High | CVE-2025-69421 |  | libssl3 | 3.3.3-r0 | apk | fixed | 3.3.6-r0 |
| High | CVE-2025-8176 |  | tiff | 4.7.0-r0 | apk |  |  |
| High | CVE-2025-8177 |  | tiff | 4.7.0-r0 | apk |  |  |
| High | CVE-2025-9086 |  | curl | 8.12.1-r1 | apk | fixed | 8.14.1-r2 |
| High | CVE-2025-9086 |  | libcurl | 8.12.1-r1 | apk | fixed | 8.14.1-r2 |
| High | CVE-2026-102633 |  | libexpat | 2.7.0-r0 | apk | fixed | 2.9.0-r0 |
| High | CVE-2026-103111 |  | pcre2 | 10.43-r0 | apk | fixed | 10.43-r1 |
| High | CVE-2026-107891 |  | musl | 1.2.5-r9 | apk | fixed | 1.2.5-r12 |
| High | CVE-2026-107891 |  | musl-utils | 1.2.5-r9 | apk | fixed | 1.2.5-r12 |
| High | CVE-2026-107928 |  | curl | 8.12.1-r1 | apk | unknown |  |
| High | CVE-2026-107929 |  | curl | 8.12.1-r1 | apk | unknown |  |
| High | CVE-2026-113351 |  | libexpat | 2.7.0-r0 | apk | fixed | 2.10.0-r0 |
| High | CVE-2026-115506 |  | libexpat | 2.7.0-r0 | apk | fixed | 2.10.0-r0 |
| High | CVE-2026-117610 |  | libexpat | 2.7.0-r0 | apk | fixed | 2.10.0-r0 |
| High | CVE-2026-118370 |  | libexpat | 2.7.0-r0 | apk | fixed | 2.10.0-r0 |
| High | CVE-2026-11979 |  | libxml2 | 2.13.4-r6 | apk | fixed | 2.13.9-r2 |
| High | CVE-2026-12064 |  | curl | 8.12.1-r1 | apk | unknown |  |
| High | CVE-2026-125350 |  | libxslt | 1.1.42-r2 | apk | fixed | 1.1.42-r3 |
| High | CVE-2026-13608 |  | curl | 8.12.1-r1 | apk | unknown |  |
| High | CVE-2026-140044 |  | busybox | 1.37.0-r12 | apk | fixed | 1.37.0-r15 |
| High | CVE-2026-140044 |  | busybox-binsh | 1.37.0-r12 | apk | fixed | 1.37.0-r15 |
| High | CVE-2026-140044 |  | ssl_client | 1.37.0-r12 | apk | fixed | 1.37.0-r15 |
| High | CVE-2026-22695 |  | libpng | 1.6.47-r0 | apk | fixed | 1.6.54-r0 |
| High | CVE-2026-22801 |  | libpng | 1.6.47-r0 | apk | fixed | 1.6.54-r0 |
| High | CVE-2026-25210 |  | libexpat | 2.7.0-r0 | apk | fixed | 2.7.4-r0 |
| High | CVE-2026-25646 |  | libpng | 1.6.47-r0 | apk | fixed | 1.6.55-r0 |
| High | CVE-2026-27135 |  | nghttp2-libs | 1.64.0-r0 | apk | fixed | 1.68.1 |
| High | CVE-2026-28387 |  | libcrypto3 | 3.3.3-r0 | apk | fixed | 3.3.7-r0 |
| High | CVE-2026-28387 |  | libssl3 | 3.3.3-r0 | apk | fixed | 3.3.7-r0 |
| High | CVE-2026-28388 |  | libcrypto3 | 3.3.3-r0 | apk | fixed | 3.3.7-r0 |
| High | CVE-2026-28388 |  | libssl3 | 3.3.3-r0 | apk | fixed | 3.3.7-r0 |
| High | CVE-2026-28389 |  | libcrypto3 | 3.3.3-r0 | apk | fixed | 3.3.7-r0 |
| High | CVE-2026-28389 |  | libssl3 | 3.3.3-r0 | apk | fixed | 3.3.7-r0 |
| High | CVE-2026-28390 |  | libcrypto3 | 3.3.3-r0 | apk | fixed | 3.3.7-r0 |
| High | CVE-2026-28390 |  | libssl3 | 3.3.3-r0 | apk | fixed | 3.3.7-r0 |
| High | CVE-2026-31790 |  | libcrypto3 | 3.3.3-r0 | apk | fixed | 3.3.7-r0 |
| High | CVE-2026-31790 |  | libssl3 | 3.3.3-r0 | apk | fixed | 3.3.7-r0 |
| High | CVE-2026-33416 |  | libpng | 1.6.47-r0 | apk | fixed | 1.6.56-r0 |
| High | CVE-2026-33630 |  | c-ares | 1.34.5-r0 | apk | fixed | 1.34.8-r0 |
| High | CVE-2026-33636 |  | libpng | 1.6.47-r0 | apk | fixed | 1.6.56-r0 |
| High | CVE-2026-34183 |  | libcrypto3 | 3.3.3-r0 | apk | fixed | 3.3.7-r1 |
| High | CVE-2026-34183 |  | libssl3 | 3.3.3-r0 | apk | fixed | 3.3.7-r1 |
| High | CVE-2026-3805 |  | curl | 8.12.1-r1 | apk | fixed | 8.14.1-r3 |
| High | CVE-2026-3805 |  | libcurl | 8.12.1-r1 | apk | fixed | 8.14.1-r3 |
| High | CVE-2026-40200 |  | musl | 1.2.5-r9 | apk | fixed | 1.2.5-r11 |
| High | CVE-2026-40200 |  | musl-utils | 1.2.5-r9 | apk | fixed | 1.2.5-r11 |
| High | CVE-2026-41080 |  | libexpat | 2.7.0-r0 | apk | fixed | 2.8.1-r0 |
| High | CVE-2026-45186 |  | libexpat | 2.7.0-r0 | apk | fixed | 2.8.1-r0 |
| High | CVE-2026-45445 |  | libcrypto3 | 3.3.3-r0 | apk | fixed | 3.3.7-r1 |
| High | CVE-2026-45445 |  | libssl3 | 3.3.3-r0 | apk | fixed | 3.3.7-r1 |
| High | CVE-2026-45447 |  | libcrypto3 | 3.3.3-r0 | apk | fixed | 3.3.7-r1 |
| High | CVE-2026-45447 |  | libssl3 | 3.3.3-r0 | apk | fixed | 3.3.7-r1 |
| High | CVE-2026-4775 |  | tiff | 4.7.0-r0 | apk | fixed | 4.7.2-r0 |
| High | CVE-2026-5773 |  | curl | 8.12.1-r1 | apk | fixed | 8.14.1-r3 |
| High | CVE-2026-5773 |  | libcurl | 8.12.1-r1 | apk | fixed | 8.14.1-r3 |
| High | CVE-2026-6276 |  | curl | 8.12.1-r1 | apk | fixed | 8.14.1-r3 |
| High | CVE-2026-6276 |  | libcurl | 8.12.1-r1 | apk | fixed | 8.14.1-r3 |
| High | CVE-2026-63072 |  | libcrypto3 | 3.3.3-r0 | apk | fixed | 3.3.7-r1 |
| High | CVE-2026-63072 |  | libssl3 | 3.3.3-r0 | apk | fixed | 3.3.7-r1 |
| High | CVE-2026-63076 |  | libcrypto3 | 3.3.3-r0 | apk | fixed | 3.3.7-r1 |
| High | CVE-2026-63076 |  | libssl3 | 3.3.3-r0 | apk | fixed | 3.3.7-r1 |
| High | CVE-2026-66046 |  | libexpat | 2.7.0-r0 | apk | fixed | 2.8.4-r0 |
| High | CVE-2026-6732 |  | libxml2 | 2.13.4-r6 | apk | fixed | 2.13.9-r1 |
| High | CVE-2026-69184 |  | c-ares | 1.34.5-r0 | apk | unknown |  |
| High | CVE-2026-72897 |  | libcrypto3 | 3.3.3-r0 | apk | fixed | 3.3.7-r2 |
| High | CVE-2026-72897 |  | libssl3 | 3.3.3-r0 | apk | fixed | 3.3.7-r2 |
| High | CVE-2026-76641 |  | libexpat | 2.7.0-r0 | apk | fixed | 2.8.4-r0 |
| High | CVE-2026-76956 |  | libexpat | 2.7.0-r0 | apk | fixed | 2.8.4-r0 |
| High | CVE-2026-76957 |  | libexpat | 2.7.0-r0 | apk | fixed | 2.8.4-r0 |
| High | CVE-2026-77214 |  | libexpat | 2.7.0-r0 | apk | fixed | 2.9.0-r0 |
| High | CVE-2026-80230 |  | curl | 8.12.1-r1 | apk | unknown |  |
| High | CVE-2026-80231 |  | curl | 8.12.1-r1 | apk | unknown |  |
| High | CVE-2026-82208 |  | curl | 8.12.1-r1 | apk | unknown |  |
| High | CVE-2026-82209 |  | curl | 8.12.1-r1 | apk | unknown |  |
| High | CVE-2026-8286 |  | curl | 8.12.1-r1 | apk | fixed | 8.14.1-r3 |
| High | CVE-2026-8286 |  | libcurl | 8.12.1-r1 | apk | fixed | 8.14.1-r3 |
| High | CVE-2026-84782 |  | libcrypto3 | 3.3.3-r0 | apk | fixed | 3.3.7-r2 |
| High | CVE-2026-84782 |  | libssl3 | 3.3.3-r0 | apk | fixed | 3.3.7-r2 |
| High | CVE-2026-84784 |  | libcrypto3 | 3.3.3-r0 | apk | fixed | 3.3.7-r2 |
| High | CVE-2026-84784 |  | libssl3 | 3.3.3-r0 | apk | fixed | 3.3.7-r2 |
| High | CVE-2026-85091 |  | zlib | 1.3.1-r2 | apk | fixed | 1.3.2-r1 |
| High | CVE-2026-86138 |  | libxml2 | 2.13.4-r6 | apk | fixed | 2.13.9-r2 |
| High | CVE-2026-86139 |  | libxml2 | 2.13.4-r6 | apk | fixed | 2.13.9-r2 |
| High | CVE-2026-86140 |  | libxml2 | 2.13.4-r6 | apk | fixed | 2.13.9-r2 |
| High | CVE-2026-86142 |  | libxml2 | 2.13.4-r6 | apk | fixed | 2.13.9-r2 |
| High | CVE-2026-86143 |  | libxml2 | 2.13.4-r6 | apk | fixed | 2.13.9-r2 |
| High | CVE-2026-86144 |  | libxml2 | 2.13.4-r6 | apk | fixed | 2.13.9-r2 |
| High | CVE-2026-86145 |  | pcre2 | 10.43-r0 | apk | fixed | 10.43-r1 |
| High | CVE-2026-86409 |  | curl | 8.12.1-r1 | apk | unknown |  |
| High | CVE-2026-86410 |  | curl | 8.12.1-r1 | apk | unknown |  |
| High | CVE-2026-87636 |  | libxslt | 1.1.42-r2 | apk | fixed | 1.1.42-r3 |
| High | CVE-2026-87862 |  | curl | 8.12.1-r1 | apk | unknown |  |
| High | CVE-2026-87863 |  | curl | 8.12.1-r1 | apk | unknown |  |
| High | CVE-2026-87864 |  | curl | 8.12.1-r1 | apk | unknown |  |
| High | CVE-2026-87865 |  | curl | 8.12.1-r1 | apk | unknown |  |
| High | CVE-2026-89157 |  | pcre2 | 10.43-r0 | apk | fixed | 10.43-r1 |
| High | CVE-2026-89161 |  | pcre2 | 10.43-r0 | apk | fixed | 10.43-r1 |
| High | CVE-2026-8932 |  | curl | 8.12.1-r1 | apk | unknown |  |
| High | CVE-2026-9076 |  | libcrypto3 | 3.3.3-r0 | apk | fixed | 3.3.7-r1 |
| High | CVE-2026-9076 |  | libssl3 | 3.3.3-r0 | apk | fixed | 3.3.7-r1 |
| High | CVE-2026-92386 |  | curl | 8.12.1-r1 | apk | unknown |  |
| High | CVE-2026-92387 |  | curl | 8.12.1-r1 | apk | unknown |  |
| High | CVE-2026-92389 |  | curl | 8.12.1-r1 | apk | unknown |  |
| High | CVE-2026-92390 |  | curl | 8.12.1-r1 | apk | unknown |  |
| High | CVE-2026-92391 |  | curl | 8.12.1-r1 | apk | unknown |  |
| High | CVE-2026-92392 |  | curl | 8.12.1-r1 | apk | fixed | 8.14.1-r3 |
| High | CVE-2026-92392 |  | libcurl | 8.12.1-r1 | apk | fixed | 8.14.1-r3 |
| High | CVE-2026-93990 |  | libexpat | 2.7.0-r0 | apk | fixed | 2.8.5-r0 |
| High | CVE-2026-94266 |  | curl | 8.12.1-r1 | apk | unknown |  |
| High | CVE-2026-9545 |  | curl | 8.12.1-r1 | apk | unknown |  |
| High | CVE-2026-9547 |  | curl | 8.12.1-r1 | apk | unknown |  |
| High | CVE-2026-9947 |  | libxslt | 1.1.42-r2 | apk | fixed | 1.1.42-r3 |
