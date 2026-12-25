import type { InstrumentTechnicalsInterval } from "../../api/instruments-analysis";
import type { Gauge, Vote } from "../../v2/market/analysis-model";
import type { Bar } from "../chart/engine/scales";

export type LiveIndicatorGroup = "oscillator" | "moving_average";

export interface LiveIndicator {
  key: string;
  label: string;
  group: LiveIndicatorGroup;
  value: string | null;
  vote: Vote | null;
}

export interface LiveTechnicalSummary {
  indicators: LiveIndicator[];
  oscillators: Gauge;
  moving_averages: Gauge;
  overall: Gauge;
  up_volume_share: string | null;
}

const MA_PERIODS = [10, 20, 30, 50, 100, 200] as const;
const OSCILLATOR: LiveIndicatorGroup = "oscillator";
const MOVING_AVERAGE: LiveIndicatorGroup = "moving_average";

function roundHalfUp(value: number, decimals: number): string {
  const factor = 10 ** decimals;
  const sign = value < 0 ? -1 : 1;
  const rounded = (sign * Math.floor(Math.abs(value) * factor + 0.5 + 1e-12)) / factor;
  const normalized = Object.is(rounded, -0) ? 0 : rounded;
  return normalized.toFixed(decimals);
}

function fmt2(value: number | null): string | null {
  return value === null || !Number.isFinite(value) ? null : roundHalfUp(value, 2);
}

function sma(values: readonly number[], n: number): number | null {
  if (values.length < n) return null;
  let sum = 0;
  for (let i = values.length - n; i < values.length; i++) sum += values[i];
  return sum / n;
}

function wma(values: readonly number[], n: number): number | null {
  if (values.length < n) return null;
  const denom = (n * (n + 1)) / 2;
  const start = values.length - n;
  let sum = 0;
  for (let i = 0; i < n; i++) sum += values[start + i] * (i + 1);
  return sum / denom;
}

function wmaSeries(values: readonly number[], n: number): number[] {
  if (values.length < n) return [];
  const denom = (n * (n + 1)) / 2;
  const out = new Array<number>(values.length - n + 1);
  for (let end = n; end <= values.length; end++) {
    const start = end - n;
    let sum = 0;
    for (let i = 0; i < n; i++) sum += values[start + i] * (i + 1);
    out[start] = sum / denom;
  }
  return out;
}

function emaSeries(values: readonly number[], n: number): number[] {
  if (values.length < n) return [];
  const k = 2 / (n + 1);
  let sum = 0;
  for (let i = 0; i < n; i++) sum += values[i];
  const out = new Array<number>(values.length - n + 1);
  out[0] = sum / n;
  for (let i = n; i < values.length; i++) {
    const prev = out[i - n];
    out[i - n + 1] = (values[i] - prev) * k + prev;
  }
  return out;
}

function ema(values: readonly number[], n: number): number | null {
  const series = emaSeries(values, n);
  return series.length > 0 ? series[series.length - 1] : null;
}

function rsiSeries(values: readonly number[], n = 14): number[] {
  if (values.length <= n) return [];
  let gain = 0;
  let loss = 0;
  for (let i = 0; i < n; i++) {
    const change = values[i + 1] - values[i];
    if (change > 0) gain += change;
    else loss -= change;
  }
  gain /= n;
  loss /= n;

  const out: number[] = [
    loss === 0 ? (gain > 0 ? 100 : 50) : 100 - 100 / (1 + gain / loss),
  ];
  for (let i = n + 1; i < values.length; i++) {
    const change = values[i] - values[i - 1];
    gain = (gain * (n - 1) + (change > 0 ? change : 0)) / n;
    loss = (loss * (n - 1) + (change < 0 ? -change : 0)) / n;
    out.push(loss === 0 ? (gain > 0 ? 100 : 50) : 100 - 100 / (1 + gain / loss));
  }
  return out;
}

function macd(values: readonly number[]): [number, number] | null {
  const slow = emaSeries(values, 26);
  if (slow.length === 0) return null;
  const fastAll = emaSeries(values, 12);
  const fastOffset = fastAll.length - slow.length;
  const line = new Array<number>(slow.length);
  for (let i = 0; i < slow.length; i++) {
    line[i] = fastAll[fastOffset + i] - slow[i];
  }
  const signal = ema(line, 9);
  return signal === null ? null : [line[line.length - 1], signal];
}

function momentum(values: readonly number[], n = 10): number | null {
  return values.length > n ? values[values.length - 1] - values[values.length - 1 - n] : null;
}

