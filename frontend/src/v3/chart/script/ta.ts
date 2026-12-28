/**
 * Các chỉ báo `ta.*` thuần cho tập con Pine v5 của IPRM: null-safe (kế thừa mặc định
 * vùng warm-up hoặc khoảng trống giữa chuỗi), độ phức tạp tuyến tính theo số nến.
 * Mọi giá trị đầu ra hoặc là `null` hoặc số hữu hạn — không bao giờ `NaN`/`Infinity`.
 */

import { ema, sma } from "../indicators";

export type Series = readonly (number | null)[];

function finiteOrNull(value: number): number | null {
  return Number.isFinite(value) ? value : null;
}

/**
 * RSI làm mượt Wilder hỗ trợ chuỗi có `null` ở đầu (warm-up) hoặc khoảng trống ở giữa.
 * Khi gặp `null` / non-finite, bộ làm mượt đặt lại và chỉ phát giá trị mới sau khi có đủ
 * `n` biến động liên tiếp hợp lệ (`n + 1` giá trị hợp lệ liên tiếp), giữ nguyên chỉ số thời gian.
 */
export function rsiNullable(values: Series, n = 14): (number | null)[] {
  const out = new Array<number | null>(values.length).fill(null);
  if (n <= 0 || values.length <= n) return out;

  let hasPrev = false;
  let prevVal = 0;
  let diffCount = 0;
  let gain = 0;
  let loss = 0;

  for (let i = 0; i < values.length; i += 1) {
    const val = values[i];
    if (val === null || val === undefined || !Number.isFinite(val)) {
      hasPrev = false;
      diffCount = 0;
      gain = 0;
      loss = 0;
      continue;
    }
    if (!hasPrev) {
      hasPrev = true;
      prevVal = val;
      continue;
    }
    const ch = val - prevVal;
    prevVal = val;
    const up = Math.max(ch, 0);
    const dn = Math.max(-ch, 0);
    diffCount += 1;
    if (diffCount < n) {
      gain += up;
      loss += dn;
    } else if (diffCount === n) {
      gain = (gain + up) / n;
      loss = (loss + dn) / n;
      out[i] = loss === 0 ? (gain > 0 ? 100 : 50) : 100 - 100 / (1 + gain / loss);
    } else {
      gain = (gain * (n - 1) + up) / n;
      loss = (loss * (n - 1) + dn) / n;
      out[i] = loss === 0 ? (gain > 0 ? 100 : 50) : 100 - 100 / (1 + gain / loss);
    }
  }
  return out;
}

export interface MacdSeries {
  macd: (number | null)[];
  signal: (number | null)[];
  histogram: (number | null)[];
}

/** MACD: đường nhanh − chậm (EMA), tín hiệu là EMA của đường MACD, histogram là hiệu hai đường. */
export function macdSeries(src: Series, fastLen: number, slowLen: number, signalLen: number): MacdSeries {
  const fast = ema(src, fastLen);
  const slow = ema(src, slowLen);
  const macd = src.map((_, i) => {
    const f = fast[i];
    const s = slow[i];
    return f === null || f === undefined || s === null || s === undefined ? null : finiteOrNull(f - s);
  });
  const signal = ema(macd, signalLen);
  const histogram = macd.map((v, i) => {
    const sig = signal[i];
    return v === null || v === undefined || sig === null || sig === undefined ? null : finiteOrNull(v - sig);
  });
  return { macd, signal, histogram };
}

export interface BbSeries {
  mid: (number | null)[];
  upper: (number | null)[];
  lower: (number | null)[];
}

/** Bollinger Bands: đường giữa SMA, biên là mid ± hệ số × độ lệch chuẩn dân số (population) trong cửa sổ. */
export function bbSeries(src: Series, len: number, mult: number): BbSeries {
  const mid = sma(src, len);
  const upper = new Array<number | null>(src.length).fill(null);
  const lower = new Array<number | null>(src.length).fill(null);
  if (len > 0) {
    let sum = 0;
    let sumSq = 0;
    let count = 0;
    const win: number[] = [];
    for (let i = 0; i < src.length; i += 1) {
      const val = src[i];
      if (val === null || val === undefined || !Number.isFinite(val)) {
        sum = 0;
        sumSq = 0;
        count = 0;
        win.length = 0;
        continue;
      }
      win.push(val);
      sum += val;
      sumSq += val * val;
      count += 1;
      if (count > len) {
        const old = win.shift()!;
        sum -= old;
        sumSq -= old * old;
        count -= 1;
      }
      if (count === len) {
        const mean = sum / len;
        const variance = Math.max(0, sumSq / len - mean * mean);
        const sd = Math.sqrt(variance);
        upper[i] = finiteOrNull(mean + mult * sd);
        lower[i] = finiteOrNull(mean - mult * sd);
      }
    }
  }
  return { mid, upper, lower };
}

/**
 * ATR Wilder: TR[i] = max(high−low, |high−close[i−1]|, |low−close[i−1]|);
 * giá trị đầu là trung bình `len` TR liên tiếp đầu tiên, sau đó làm mượt Wilder.
 * Khoảng trống (null) đặt lại toàn bộ trạng thái như RSI.
 */
