#!/usr/bin/env python3
"""Aggregate multiple independent E3 runs (default: 3 runs x 9 cases = 27 cases)."""
import argparse
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from mtstudy.analysis import aggregate_e3_runs
from mtstudy.common import ROOT, identifier


def main():
    parser = argparse.ArgumentParser(
        description='Aggregate multiple independent E3 runs (e.g. 3 runs = 27 cases as in Table 3.9).'
    )
    parser.add_argument('--member', default='tai', choices=['tai'])
    parser.add_argument('--machine', default='laptop_i5', help='Machine tag used during E3 runs')
    parser.add_argument('--runs', nargs='+', help='Run IDs under results/<member>/<machine>/ (e.g. main01 main02 main03)')
    parser.add_argument('--run-dirs', nargs='+', help='Explicit paths to E3 run directories (alternative to --runs)')
    parser.add_argument('--scale', choices=['1m', '30m'], default='30m')
    parser.add_argument('--output', help='Output directory (must not already contain files; defaults to a new folder under results/<member>/<machine>/)')
    args = parser.parse_args()

    if bool(args.runs) == bool(args.run_dirs):
        parser.error('Specify exactly one of --runs or --run-dirs')

    if args.runs:
        machine = identifier(args.machine)
        run_dirs = [ROOT / 'results' / args.member / machine / identifier(r) for r in args.runs]
        default_parent = ROOT / 'results' / args.member / machine
    else:
        run_dirs = [Path(d).expanduser().resolve() for d in args.run_dirs]
        default_parent = ROOT / 'results' / args.member / identifier(args.machine)

    if args.output:
        out_dir = Path(args.output).expanduser().resolve()
    else:
        default_parent.mkdir(parents=True, exist_ok=True)
        out_dir = Path(tempfile.mkdtemp(prefix=f'e3_aggregate_{args.scale}_', dir=default_parent))

    result = aggregate_e3_runs(run_dirs, scale=args.scale, output_dir=out_dir)
    agg = result['aggregate']
    ver = result['verification']
    print(f"PASS: aggregated {ver['independent_runs']} runs x {ver['inner_repeats_per_run']} rounds = {ver['cases']} cases ({args.scale})")
    print(f"Output directory: {out_dir}")
    print('| Batch | T_ACK TB ± SD (s) | T_ACK Med (IQR) (s) | Throughput TB / Med (rows/s) | Parts ACK -> stable | Merge (s) | A |')
    print('|---:|---:|---:|---:|---:|---:|---:|')
    for row in agg:
        print(
            f"| {row['batch_rows']:,} "
            f"| {row['ingest_ack_s_grand_mean']:.2f} ± {row['ingest_ack_s_between_run_sd']:.2f} "
            f"| {row['ingest_ack_s_median']:.2f} ({row['ingest_ack_s_iqr']:.2f}) "
            f"| {row['throughput_rows_s_grand_mean']:,.0f} / {row['throughput_rows_s_median']:,.0f} "
            f"| {row['parts_at_ack_grand_mean']:.2f} -> {row['parts_stable_grand_mean']:.2f} "
            f"| {row['merge_duration_sum_s_grand_mean']:.3f} "
            f"| {row['merge_row_amplification_grand_mean']:.3f} |"
        )


if __name__ == '__main__':
    main()
