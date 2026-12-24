# Summary: registry-64173a3-backend.json

- report sha256: `f3535e7eee7b3da29ea7a6a208943008e391cc9191930a3138eb95cb64f3e7cb`
- scanner: Grype 0.124.0
- DB schema: v6.1.11
- DB built: 2026-12-23T06:20:21Z
- DB from: https://grype.anchore.io/databases/v6/vulnerability-db_v6.1.11_2026-12-23T00:18:35Z_1798006821.tar.zst?checksum=sha256%3Af5ff66784f60a71d5f4137e0f2cbb8b8e53798a3ccbe85f587c7d8de7c7a4b77
- scan timestamp: 2026-12-23T13:45:25.183379603Z
- target: `ghcr.io/quan0604/iprm-backend@sha256:6c95819aa919caa8b12a11a1378f294b6a7b80e63da5a4d10146010450ac56ac`
- platform manifest: `sha256:bc45cbd542285a89021d1771293a1b0199849c38ea5384b23919c3e0361d2181`
- distro: debian 12.15

## Counts

- matches: 484
- unique vulnerability ids: 234
- unique packages: 62
- by severity: Critical=8, High=120, Medium=231, Low=32, Negligible=91, Unknown=2
- by fix state: fixed=104, not-fixed=263, wont-fix=117
- Critical/High: 128 matches, 123 unique (id, package), 53 unique ids

## Critical/High

