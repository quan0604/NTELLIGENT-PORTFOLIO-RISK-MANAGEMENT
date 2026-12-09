"""W12 · ứng dụng giả lập để tái hiện `Child process [N] died` của uvicorn khi worker bận tính toán.

Không dùng trong image và không nằm trong đường chạy của backend. Chạy riêng bằng uvicorn, ví dụ:

  uvicorn w12_healthcheck_repro_app:app --app-dir deploy/qa --workers 2 [--timeout-worker-healthcheck 60]

- GET /hog?seconds=N   vòng lặp Python thuần (Decimal) trong threadpool: nhả GIL đều, worker không bị giết.
- GET /chog?n=N        sum(range(n)) chạy hoàn toàn trong C, giữ GIL tới khi xong (~15 s/1e9 phép cộng).
                       Thread trả ping của uvicorn không chạy được trong lúc đó, nên supervisor coi worker treo.

Bản ghi đo: docs/tv2/qa/dot7-worker-healthcheck.md.
"""

import time
from decimal import Decimal

from fastapi import FastAPI

app = FastAPI()


@app.get("/hog")
def hog(seconds: float = 20.0) -> dict:
    end = time.monotonic() + seconds
    x = Decimal(1)
    while time.monotonic() < end:
        x = (x * Decimal("1.0000001")) % Decimal(1000)
    return {"ok": True}


@app.get("/chog")
def chog(n: int = 330_000_000) -> dict:
    return {"s": sum(range(n)) % 7}