function stochasticK(bars: readonly Bar[], n = 14): number | null {
  if (bars.length < n) return null;
  const start = bars.length - n;
  let hi = -Infinity;
  let lo = Infinity;
  for (let i = start; i < bars.length; i++) {
    const b = bars[i];
    if (b.h > hi) hi = b.h;
    if (b.l < lo) lo = b.l;
  }
  if (hi === lo) return 50;
  return ((bars[bars.length - 1].c - lo) / (hi - lo)) * 100;
}

function cci(bars: readonly Bar[], n = 20): number | null {
  if (bars.length < n) return null;
  const start = bars.length - n;
  const tps = new Array<number>(n);
  let sum = 0;
  for (let i = 0; i < n; i++) {
    const b = bars[start + i];
    const tp = (b.h + b.l + b.c) / 3;
    tps[i] = tp;
    sum += tp;
  }
  const mean = sum / n;
  let devSum = 0;
  for (let i = 0; i < n; i++) devSum += Math.abs(tps[i] - mean);
  const meanDev = devSum / n;
  if (meanDev === 0) return null;
  return (tps[n - 1] - mean) / (0.015 * meanDev);
}

function williamsR(bars: readonly Bar[], n = 14): number | null {
  if (bars.length < n) return null;
  const start = bars.length - n;
  let hi = -Infinity;
  let lo = Infinity;
  for (let i = start; i < bars.length; i++) {
    const b = bars[i];
    if (b.h > hi) hi = b.h;
    if (b.l < lo) lo = b.l;
  }
  if (hi === lo) return -50;
  return ((hi - bars[bars.length - 1].c) / (hi - lo)) * -100;
}

function awesomeOscillator(bars: readonly Bar[]): number | null {
  if (bars.length < 34) return null;
  let sum5 = 0;
  for (let i = bars.length - 5; i < bars.length; i++) sum5 += (bars[i].h + bars[i].l) / 2;
  let sum34 = 0;
  for (let i = bars.length - 34; i < bars.length; i++) sum34 += (bars[i].h + bars[i].l) / 2;
  return sum5 / 5 - sum34 / 34;
}

function stochRsi(rsis: readonly number[], stochN = 14, smoothK = 3): number | null {
  if (rsis.length < stochN + smoothK - 1) return null;
  const rawSeries: number[] = [];
  for (let end = stochN; end <= rsis.length; end++) {
    let lo = Infinity;
    let hi = -Infinity;
    for (let i = end - stochN; i < end; i++) {
      const v = rsis[i];
      if (v < lo) lo = v;
      if (v > hi) hi = v;
    }
    rawSeries.push(hi === lo ? 50 : ((rsis[end - 1] - lo) / (hi - lo)) * 100);
  }
  return sma(rawSeries, smoothK);
}

function bullBearPower(bars: readonly Bar[], closes: readonly number[], n = 13): number | null {
  if (bars.length < n) return null;
  const emaVal = ema(closes, n);
  if (emaVal === null) return null;
  const last = bars[bars.length - 1];
  return last.h - emaVal + (last.l - emaVal);
}

function adxDi(bars: readonly Bar[], n = 14): [number, number, number] | null {
  if (bars.length < 2 * n) return null;
  const steps = bars.length - 1;
  const trs = new Array<number>(steps);
  const pdms = new Array<number>(steps);
  const mdms = new Array<number>(steps);

  for (let i = 0; i < steps; i++) {
    const prev = bars[i];
    const curr = bars[i + 1];
    const upMove = curr.h - prev.h;
    const downMove = prev.l - curr.l;
    pdms[i] = upMove > downMove && upMove > 0 ? upMove : 0;
    mdms[i] = downMove > upMove && downMove > 0 ? downMove : 0;
    trs[i] = Math.max(curr.h - curr.l, Math.abs(curr.h - prev.c), Math.abs(curr.l - prev.c));
  }

  let trS = 0;
  let pdmS = 0;
  let mdmS = 0;
  for (let i = 0; i < n; i++) {
    trS += trs[i];
    pdmS += pdms[i];
    mdmS += mdms[i];
  }

  const diDx = (trVal: number, pdmVal: number, mdmVal: number): [number, number, number] => {
    if (trVal === 0) return [0, 0, 0];
    const pdi = (100 * pdmVal) / trVal;
    const mdi = (100 * mdmVal) / trVal;
    const sum = pdi + mdi;
    const dx = sum === 0 ? 0 : (100 * Math.abs(pdi - mdi)) / sum;
    return [dx, pdi, mdi];
  };

  let [dx, lastPdi, lastMdi] = diDx(trS, pdmS, mdmS);
  const dxList: number[] = [dx];
  for (let i = n; i < steps; i++) {
    trS = trS - trS / n + trs[i];
    pdmS = pdmS - pdmS / n + pdms[i];
    mdmS = mdmS - mdmS / n + mdms[i];
    [dx, lastPdi, lastMdi] = diDx(trS, pdmS, mdmS);
    dxList.push(dx);
  }

  if (dxList.length < n) return null;
  let adx = 0;
  for (let i = 0; i < n; i++) adx += dxList[i];
  adx /= n;
  for (let i = n; i < dxList.length; i++) {
    adx = (adx * (n - 1) + dxList[i]) / n;
  }
  return [adx, lastPdi, lastMdi];
}

