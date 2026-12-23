# Summary: registry-07fa52b-backend.json

- report sha256: `b19af2817ae5bb017b12a45a02d0c069a8283183961420384ad2c280a591c3a7`
- scanner: Grype 0.124.0
- DB schema: v6.1.11
- DB built: 2026-12-23T06:20:21Z
- DB from: https://grype.anchore.io/databases/v6/vulnerability-db_v6.1.11_2026-12-23T00:18:35Z_1798006821.tar.zst?checksum=sha256%3Af5ff66784f60a71d5f4137e0f2cbb8b8e53798a3ccbe85f587c7d8de7c7a4b77
- scan timestamp: 2026-12-23T13:53:42.726717584Z
- target: `ghcr.io/quan0604/iprm-backend@sha256:f891e507dd97154dac7e4e1b218989c157272960a297c2ad95a45f08a8375bbd`
- platform manifest: `sha256:f969f6aa423350e67545a1e62b80cf56c9593b0c9017d0ccc5523987c41b0331`
- distro: debian 13.8

## Counts

- matches: 221
- unique vulnerability ids: 121
- unique packages: 44
- by severity: Critical=2, High=64, Medium=86, Low=14, Negligible=55
- by fix state: fixed=21, not-fixed=58, wont-fix=142
- Critical/High: 66 matches, 66 unique (id, package), 23 unique ids

## Critical/High

