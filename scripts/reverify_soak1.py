"""AWS 1차 침지(2026-11-21~22) 원본 재검증 스크립트.

사용법: python reverify_soak1.py <묶음을 푼 폴더>
  폴더 안에 aegis-fds/data/onchain/usdt_2026112{1,2}.jsonl(+.meta.jsonl), soak_stats.csv, collector.log 가 있어야 한다.
표준 라이브러리만 사용한다.
"""
import csv, json, re, statistics, sys
from collections import Counter, defaultdict
from datetime import datetime
from decimal import Decimal

base = sys.argv[1]
onchain = f"{base}/aegis-fds/data/onchain"
ts = lambda s: datetime.strptime(s, "%Y-%m-%dT%H:%M:%SZ")

# 1. 거래 원본
rows = dup = removed = bad = zero = 0
keys, pos, lag = set(), [], []
ge001 = ge001_unique = 0
total = Decimal(0)
bt = [None, None]; per_file = {}
senders, receivers, blocks = set(), set(), set()
for f in ("usdt_20261121.jsonl", "usdt_20261122.jsonl"):
    n = 0
    for line in open(f"{onchain}/{f}", encoding="utf-8"):
        try:
            r = json.loads(line)
        except ValueError:
            bad += 1; continue
        n += 1; rows += 1
        k = (r["tx_hash"], r["log_index"]); is_new = k not in keys
        if is_new: keys.add(k)
        else: dup += 1
        removed += bool(r.get("removed"))
        a = Decimal(r["amount_raw"]) / (Decimal(10) ** int(r["decimals"]))
        if a == 0: zero += 1
        else: pos.append(a); total += a
        if a >= Decimal("0.01"):
            ge001 += 1; ge001_unique += is_new
        b = ts(r["block_time"]); lag.append((ts(r["collected_at"]) - b).total_seconds())
        bt[0] = b if bt[0] is None or b < bt[0] else bt[0]
        bt[1] = b if bt[1] is None or b > bt[1] else bt[1]
        senders.add(r["from"]); receivers.add(r["to"]); blocks.add(r["block"])
    per_file[f] = n
pos.sort(); lag.sort()
def interp(xs, p):
    i = (len(xs) - 1) * p; lo = int(i); hi = min(lo + 1, len(xs) - 1)
    return xs[lo] + (xs[hi] - xs[lo]) * Decimal(str(i - lo))
span = (bt[1] - bt[0]).total_seconds()
print("== 거래 원본")
print("파일별 행", per_file)
print(f"행 {rows:,} / 고유 (tx_hash, log_index) {len(keys):,} / 중복 행 {dup} / removed {removed} / 파싱 오류 {bad}")
print(f"블록 시각 {bt[0]}Z ~ {bt[1]}Z, {span:.0f}초, 평균 {rows/span:.4f}건/초, 블록 {len(blocks):,}개")
print(f"금액 0 {zero:,} / 양수 {len(pos):,} / 합계 {total} USDT / 양수 평균 {total/len(pos):.6f}")
print("양수 분위수(선형 보간)", {p: str(interp(pos, p)) for p in (0.25, 0.5, 0.75, 0.9, 0.95, 0.99)})
print(f"양수 최소 {pos[0]} / 최대 {pos[-1]} / 송신 지갑 {len(senders):,} / 수신 지갑 {len(receivers):,}")
print(f"0.01 USDT 이상 행 {ge001:,} (고유 이벤트 기준 {ge001_unique:,})")
print(f"수집 지연(collected_at - block_time) p50 {lag[len(lag)//2]:.0f}s / p95 {lag[int(len(lag)*0.95)]:.0f}s / 최대 {lag[-1]:.0f}s")

# 1-2. 체인 재구성(reorg): 같은 블록 번호에 block_hash가 둘 이상인 경우
by_block = defaultdict(lambda: defaultdict(list))
for f in ("usdt_20261121.jsonl", "usdt_20261122.jsonl"):
    for line in open(f"{onchain}/{f}", encoding="utf-8"):
        r = json.loads(line)
        by_block[r["block"]][r["block_hash"]].append(r)
reorg = {b: v for b, v in by_block.items() if len(v) > 1}
print("\n== 체인 재구성(reorg)")
print(f"block_hash가 둘 이상인 블록 {len(reorg)}개")
old_total = again = 0
for b, versions in sorted(reorg.items()):
    hs = sorted(versions, key=lambda h: min(x["collected_at"] for x in versions[h]))
    old, new = versions[hs[0]], versions[hs[-1]]
    content = lambda x: (x["tx_hash"], x["from"], x["to"], x["amount_raw"])
    newset = {content(x) for x in new}
    same = sum(content(x) in newset for x in old)
    old_total += len(old); again += same
    print(f"블록 {b}: 교체 전 {len(old)}행 / 교체 후 {len(new)}행 / 교체 후에도 같은 거래 {same}행")