function vwma(bars: readonly Bar[], n = 20): number | null {
  if (bars.length < n) return null;
  const start = bars.length - n;
  let totalVol = 0;
  let pv = 0;
  for (let i = start; i < bars.length; i++) {
    const b = bars[i];
    const vol = Number.isFinite(b.v) ? b.v : 0;
    totalVol += vol;
    pv += b.c * vol;
  }
  if (totalVol === 0) return null;
  return pv / totalVol;
}

function hma(values: readonly number[], n = 9): number | null {
  const halfN = Math.max(1, Math.floor(n / 2));
  const sqrtN = Math.max(1, Math.floor(Math.sqrt(n)));
  const wmaFull = wmaSeries(values, n);
  if (wmaFull.length < sqrtN) return null;
  const wmaHalfAll = wmaSeries(values, halfN);
  const halfOffset = wmaHalfAll.length - wmaFull.length;
  const diff = new Array<number>(wmaFull.length);
  for (let i = 0; i < wmaFull.length; i++) {
    diff[i] = 2 * wmaHalfAll[halfOffset + i] - wmaFull[i];
  }
  return wma(diff, sqrtN);
}

function labelFor(up: number, neutral: number, down: number): string | null {
  const total = up + neutral + down;
  if (total < 3) return null;
  const score = (up - down) / total;
  if (score < -0.5) return "Giảm mạnh";
  if (score < -0.1) return "Nghiêng giảm";
  if (score <= 0.1) return "Trung tính";
  if (score <= 0.5) return "Nghiêng tăng";
  return "Tăng mạnh";
}

function compare(left: number, right: number): Vote {
  return left > right ? "up" : left < right ? "down" : "neutral";
}

function bandVote(value: number): Vote {
  return value >= 55 ? "up" : value <= 45 ? "down" : "neutral";
}

function cciVote(value: number): Vote {
  return value >= 50 ? "up" : value <= -50 ? "down" : "neutral";
}

function willrVote(value: number): Vote {
  return value >= -40 ? "up" : value <= -60 ? "down" : "neutral";
}

function adxVote(adx: number, plusDi: number, minusDi: number): Vote {
  if (adx < 20) return "neutral";
  return compare(plusDi, minusDi);
}

function buildGauge(items: readonly LiveIndicator[]): Gauge {
  let up = 0;
  let neutral = 0;
  let down = 0;
  for (let i = 0; i < items.length; i++) {
    const v = items[i].vote;
    if (v === "up") up++;
    else if (v === "neutral") neutral++;
    else if (v === "down") down++;
  }
  return { up, neutral, down, label: labelFor(up, neutral, down) };
}

function upVolumeShare(bars: readonly Bar[]): string | null {
  const start = Math.max(0, bars.length - 20);
  let total = 0;
  let up = 0;
  for (let i = start; i < bars.length; i++) {
    const b = bars[i];
    const vol = Number.isFinite(b.v) ? b.v : 0;
    total += vol;
    if (b.c > b.o) up += vol;
  }
  if (total === 0) return null;
  return roundHalfUp((up / total) * 100, 1);
}

export function mergeLiveQuoteIntoBars(bars: readonly Bar[], livePrice: number | null): Bar[] {
  if (bars.length === 0 || livePrice === null || !Number.isFinite(livePrice)) {
    return bars.slice();
  }
  const next = bars.slice();
  const last = bars[bars.length - 1];
  next[next.length - 1] = {
    t: last.t,
    o: last.o,
    h: Math.max(last.h, livePrice),
    l: Math.min(last.l, livePrice),
    c: livePrice,
    v: last.v,
  };
  return next;
}