| Severity | ID | Aliases | Package | Version | Type | Fix state | Fix versions |
|---|---|---|---|---|---|---|---|
| Critical | CVE-2026-151128 |  | perl-base | 5.40.1-6+deb13u1 | deb | not-fixed |  |
| Critical | CVE-2026-151129 |  | perl-base | 5.40.1-6+deb13u1 | deb | not-fixed |  |
| High | CVE-2025-69720 |  | libncursesw6 | 6.5+20250216-2 | deb | wont-fix |  |
| High | CVE-2025-69720 |  | libtinfo6 | 6.5+20250216-2 | deb | wont-fix |  |
| High | CVE-2025-69720 |  | ncurses-base | 6.5+20250216-2 | deb | wont-fix |  |
| High | CVE-2025-69720 |  | ncurses-bin | 6.5+20250216-2 | deb | wont-fix |  |
| High | CVE-2026-102010 |  | gcc-14-base | 14.2.0-19 | deb | wont-fix |  |
| High | CVE-2026-102010 |  | libgcc-s1 | 14.2.0-19 | deb | wont-fix |  |
| High | CVE-2026-102010 |  | libstdc++6 | 14.2.0-19 | deb | wont-fix |  |
| High | CVE-2026-119373 |  | libsqlite3-0 | 3.46.1-7+deb13u2 | deb | wont-fix |  |
| High | CVE-2026-119374 |  | libsqlite3-0 | 3.46.1-7+deb13u2 | deb | wont-fix |  |
| High | CVE-2026-119379 |  | libsqlite3-0 | 3.46.1-7+deb13u2 | deb | wont-fix |  |
| High | CVE-2026-119586 |  | libsqlite3-0 | 3.46.1-7+deb13u2 | deb | wont-fix |  |
| High | CVE-2026-120664 |  | libssl3t64 | 3.5.10-1~deb13u1 | deb | wont-fix |  |
| High | CVE-2026-120664 |  | openssl | 3.5.10-1~deb13u1 | deb | wont-fix |  |
| High | CVE-2026-120664 |  | openssl-provider-legacy | 3.5.10-1~deb13u1 | deb | wont-fix |  |
| High | CVE-2026-146837 |  | libc-bin | 2.41-12+deb13u6 | deb | wont-fix |  |
| High | CVE-2026-146837 |  | libc6 | 2.41-12+deb13u6 | deb | wont-fix |  |
| High | CVE-2026-146838 |  | libc-bin | 2.41-12+deb13u6 | deb | wont-fix |  |
| High | CVE-2026-146838 |  | libc6 | 2.41-12+deb13u6 | deb | wont-fix |  |
| High | CVE-2026-148636 |  | perl-base | 5.40.1-6+deb13u1 | deb | not-fixed |  |
| High | CVE-2026-154739 |  | libsqlite3-0 | 3.46.1-7+deb13u2 | deb | wont-fix |  |
| High | CVE-2026-154740 |  | libsqlite3-0 | 3.46.1-7+deb13u2 | deb | wont-fix |  |
| High | CVE-2026-54369 |  | libacl1 | 2.3.2-2+b1 | deb | wont-fix |  |
| High | CVE-2026-54370 |  | libacl1 | 2.3.2-2+b1 | deb | wont-fix |  |
| High | CVE-2026-76642 |  | bsdutils | 1:2.41.5-0+deb13u1 | deb | wont-fix |  |
| High | CVE-2026-76642 |  | libblkid1 | 2.41.5-0+deb13u1 | deb | wont-fix |  |
| High | CVE-2026-76642 |  | liblastlog2-2 | 2.41.5-0+deb13u1 | deb | wont-fix |  |
| High | CVE-2026-76642 |  | libmount1 | 2.41.5-0+deb13u1 | deb | wont-fix |  |
| High | CVE-2026-76642 |  | libsmartcols1 | 2.41.5-0+deb13u1 | deb | wont-fix |  |
| High | CVE-2026-76642 |  | libuuid1 | 2.41.5-0+deb13u1 | deb | wont-fix |  |
| High | CVE-2026-76642 |  | login | 1:4.16.0-2+really2.41.5-0+deb13u1 | deb | wont-fix |  |
| High | CVE-2026-76642 |  | mount | 2.41.5-0+deb13u1 | deb | wont-fix |  |
| High | CVE-2026-76642 |  | util-linux | 2.41.5-0+deb13u1 | deb | wont-fix |  |
| High | CVE-2026-78408 |  | bsdutils | 1:2.41.5-0+deb13u1 | deb | wont-fix |  |
| High | CVE-2026-78408 |  | libblkid1 | 2.41.5-0+deb13u1 | deb | wont-fix |  |
| High | CVE-2026-78408 |  | liblastlog2-2 | 2.41.5-0+deb13u1 | deb | wont-fix |  |
| High | CVE-2026-78408 |  | libmount1 | 2.41.5-0+deb13u1 | deb | wont-fix |  |
| High | CVE-2026-78408 |  | libsmartcols1 | 2.41.5-0+deb13u1 | deb | wont-fix |  |
| High | CVE-2026-78408 |  | libuuid1 | 2.41.5-0+deb13u1 | deb | wont-fix |  |
| High | CVE-2026-78408 |  | login | 1:4.16.0-2+really2.41.5-0+deb13u1 | deb | wont-fix |  |
| High | CVE-2026-78408 |  | mount | 2.41.5-0+deb13u1 | deb | wont-fix |  |
| High | CVE-2026-78408 |  | util-linux | 2.41.5-0+deb13u1 | deb | wont-fix |  |
| High | CVE-2026-78409 |  | bsdutils | 1:2.41.5-0+deb13u1 | deb | wont-fix |  |
| High | CVE-2026-78409 |  | libblkid1 | 2.41.5-0+deb13u1 | deb | wont-fix |  |
| High | CVE-2026-78409 |  | liblastlog2-2 | 2.41.5-0+deb13u1 | deb | wont-fix |  |
| High | CVE-2026-78409 |  | libmount1 | 2.41.5-0+deb13u1 | deb | wont-fix |  |
| High | CVE-2026-78409 |  | libsmartcols1 | 2.41.5-0+deb13u1 | deb | wont-fix |  |
| High | CVE-2026-78409 |  | libuuid1 | 2.41.5-0+deb13u1 | deb | wont-fix |  |
| High | CVE-2026-78409 |  | login | 1:4.16.0-2+really2.41.5-0+deb13u1 | deb | wont-fix |  |
| High | CVE-2026-78409 |  | mount | 2.41.5-0+deb13u1 | deb | wont-fix |  |
| High | CVE-2026-78409 |  | util-linux | 2.41.5-0+deb13u1 | deb | wont-fix |  |
| High | CVE-2026-78410 |  | bsdutils | 1:2.41.5-0+deb13u1 | deb | wont-fix |  |
| High | CVE-2026-78410 |  | libblkid1 | 2.41.5-0+deb13u1 | deb | wont-fix |  |
| High | CVE-2026-78410 |  | liblastlog2-2 | 2.41.5-0+deb13u1 | deb | wont-fix |  |
| High | CVE-2026-78410 |  | libmount1 | 2.41.5-0+deb13u1 | deb | wont-fix |  |
| High | CVE-2026-78410 |  | libsmartcols1 | 2.41.5-0+deb13u1 | deb | wont-fix |  |
| High | CVE-2026-78410 |  | libuuid1 | 2.41.5-0+deb13u1 | deb | wont-fix |  |
| High | CVE-2026-78410 |  | login | 1:4.16.0-2+really2.41.5-0+deb13u1 | deb | wont-fix |  |
| High | CVE-2026-78410 |  | mount | 2.41.5-0+deb13u1 | deb | wont-fix |  |
| High | CVE-2026-78410 |  | util-linux | 2.41.5-0+deb13u1 | deb | wont-fix |  |
| High | CVE-2026-82560 |  | perl-base | 5.40.1-6+deb13u1 | deb | wont-fix |  |
| High | CVE-2026-9538 |  | perl-base | 5.40.1-6+deb13u1 | deb | wont-fix |  |
| High | CVE-2026-95619 |  | gcc-14-base | 14.2.0-19 | deb | wont-fix |  |
| High | CVE-2026-95619 |  | libgcc-s1 | 14.2.0-19 | deb | wont-fix |  |
| High | CVE-2026-95619 |  | libstdc++6 | 14.2.0-19 | deb | wont-fix |  |
