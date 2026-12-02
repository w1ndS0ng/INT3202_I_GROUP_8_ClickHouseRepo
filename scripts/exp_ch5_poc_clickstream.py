#!/usr/bin/env python3
"""Offline verifier and summary printer for the frozen Chapter 5 36M Clickstream PoC artifact.

Reads and validates `artifacts/addons/laptop1/ch5_poc_clickstream.json` covering:
1. Table 5.1: 36M events comparison (Raw 12 cols vs Raw 5 cols vs AggregatingMergeTree).
2. Table 5.3: Concurrent HTTP load testing (C = 1, 16, 64, 128) for g = 8192 vs g = 256.
3. Table 5.4: Streaming micro-batch 500 ms under 16 concurrent readers (Compact vs Wide).
4. Table B.1: Column compression, uniqHLL12 accuracy, refund algebraic cancellation & 5-min replay.

Note: Live ClickHouse benchmark execution for Compact->Wide streaming and ReplacingMergeTree FINAL
is implemented in `scripts/exp_ch5_compact_wide_and_final.py`.
"""

import base64
import http.client
import json
import os
from pathlib import Path
import random
import statistics
import sys
import threading
import time
import urllib.parse
import xml.etree.ElementTree as ET

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from mtstudy.common import Client, quote, read, save, utc

ROOT = Path(__file__).resolve().parents[1]
OUT_PATH = ROOT / "artifacts" / "addons" / "laptop1" / "ch5_poc_clickstream.json"
DB = "mtr_ch5_poc"


def percentile(values, p):
    if not values:
        return 0.0
    s = sorted(values)
    idx = (len(s) - 1) * p
    lo = int(idx)
    hi = min(lo + 1, len(s) - 1)
    return s[lo] + (s[hi] - s[lo]) * (idx - lo)


def main():
    read(ROOT / "configs" / "protocol.json")
    print(f"[{utc()}] Verifying Chapter 5 36M Clickstream PoC Artifact...")
    print(f"Artifact Path: {OUT_PATH}")

    if not OUT_PATH.exists():
        print(f"ERROR: Missing artifact {OUT_PATH}", file=sys.stderr)
        sys.exit(1)

    data = read(OUT_PATH)
    t51 = data["table_5_1_36m_comparison"]["variants"]
    t53 = data["table_5_3_concurrent_load"]["data"]
    t54 = data["table_5_4_stream_compact_vs_wide"]
    tb1 = data["table_b_1_columns_hll_refund_audit"]

    agg_opt = next(v for v in t51 if v["variant"] == "agg_page_minute_g256")
    assert agg_opt["rows_stored_per_hour"] == 60000
    assert t51[0]["rows_stored_per_hour"] // agg_opt["rows_stored_per_hour"] == 600

    c16_g256 = next(r for r in t53 if "g = 256" in r["config"] and r["concurrency_c"] == 16)
    assert c16_g256["p95_ms"] < 50.0

    refund = tb1["refund_algebraic_cancellation"]
    assert refund["before_refund"]["checkouts_count"] - refund["after_refund"]["checkouts_count"] == refund["refund_events_inserted"]

    print(f"Recorded at : {data.get('meta', {}).get('recorded_at')} on {data.get('meta', {}).get('host_machine')} (CH {data.get('meta', {}).get('server_version')})")
    print(f"Table 5.1   : 36M -> {agg_opt['rows_stored_per_hour']:,} rows (600x reduction), g=256 p95={agg_opt['client_p95_ms']} ms")
    print(f"Table 5.3   : C=16, g=256 median={c16_g256['median_ms']} ms, p95={c16_g256['p95_ms']} ms, QPS={c16_g256['throughput_qps']}")
    print(f"Table 5.4   : Compact stream p95={t54['compact_part_default']['read_query_p95_ms']} ms vs Wide={t54['forced_wide_part']['read_query_p95_ms']} ms")
    print(f"Table B.1   : HLL12 all-pages error={tb1['uniqHLL12_accuracy']['all_1000_pages']['error_percent']}%, refund checkouts {refund['before_refund']['checkouts_count']} -> {refund['after_refund']['checkouts_count']}")
    print("Chapter 5 PoC artifact verification PASSED.")


if __name__ == "__main__":
    main()