superseded_ids = set()
for b, versions in reorg.items():
    hs = sorted(versions, key=lambda h: min(x["collected_at"] for x in versions[h]))
    superseded_ids |= {(b, hs[0])}
canon = set()
for b, versions in by_block.items():
    for h, rs in versions.items():
        if (b, h) not in superseded_ids:
            canon |= {(x["tx_hash"], x["from"], x["to"], x["amount_raw"]) for x in rs}
old_rows = [x for (b, h) in superseded_ids for x in by_block[b][h]]
anywhere = sum((x["tx_hash"], x["from"], x["to"], x["amount_raw"]) in canon for x in old_rows)
print(f"교체 전 블록 행 합계 {old_total}: 같은 번호의 교체 후 블록에 다시 있음 {again}, 원본 어디든 다시 있음 {anywhere}, 다시 없음 {old_total - anywhere}")
print(f"교체 전 행 중 0.01 USDT 이상 {sum(int(x['amount_raw']) >= 10**4 for x in old_rows)}")

# 2. 메타(연결·통계)
meta = []
for f in ("usdt_20261121.meta.jsonl", "usdt_20261122.meta.jsonl"):
    meta += [json.loads(l) for l in open(f"{onchain}/{f}", encoding="utf-8")]
st = [m for m in meta if m["type"] == "stats"]
gaps = [(ts(b["at"]) - ts(a["at"])).total_seconds() for a, b in zip(st, st[1:])]
rates = [(b["received"] - a["received"]) / g for a, b, g in zip(st, st[1:], gaps)]
last = st[-1]
print("\n== 메타")
print("레코드 종류", dict(Counter(m["type"] for m in meta)))
print(f"stats {len(st)}건, {st[0]['at']} ~ {last['at']}, 간격 중앙값 {statistics.median(gaps):.0f}s / 최대 {max(gaps):.0f}s")
print(f"stats 구간별 수신 속도 중앙값 {statistics.median(rates):.2f}건/초 / 최대 {max(rates):.2f}건/초")
print("received 단조 증가", all(b["received"] >= a["received"] for a, b in zip(st, st[1:])))
print("마지막 stats", {k: last[k] for k in ("at", "last_block", "received", "recorded", "sent", "accepted", "rejected", "skipped_small")})
print("항등식 accepted+rejected=sent", last["accepted"] + last["rejected"] == last["sent"],
      "/ sent+skipped_small=recorded", last["sent"] + last["skipped_small"] == last["recorded"])

# 3. 자원 (docker stats 5분 간격)
def mib(s):
    m = re.match(r"([\d.]+)\s*([A-Za-z]+)", s); v, u = float(m.group(1)), m.group(2)
    return v * {"B": 1 / 2**20, "kB": 1 / 1024, "KiB": 1 / 1024, "MB": 1, "MiB": 1, "GB": 1024, "GiB": 1024}[u]
def p95(xs):
    xs = sorted(xs); return xs[min(len(xs) - 1, int(round(0.95 * (len(xs) - 1))))]
res = list(csv.DictReader(open(f"{base}/soak_stats.csv", encoding="utf-8")))
times = sorted({r["timestamp_utc"] for r in res})
tg = [(ts(b) - ts(a)).total_seconds() for a, b in zip(times, times[1:])]
print("\n== 자원 (soak_stats.csv)")
print(f"표본 {len(times)}회, {times[0]} ~ {times[-1]}, 간격 중앙값 {statistics.median(tg):.0f}s / 최대 {max(tg):.0f}s, 표본당 컨테이너 {sorted(Counter(r['timestamp_utc'] for r in res).values())[0]}개")
by = defaultdict(list); node = defaultdict(float)
for r in res:
    by[r["container_name"]].append(r); node[r["timestamp_utc"]] += float(r["cpu_perc"].rstrip("%"))
print("컨테이너 | CPU% 평균 / p95 / 최대 | 메모리 MiB 평균 / p95 / 최대 / 처음→마지막")
for c, rs in sorted(by.items()):
    cpu = [float(r["cpu_perc"].rstrip("%")) for r in rs]; mem = [mib(r["mem_usage"]) for r in rs]
    print(f"{c} | {statistics.mean(cpu):.1f} / {p95(cpu):.1f} / {max(cpu):.1f} | {statistics.mean(mem):.0f} / {p95(mem):.0f} / {max(mem):.0f} / {mem[0]:.0f}→{mem[-1]:.0f}")
n = list(node.values())
print(f"표본 시각별 컨테이너 CPU% 합 (100 = 1코어) 평균 {statistics.mean(n):.1f} / p95 {p95(n):.1f} / 최대 {max(n):.1f}")