export function mapChartIntervalToTechInterval(interval: string): InstrumentTechnicalsInterval {
  switch (interval) {
    case "1m":
      return "1m";
    case "5m":
      return "5m";
    case "15m":
      return "15m";
    case "1h":
    case "hour":
      return "hour";
    case "4h":
    case "4hour":
      return "4hour";
    case "week":
    case "1w":
      return "week";
    case "month":
    case "1M":
      return "month";
    case "1d":
    case "day":
    default:
      return "day";
  }
}

export function computeTechnicalSummary(bars: readonly Bar[]): LiveTechnicalSummary {
  const closes = bars.map((b) => b.c);
  const lastClose = closes.length > 0 ? closes[closes.length - 1] : 0;
  const rsis = rsiSeries(closes, 14);
  const strength = rsis.length > 0 ? rsis[rsis.length - 1] : null;
  const stoch = stochasticK(bars, 14);
  const cciVal = cci(bars, 20);
  const willrVal = williamsR(bars, 14);
  const aoVal = awesomeOscillator(bars);
  const change = momentum(closes, 10);
  const pair = macd(closes);
  const srsiVal = stochRsi(rsis, 14, 3);
  const bbpVal = bullBearPower(bars, closes, 13);
  const adxTuple = adxDi(bars, 14);

  const oscItems: LiveIndicator[] = [
    { key: "rsi14", label: "RSI (14)", group: OSCILLATOR, value: fmt2(strength), vote: strength === null ? null : bandVote(strength) },
    { key: "stoch14", label: "Stochastic %K (14)", group: OSCILLATOR, value: fmt2(stoch), vote: stoch === null ? null : bandVote(stoch) },
    { key: "cci20", label: "CCI (20)", group: OSCILLATOR, value: fmt2(cciVal), vote: cciVal === null ? null : cciVote(cciVal) },
    { key: "willr14", label: "Williams %R (14)", group: OSCILLATOR, value: fmt2(willrVal), vote: willrVal === null ? null : willrVote(willrVal) },
    { key: "ao", label: "Awesome Oscillator", group: OSCILLATOR, value: fmt2(aoVal), vote: aoVal === null ? null : compare(aoVal, 0) },
    { key: "momentum10", label: "Momentum (10)", group: OSCILLATOR, value: fmt2(change), vote: change === null ? null : compare(change, 0) },
    { key: "macd", label: "MACD (12, 26, 9)", group: OSCILLATOR, value: fmt2(pair ? pair[0] : null), vote: pair ? compare(pair[0], pair[1]) : null },
    { key: "stoch_rsi", label: "Stochastic RSI (14, 14, 3)", group: OSCILLATOR, value: fmt2(srsiVal), vote: srsiVal === null ? null : bandVote(srsiVal) },
    { key: "bbp13", label: "Bull Bear Power (13)", group: OSCILLATOR, value: fmt2(bbpVal), vote: bbpVal === null ? null : compare(bbpVal, 0) },
    { key: "adx14", label: "ADX (14)", group: OSCILLATOR, value: fmt2(adxTuple ? adxTuple[0] : null), vote: adxTuple ? adxVote(adxTuple[0], adxTuple[1], adxTuple[2]) : null },
  ];

  const maItems: LiveIndicator[] = [];
  for (const n of MA_PERIODS) {
    const sVal = sma(closes, n);
    maItems.push({
      key: `sma${n}`,
      label: `SMA ${n}`,
      group: MOVING_AVERAGE,
      value: fmt2(sVal),
      vote: sVal === null ? null : compare(lastClose, sVal),
    });
    const eVal = ema(closes, n);
    maItems.push({
      key: `ema${n}`,
      label: `EMA ${n}`,
      group: MOVING_AVERAGE,
      value: fmt2(eVal),
      vote: eVal === null ? null : compare(lastClose, eVal),
    });
  }
  const vwmaVal = vwma(bars, 20);
  maItems.push({
    key: "vwma20",
    label: "VWMA (20)",
    group: MOVING_AVERAGE,
    value: fmt2(vwmaVal),
    vote: vwmaVal === null ? null : compare(lastClose, vwmaVal),
  });
  const hmaVal = hma(closes, 9);
  maItems.push({
    key: "hma9",
    label: "Hull MA (9)",
    group: MOVING_AVERAGE,
    value: fmt2(hmaVal),
    vote: hmaVal === null ? null : compare(lastClose, hmaVal),
  });

  const indicators = [...oscItems, ...maItems];
  return {
    indicators,
    oscillators: buildGauge(oscItems),
    moving_averages: buildGauge(maItems),
    overall: buildGauge(indicators),
    up_volume_share: upVolumeShare(bars),
  };
}