export function atrSeries(highs: Series, lows: Series, closes: Series, len: number): (number | null)[] {
  const n = Math.min(highs.length, lows.length, closes.length);
  const out = new Array<number | null>(n).fill(null);
  if (len <= 0 || n <= len) return out;

  let prevClose: number | null = null;
  let trSum = 0;
  let trCount = 0;
  let prevAtr: number | null = null;

  for (let i = 0; i < n; i += 1) {
    const h = highs[i];
    const l = lows[i];
    const c = closes[i];
    if (
      h === null || h === undefined || l === null || l === undefined ||
      c === null || c === undefined || !Number.isFinite(h) || !Number.isFinite(l) || !Number.isFinite(c)
    ) {
      prevClose = null;
      trSum = 0;
      trCount = 0;
      prevAtr = null;
      continue;
    }
    if (prevClose !== null) {
      const tr = Math.max(h - l, Math.abs(h - prevClose), Math.abs(l - prevClose));
      if (prevAtr === null) {
        trSum += tr;
        trCount += 1;
        if (trCount === len) {
          prevAtr = trSum / len;
          out[i] = finiteOrNull(prevAtr);
        }
      } else {
        prevAtr = (prevAtr * (len - 1) + tr) / len;
        out[i] = finiteOrNull(prevAtr);
      }
    }
    prevClose = c;
  }
  return out;
}

function rollingExtremum(src: Series, len: number, mode: "max" | "min"): (number | null)[] {
  const out = new Array<number | null>(src.length).fill(null);
  if (len <= 0 || src.length < len) return out;

  // Deque đơn điệu lưu chỉ số ứng viên; mỗi phần tử vào/ra deque đúng một lần -> O(N).
  const deque: number[] = [];
  let head = 0;
  let validCount = 0;

  for (let i = 0; i < src.length; i += 1) {
    const val = src[i];
    if (val === null || val === undefined || !Number.isFinite(val)) {
      deque.length = 0;
      head = 0;
      validCount = 0;
      continue;
    }
    validCount += 1;
    while (deque.length > head) {
      const tailIdx = deque[deque.length - 1];
      const tailVal = src[tailIdx] as number;
      if (mode === "max" ? tailVal <= val : tailVal >= val) deque.pop();
      else break;
    }
    deque.push(i);
    while (deque[head] <= i - len) head += 1;
    if (validCount >= len) {
      out[i] = finiteOrNull(src[deque[head]] as number);
    }
    if (head > 1024 && head * 2 > deque.length) {
      deque.splice(0, head);
      head = 0;
    }
  }
  return out;
}

export function highestSeries(src: Series, len: number): (number | null)[] {
  return rollingExtremum(src, len, "max");
}

export function lowestSeries(src: Series, len: number): (number | null)[] {
  return rollingExtremum(src, len, "min");
}

/** Stochastic %K: 100 × (close − lowest(low)) / (highest(high) − lowest(low)); mẫu số 0 -> null. */
export function stochSeries(closes: Series, highs: Series, lows: Series, len: number): (number | null)[] {
  const n = Math.min(closes.length, highs.length, lows.length);
  const out = new Array<number | null>(n).fill(null);
  const hh = highestSeries(highs.slice(0, n), len);
  const ll = lowestSeries(lows.slice(0, n), len);
  for (let i = 0; i < n; i += 1) {
    const c = closes[i];
    const hi = hh[i];
    const lo = ll[i];
    if (
      c === null || c === undefined || hi === null || hi === undefined ||
      lo === null || lo === undefined || !Number.isFinite(c)
    ) {
      continue;
    }
    const denom = hi - lo;
    out[i] = denom === 0 ? null : finiteOrNull(((c - lo) / denom) * 100);
  }
  return out;
}

/**
 * VWAP tích lũy từ đầu chuỗi: Σ(price × volume) / Σ(volume).
 * Bar có giá/volume null đặt lại bộ tích lũy (không dùng dữ liệu trước khoảng trống).
 */
export function vwapSeries(prices: Series, volumes: Series): (number | null)[] {
  const n = Math.min(prices.length, volumes.length);
  const out = new Array<number | null>(n).fill(null);
  let cumPv = 0;
  let cumVol = 0;
  for (let i = 0; i < n; i += 1) {
    const p = prices[i];
    const v = volumes[i];
    if (
      p === null || p === undefined || v === null || v === undefined ||
      !Number.isFinite(p) || !Number.isFinite(v)
    ) {
      cumPv = 0;
      cumVol = 0;
      continue;
    }
    cumPv += p * v;
    cumVol += v;
    out[i] = cumVol === 0 ? null : finiteOrNull(cumPv / cumVol);
  }
  return out;
}


/** Độ lệch chuẩn dân số (population stdev) trong cửa sổ `len` nến, null-safe. */
export function stdevSeries(src: Series, len: number): (number | null)[] {
  const out = new Array<number | null>(src.length).fill(null);
  if (len <= 0) return out;
  let sum = 0;
  let sumSq = 0;
  let count = 0;
  const win: number[] = [];
  for (let i = 0; i < src.length; i += 1) {
    const val = src[i];
    if (val === null || val === undefined || !Number.isFinite(val)) {
      sum = 0;
      sumSq = 0;
      count = 0;
      win.length = 0;
      continue;
    }
    win.push(val);
    sum += val;
    sumSq += val * val;
    count += 1;
    if (count > len) {
      const old = win.shift()!;
      sum -= old;
      sumSq -= old * old;
      count -= 1;
    }
    if (count === len) {
      const mean = sum / len;
      const variance = Math.max(0, sumSq / len - mean * mean);
      out[i] = finiteOrNull(Math.sqrt(variance));
    }
  }
  return out;
}