| Severity | ID | Aliases | Package | Version | Type | Fix state | Fix versions |
|---|---|---|---|---|---|---|---|
| Critical | CVE-2025-7458 |  | libsqlite3-0 | 3.40.1-2+deb12u2 | deb | wont-fix |  |
| Critical | CVE-2026-151128 |  | perl-base | 5.36.0-7+deb12u4 | deb | not-fixed |  |
| Critical | CVE-2026-151129 |  | perl-base | 5.36.0-7+deb12u4 | deb | not-fixed |  |
| Critical | CVE-2026-5450 |  | libc-bin | 2.36-9+deb12u14 | deb | wont-fix |  |
| Critical | CVE-2026-5450 |  | libc6 | 2.36-9+deb12u14 | deb | wont-fix |  |
| Critical | GHSA-hq85-5cpj-mr62 |  | uv | 0.11.13 | python | fixed | 0.13.4 |
| Critical | GHSA-m665-v7pm-7grj | CVE-2026-115905 | zip | 8.1.0 | rust-crate | fixed | 9.0.5 |
| Critical | GHSA-m665-v7pm-7grj | CVE-2026-115905 | zip | 8.1.0 | rust-crate | fixed | 9.0.5 |
| High | CVE-2025-13151 |  | libtasn1-6 | 4.19.0-2+deb12u1 | deb | wont-fix |  |
| High | CVE-2025-6020 |  | libpam-modules | 1.5.2-6+deb12u2 | deb | fixed | 1.5.2-6+deb12u3 |
| High | CVE-2025-6020 |  | libpam-modules-bin | 1.5.2-6+deb12u2 | deb | fixed | 1.5.2-6+deb12u3 |
| High | CVE-2025-6020 |  | libpam-runtime | 1.5.2-6+deb12u2 | deb | fixed | 1.5.2-6+deb12u3 |
| High | CVE-2025-6020 |  | libpam0g | 1.5.2-6+deb12u2 | deb | fixed | 1.5.2-6+deb12u3 |
| High | CVE-2025-69720 |  | libncursesw6 | 6.4-4 | deb | wont-fix |  |
| High | CVE-2025-69720 |  | libtinfo6 | 6.4-4 | deb | wont-fix |  |
| High | CVE-2025-69720 |  | ncurses-base | 6.4-4 | deb | wont-fix |  |
| High | CVE-2025-69720 |  | ncurses-bin | 6.4-4 | deb | wont-fix |  |
| High | CVE-2026-102010 |  | gcc-12-base | 12.2.0-14+deb12u1 | deb | wont-fix |  |
| High | CVE-2026-102010 |  | libgcc-s1 | 12.2.0-14+deb12u1 | deb | wont-fix |  |
| High | CVE-2026-102010 |  | libstdc++6 | 12.2.0-14+deb12u1 | deb | wont-fix |  |
| High | CVE-2026-107493 |  | libssl3 | 3.0.22-1~deb12u2 | deb | not-fixed |  |
| High | CVE-2026-107493 |  | openssl | 3.0.22-1~deb12u2 | deb | not-fixed |  |
| High | CVE-2026-107496 |  | libssl3 | 3.0.22-1~deb12u2 | deb | not-fixed |  |
| High | CVE-2026-107496 |  | openssl | 3.0.22-1~deb12u2 | deb | not-fixed |  |
| High | CVE-2026-107778 |  | libgssapi-krb5-2 | 1.20.1-2+deb12u5 | deb | wont-fix |  |
| High | CVE-2026-107778 |  | libk5crypto3 | 1.20.1-2+deb12u5 | deb | wont-fix |  |
| High | CVE-2026-107778 |  | libkrb5-3 | 1.20.1-2+deb12u5 | deb | wont-fix |  |
| High | CVE-2026-107778 |  | libkrb5support0 | 1.20.1-2+deb12u5 | deb | wont-fix |  |
| High | CVE-2026-111423 |  | libgssapi-krb5-2 | 1.20.1-2+deb12u5 | deb | not-fixed |  |
| High | CVE-2026-111423 |  | libk5crypto3 | 1.20.1-2+deb12u5 | deb | not-fixed |  |
| High | CVE-2026-111423 |  | libkrb5-3 | 1.20.1-2+deb12u5 | deb | not-fixed |  |
| High | CVE-2026-111423 |  | libkrb5support0 | 1.20.1-2+deb12u5 | deb | not-fixed |  |
| High | CVE-2026-112314 |  | libgssapi-krb5-2 | 1.20.1-2+deb12u5 | deb | not-fixed |  |
| High | CVE-2026-112314 |  | libk5crypto3 | 1.20.1-2+deb12u5 | deb | not-fixed |  |
| High | CVE-2026-112314 |  | libkrb5-3 | 1.20.1-2+deb12u5 | deb | not-fixed |  |
| High | CVE-2026-112314 |  | libkrb5support0 | 1.20.1-2+deb12u5 | deb | not-fixed |  |
| High | CVE-2026-112320 |  | libgssapi-krb5-2 | 1.20.1-2+deb12u5 | deb | not-fixed |  |
| High | CVE-2026-112320 |  | libk5crypto3 | 1.20.1-2+deb12u5 | deb | not-fixed |  |
| High | CVE-2026-112320 |  | libkrb5-3 | 1.20.1-2+deb12u5 | deb | not-fixed |  |
| High | CVE-2026-112320 |  | libkrb5support0 | 1.20.1-2+deb12u5 | deb | not-fixed |  |
| High | CVE-2026-112321 |  | libgssapi-krb5-2 | 1.20.1-2+deb12u5 | deb | not-fixed |  |
| High | CVE-2026-112321 |  | libk5crypto3 | 1.20.1-2+deb12u5 | deb | not-fixed |  |
| High | CVE-2026-112321 |  | libkrb5-3 | 1.20.1-2+deb12u5 | deb | not-fixed |  |
| High | CVE-2026-112321 |  | libkrb5support0 | 1.20.1-2+deb12u5 | deb | not-fixed |  |
| High | CVE-2026-112322 |  | libgssapi-krb5-2 | 1.20.1-2+deb12u5 | deb | not-fixed |  |
| High | CVE-2026-112322 |  | libk5crypto3 | 1.20.1-2+deb12u5 | deb | not-fixed |  |
| High | CVE-2026-112322 |  | libkrb5-3 | 1.20.1-2+deb12u5 | deb | not-fixed |  |
| High | CVE-2026-112322 |  | libkrb5support0 | 1.20.1-2+deb12u5 | deb | not-fixed |  |
| High | CVE-2026-112323 |  | libgssapi-krb5-2 | 1.20.1-2+deb12u5 | deb | not-fixed |  |
| High | CVE-2026-112323 |  | libk5crypto3 | 1.20.1-2+deb12u5 | deb | not-fixed |  |
| High | CVE-2026-112323 |  | libkrb5-3 | 1.20.1-2+deb12u5 | deb | not-fixed |  |
| High | CVE-2026-112323 |  | libkrb5support0 | 1.20.1-2+deb12u5 | deb | not-fixed |  |
| High | CVE-2026-11824 |  | libsqlite3-0 | 3.40.1-2+deb12u2 | deb | wont-fix |  |
| High | CVE-2026-119079 |  | libgssapi-krb5-2 | 1.20.1-2+deb12u5 | deb | not-fixed |  |
| High | CVE-2026-119079 |  | libk5crypto3 | 1.20.1-2+deb12u5 | deb | not-fixed |  |
| High | CVE-2026-119079 |  | libkrb5-3 | 1.20.1-2+deb12u5 | deb | not-fixed |  |
| High | CVE-2026-119079 |  | libkrb5support0 | 1.20.1-2+deb12u5 | deb | not-fixed |  |
| High | CVE-2026-119373 |  | libsqlite3-0 | 3.40.1-2+deb12u2 | deb | not-fixed |  |
| High | CVE-2026-119379 |  | libsqlite3-0 | 3.40.1-2+deb12u2 | deb | not-fixed |  |
| High | CVE-2026-119586 |  | libsqlite3-0 | 3.40.1-2+deb12u2 | deb | not-fixed |  |
| High | CVE-2026-120664 |  | libssl3 | 3.0.22-1~deb12u2 | deb | not-fixed |  |
| High | CVE-2026-120664 |  | openssl | 3.0.22-1~deb12u2 | deb | not-fixed |  |
| High | CVE-2026-136270 |  | libc-bin | 2.36-9+deb12u14 | deb | fixed | 2.36-9+deb12u15 |
| High | CVE-2026-136270 |  | libc6 | 2.36-9+deb12u14 | deb | fixed | 2.36-9+deb12u15 |
| High | CVE-2026-137717 |  | libgssapi-krb5-2 | 1.20.1-2+deb12u5 | deb | not-fixed |  |
| High | CVE-2026-137717 |  | libk5crypto3 | 1.20.1-2+deb12u5 | deb | not-fixed |  |
| High | CVE-2026-137717 |  | libkrb5-3 | 1.20.1-2+deb12u5 | deb | not-fixed |  |
| High | CVE-2026-137717 |  | libkrb5support0 | 1.20.1-2+deb12u5 | deb | not-fixed |  |
| High | CVE-2026-144713 |  | libgssapi-krb5-2 | 1.20.1-2+deb12u5 | deb | not-fixed |  |
| High | CVE-2026-144713 |  | libk5crypto3 | 1.20.1-2+deb12u5 | deb | not-fixed |  |
| High | CVE-2026-144713 |  | libkrb5-3 | 1.20.1-2+deb12u5 | deb | not-fixed |  |
| High | CVE-2026-144713 |  | libkrb5support0 | 1.20.1-2+deb12u5 | deb | not-fixed |  |
| High | CVE-2026-144714 |  | libgssapi-krb5-2 | 1.20.1-2+deb12u5 | deb | not-fixed |  |
| High | CVE-2026-144714 |  | libk5crypto3 | 1.20.1-2+deb12u5 | deb | not-fixed |  |
| High | CVE-2026-144714 |  | libkrb5-3 | 1.20.1-2+deb12u5 | deb | not-fixed |  |
| High | CVE-2026-144714 |  | libkrb5support0 | 1.20.1-2+deb12u5 | deb | not-fixed |  |
| High | CVE-2026-146837 |  | libc-bin | 2.36-9+deb12u14 | deb | not-fixed |  |
| High | CVE-2026-146837 |  | libc6 | 2.36-9+deb12u14 | deb | not-fixed |  |
| High | CVE-2026-146838 |  | libc-bin | 2.36-9+deb12u14 | deb | not-fixed |  |
| High | CVE-2026-146838 |  | libc6 | 2.36-9+deb12u14 | deb | not-fixed |  |
| High | CVE-2026-148636 |  | perl-base | 5.36.0-7+deb12u4 | deb | not-fixed |  |
| High | CVE-2026-150246 |  | login | 1:4.13+dfsg1-1+deb12u2 | deb | fixed | 1:4.13.1+dfsg1-0+deb12u1 |
| High | CVE-2026-150246 |  | passwd | 1:4.13+dfsg1-1+deb12u2 | deb | fixed | 1:4.13.1+dfsg1-0+deb12u1 |
| High | CVE-2026-154739 |  | libsqlite3-0 | 3.40.1-2+deb12u2 | deb | not-fixed |  |
| High | CVE-2026-154740 |  | libsqlite3-0 | 3.40.1-2+deb12u2 | deb | not-fixed |  |
| High | CVE-2026-19499 |  | libc-bin | 2.36-9+deb12u14 | deb | wont-fix |  |
| High | CVE-2026-19499 |  | libc6 | 2.36-9+deb12u14 | deb | wont-fix |  |
| High | CVE-2026-41992 |  | gzip | 1.12-1 | deb | wont-fix |  |
| High | CVE-2026-53613 |  | bsdutils | 1:2.38.1-5+deb12u3 | deb | fixed | 2.38.1-5+deb12u4 |
| High | CVE-2026-53613 |  | libblkid1 | 2.38.1-5+deb12u3 | deb | fixed | 2.38.1-5+deb12u4 |
| High | CVE-2026-53613 |  | libmount1 | 2.38.1-5+deb12u3 | deb | fixed | 2.38.1-5+deb12u4 |
| High | CVE-2026-53613 |  | libsmartcols1 | 2.38.1-5+deb12u3 | deb | fixed | 2.38.1-5+deb12u4 |
| High | CVE-2026-53613 |  | libuuid1 | 2.38.1-5+deb12u3 | deb | fixed | 2.38.1-5+deb12u4 |
| High | CVE-2026-53613 |  | mount | 2.38.1-5+deb12u3 | deb | fixed | 2.38.1-5+deb12u4 |
| High | CVE-2026-53613 |  | util-linux | 2.38.1-5+deb12u3 | deb | fixed | 2.38.1-5+deb12u4 |
| High | CVE-2026-53613 |  | util-linux-extra | 2.38.1-5+deb12u3 | deb | fixed | 2.38.1-5+deb12u4 |
| High | CVE-2026-53615 |  | bsdutils | 1:2.38.1-5+deb12u3 | deb | fixed | 2.38.1-5+deb12u4 |
| High | CVE-2026-53615 |  | libblkid1 | 2.38.1-5+deb12u3 | deb | fixed | 2.38.1-5+deb12u4 |
| High | CVE-2026-53615 |  | libmount1 | 2.38.1-5+deb12u3 | deb | fixed | 2.38.1-5+deb12u4 |
| High | CVE-2026-53615 |  | libsmartcols1 | 2.38.1-5+deb12u3 | deb | fixed | 2.38.1-5+deb12u4 |
| High | CVE-2026-53615 |  | libuuid1 | 2.38.1-5+deb12u3 | deb | fixed | 2.38.1-5+deb12u4 |
| High | CVE-2026-53615 |  | mount | 2.38.1-5+deb12u3 | deb | fixed | 2.38.1-5+deb12u4 |
| High | CVE-2026-53615 |  | util-linux | 2.38.1-5+deb12u3 | deb | fixed | 2.38.1-5+deb12u4 |
| High | CVE-2026-53615 |  | util-linux-extra | 2.38.1-5+deb12u3 | deb | fixed | 2.38.1-5+deb12u4 |
| High | CVE-2026-5435 |  | libc-bin | 2.36-9+deb12u14 | deb | wont-fix |  |
| High | CVE-2026-5435 |  | libc6 | 2.36-9+deb12u14 | deb | wont-fix |  |
| High | CVE-2026-54369 |  | libacl1 | 2.3.1-3 | deb | wont-fix |  |
| High | CVE-2026-54370 |  | libacl1 | 2.3.1-3 | deb | wont-fix |  |
| High | CVE-2026-5928 |  | libc-bin | 2.36-9+deb12u14 | deb | wont-fix |  |
| High | CVE-2026-5928 |  | libc6 | 2.36-9+deb12u14 | deb | wont-fix |  |
| High | CVE-2026-82560 |  | perl-base | 5.36.0-7+deb12u4 | deb | wont-fix |  |
| High | CVE-2026-84243 |  | libc-bin | 2.36-9+deb12u14 | deb | not-fixed |  |
| High | CVE-2026-84243 |  | libc6 | 2.36-9+deb12u14 | deb | not-fixed |  |
| High | CVE-2026-84786 |  | libssl3 | 3.0.22-1~deb12u2 | deb | not-fixed |  |
| High | CVE-2026-84786 |  | openssl | 3.0.22-1~deb12u2 | deb | not-fixed |  |
| High | CVE-2026-85091 |  | zlib1g | 1:1.2.13.dfsg-1 | deb | fixed | 1:1.2.13.dfsg-1+deb12u1 |
| High | CVE-2026-9538 |  | perl-base | 5.36.0-7+deb12u4 | deb | wont-fix |  |
| High | CVE-2026-95619 |  | gcc-12-base | 12.2.0-14+deb12u1 | deb | wont-fix |  |
| High | CVE-2026-95619 |  | libgcc-s1 | 12.2.0-14+deb12u1 | deb | wont-fix |  |
| High | CVE-2026-95619 |  | libstdc++6 | 12.2.0-14+deb12u1 | deb | wont-fix |  |
| High | GHSA-4w2j-m93h-cj5j |  | quinn-proto | 0.11.14 | rust-crate | fixed | 0.11.15 |
| High | GHSA-4w2j-m93h-cj5j |  | quinn-proto | 0.11.14 | rust-crate | fixed | 0.11.15 |
| High | GHSA-9hj8-73fh-9963 | CVE-2026-115907 | zip | 8.1.0 | rust-crate | fixed | 9.0.0 |
| High | GHSA-9hj8-73fh-9963 | CVE-2026-115907 | zip | 8.1.0 | rust-crate | fixed | 9.0.0 |
| High | GHSA-hjqx-j4rw-g7xv | CVE-2026-115908 | zip | 8.1.0 | rust-crate | fixed | 9.0.0 |
| High | GHSA-hjqx-j4rw-g7xv | CVE-2026-115908 | zip | 8.1.0 | rust-crate | fixed | 9.0.0 |
| High | GHSA-q7v9-x93c-xqv3 | CVE-2026-115909 | zip | 8.1.0 | rust-crate | fixed | 9.0.0 |
| High | GHSA-q7v9-x93c-xqv3 | CVE-2026-115909 | zip | 8.1.0 | rust-crate | fixed | 9.0.0 |
