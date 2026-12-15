#!/usr/bin/env python3
"""Regenerate local copies of fig3_3.png and fig5_2.png with refined typography,

label offset adjustments, and 200 DPI resolution.
"""

from pathlib import Path
import os
import tempfile
os.environ['MPLCONFIGDIR'] = tempfile.gettempdir()
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib import font_manager
import numpy as np

ROOT = Path(__file__).resolve().parents[1]


# Configure Times New Roman font
fonts = [f.name for f in font_manager.fontManager.ttflist]
if 'Times New Roman' in fonts:
    plt.rcParams['font.family'] = 'Times New Roman'
else:
    # Try adding from Windows Fonts directory if running on Windows
    win_fonts = Path('C:/Windows/Fonts')
    if win_fonts.exists():
        for fpath in win_fonts.glob('times*.ttf'):
            font_manager.fontManager.addfont(str(fpath))
        plt.rcParams['font.family'] = 'Times New Roman'

plt.rcParams.update({
    'font.size': 11,
    'axes.labelsize': 11,
    'axes.titlesize': 11.5,
    'legend.fontsize': 9.5,
    'xtick.labelsize': 10,
    'ytick.labelsize': 10,
    'figure.titlesize': 12,
    'figure.dpi': 200,
    'savefig.dpi': 200,
    'mathtext.fontset': 'stix',
})


def plot_fig3_3(output_dir):
    """Hình 3.3: Đối chiếu Ước tính và Thực đo tại quy mô 30 triệu dòng."""
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.0, 4.4))

    # --- Subplot (a): Dự báo Holdout E1 SELECT trên máy laptop1 ---
    # Data: (Key, Workload, Actual, Predicted)
    points = [
        ("K0", "W0", 21.40, 24.33, "#d95f02", "o"),
        ("K0", "W1", 26.94, 30.81, "#d95f02", "s"),
        ("K0", "W2", 28.83, 30.02, "#d95f02", "^"),
        ("K0", "W3", 31.03, 31.84, "#d95f02", "D"),
        ("K0", "W4", 44.19, 49.80, "#d95f02", "v"),
        ("K1", "W0", 20.93, 23.07, "#1b9e77", "o"),
        ("K1", "W1", 3.47, 3.89, "#1b9e77", "s"),
        ("K1", "W2", 20.87, 20.59, "#1b9e77", "^"),
        ("K1", "W3", 4.17, 4.43, "#1b9e77", "D"),
        ("K1", "W4", 43.53, 47.08, "#1b9e77", "v"),
        ("K2", "W0", 21.59, 23.18, "#7570b3", "o"),
        ("K2", "W1", 5.09, 5.43, "#7570b3", "s"),
        ("K2", "W2", 15.47, 15.88, "#7570b3", "^"),
        ("K2", "W3", 4.87, 4.69, "#7570b3", "D"),
        ("K2", "W4", 44.75, 49.39, "#7570b3", "v"),
    ]

    # Draw ideal line y = x
    ax1.plot([0, 55], [0, 55], color="#888888", linestyle="--", linewidth=1.2, label=r"Đường lý tưởng $y = x$")
    ax1.fill_between([0, 55], [0, 55 * 0.9], [0, 55 * 1.1], color="#e0e0e0", alpha=0.4, label=r"Dải sai số $\pm 10\%$")

    for key, wl, act, pred, color, marker in points:
        ax1.scatter(act, pred, color=color, marker=marker, s=42, edgecolor="k", linewidth=0.5, zorder=5)

    # Smart annotation offsets to eliminate collisions around 20-25 ms
    offsets = {
        ("K1", "W1"): (-24, 8),
        ("K1", "W3"): (8, -12),
        ("K2", "W1"): (8, 6),
        ("K2", "W3"): (-28, -14),
        ("K2", "W2"): (8, -8),
        # CLUSTERED POINTS AROUND 20-25 ms:
        ("K1", "W2"): (-46, -14),   # Offset down-left
        ("K1", "W0"): (-48, 12),    # Offset up-left
        ("K0", "W0"): (8, 14),      # Offset up-right
        ("K2", "W0"): (10, -14),    # Offset down-right
        # POINTS AROUND 26-32 ms:
        ("K0", "W1"): (-42, 10),
        ("K0", "W2"): (8, -10),
        ("K0", "W3"): (8, 8),
        # POINTS AROUND 43-50 ms:
        ("K1", "W4"): (-48, 8),
        ("K0", "W4"): (8, -12),
        ("K2", "W4"): (8, 8),
    }

    for key, wl, act, pred, color, marker in points:
        ox, oy = offsets.get((key, wl), (6, 6))
        ax1.annotate(
            f"{key}-{wl}",
            (act, pred),
            xytext=(ox, oy),
            textcoords="offset points",
            fontsize=7.5,
            color="#222222",
            arrowprops=dict(arrowstyle="-", color="#aaaaaa", lw=0.6) if abs(ox) > 20 or abs(oy) > 12 else None
        )

    ax1.set_xlim(0, 54)
    ax1.set_ylim(0, 56)
    ax1.set_xlabel("Độ trễ Thực đo Median (ms)")
    ax1.set_ylabel("Độ trễ Dự báo OLS $T_{\\mathrm{pred}}$ (ms)")
    ax1.set_title("(a) Dự báo Holdout E1 SELECT (máy laptop1, 30M)")
    ax1.grid(True, linestyle=":", alpha=0.6)
    ax1.legend(loc="upper left", framealpha=0.9)

    # --- Subplot (b): Đối chiếu hồi cứu E3 Batch INSERT trên máy laptop_i5 ---
    batches = ["10k", "100k", "1M"]
    x = np.arange(len(batches))
    width = 0.32

    # Data from Table 3.14 (Pilot 1M * 30x vs Actual 30M T_ACK)
    pilot_30x = [124.5, 52.2, 36.3]
    actual_30m = [112.4, 48.6, 35.2]

    rects1 = ax2.bar(x - width/2, pilot_30x, width, label=r"Ước tính $30 \times$ Pilot 1M", color="#4393c3", edgecolor="k", linewidth=0.6)
    rects2 = ax2.bar(x + width/2, actual_30m, width, label="Thực đo 30M $T_{\\mathrm{ACK}}$", color="#d6604d", edgecolor="k", linewidth=0.6)

    # Add values on top of bars
    for r in rects1:
        h = r.get_height()
        ax2.annotate(f"{h:.1f} s", xy=(r.get_x() + r.get_width()/2, h), xytext=(0, 3),
                     textcoords="offset points", ha="center", va="bottom", fontsize=8.5)
    for r in rects2:
        h = r.get_height()
        ax2.annotate(f"{h:.1f} s", xy=(r.get_x() + r.get_width()/2, h), xytext=(0, 3),
                     textcoords="offset points", ha="center", va="bottom", fontsize=8.5, fontweight="bold")

    # Add error percentages
    diffs = ["-9,7%", "-6,9%", "-3,0%"]
    for i, d in enumerate(diffs):
        ax2.annotate(f"Chênh: {d}", xy=(x[i], max(pilot_30x[i], actual_30m[i]) + 11),
                     ha="center", fontsize=8, color="#555555", style="italic",
                     bbox=dict(boxstyle="round,pad=0.2", facecolor="#f5f5f5", edgecolor="#cccccc", lw=0.5))

    ax2.set_xticks(x)
    ax2.set_xticklabels([f"Lô {b} dòng" for b in batches])
    ax2.set_ylim(0, 145)
    ax2.set_ylabel(r"Thời gian hoàn thành nạp $T_{\mathrm{ACK}}$ (giây)")
    ax2.set_title(r"(b) Đối chiếu hồi cứu E3 Ingestion (máy laptop\_i5)")
    ax2.grid(True, linestyle=":", alpha=0.6, axis="y")
    ax2.legend(loc="upper right", framealpha=0.9)

    plt.tight_layout()
    out_file = output_dir / "fig3_3.png"
    plt.savefig(out_file, dpi=200, bbox_inches="tight")
    plt.close()
    print(f"[OK] Generated {out_file} (200 DPI)")


def plot_fig5_2(output_dir):
    """Hình 5.2: Kết quả kiểm chứng PoC tại Chương 5.

    Adjustments:
    - (a) Left plot: shifted xytext of 25.7 ms (942 QPS) to avoid blue line & red SLO line.
    - Shifted 104.4 ms & 194.7 ms left to avoid crossing orange line.
    """
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.4, 4.4))

    # --- Subplot (a): Độ trễ p95 & QPS ở C = 1..128 ---
    c_labels = ["1", "16", "64", "128"]
    c_x = np.array([1, 16, 64, 128])
    x_indices = np.arange(len(c_labels))

    # Data from Table 5.3
    p95_g8192 = [8.25, 25.69, 104.37, 194.71]
    qps_g8192 = [138.5, 942.4, 956.3, 956.2]

    p95_g256 = [6.38, 19.95, 83.07, 79.44]
    qps_g256 = [170.2, 1175.1, 1188.9, 1219.2]

    # Latency curves
    l1 = ax1.plot(x_indices, p95_g8192, "o-", color="#e66101", linewidth=1.8, markersize=6, label=r"$g = 8.192$ Độ trễ $p_{95}$")
    l2 = ax1.plot(x_indices, p95_g256, "s-", color="#2b83ba", linewidth=1.8, markersize=6, label=r"$g = 256$ Độ trễ $p_{95}$")

    # SLO line 50 ms
    l_slo = ax1.axhline(50, color="#d7191c", linestyle="--", linewidth=1.3, label="Ngưỡng SLO $50$ ms")

    # Second axis for QPS
    ax1_qps = ax1.twinx()
    l3 = ax1_qps.plot(x_indices, qps_g8192, "^:", color="#fdae61", linewidth=1.4, markersize=5, label=r"$g = 8.192$ Thông lượng QPS")
    l4 = ax1_qps.plot(x_indices, qps_g256, "d:", color="#abdda4", linewidth=1.4, markersize=5, label=r"$g = 256$ Thông lượng QPS")

    # Annotations on ax1 with user-requested offsets:
    # 1. "25.7 ms (942 QPS)" shifted down/left to not intersect blue curve & red SLO line:
    ax1.annotate(
        "25,7 ms\n(942 QPS)",
        (x_indices[1], p95_g8192[1]),
        xytext=(-38, -26),  # Shifted down and to the left
        textcoords="offset points",
        fontsize=8,
        color="#b34700",
        fontweight="bold",
        arrowprops=dict(arrowstyle="->", color="#e66101", lw=0.8)
    )

    # 2. "104.4 ms (956 QPS)" shifted slightly left:
    ax1.annotate(
        "104,4 ms\n(956 QPS)",
        (x_indices[2], p95_g8192[2]),
        xytext=(-52, -10),  # Shifted left
        textcoords="offset points",
        fontsize=8,
        color="#b34700",
        arrowprops=dict(arrowstyle="->", color="#e66101", lw=0.8)
    )

    # 3. "194.7 ms (956 QPS)" shifted left:
    ax1.annotate(
        "194,7 ms (Bão hòa)\n(956 QPS)",
        (x_indices[3], p95_g8192[3]),
        xytext=(-78, -12),  # Shifted left
        textcoords="offset points",
        fontsize=8,
        color="#b34700",
        arrowprops=dict(arrowstyle="->", color="#e66101", lw=0.8)
    )

    # Annotate g=256 winning points
    ax1.annotate(
        "6,4 ms\n(170 QPS)",
        (x_indices[0], p95_g256[0]),
        xytext=(8, -14),
        textcoords="offset points",
        fontsize=7.5,
        color="#1a5a80"
    )
    ax1.annotate(
        "20,0 ms\n(1.175 QPS)",
        (x_indices[1], p95_g256[1]),
        xytext=(10, 4),
        textcoords="offset points",
        fontsize=8,
        color="#1a5a80",
        fontweight="bold"
    )
    ax1.annotate(
        "79,4 ms (-59%)\n(1.219 QPS)",
        (x_indices[3], p95_g256[3]),
        xytext=(-48, 14),
        textcoords="offset points",
        fontsize=8,
        color="#1a5a80",
        fontweight="bold",
        arrowprops=dict(arrowstyle="->", color="#2b83ba", lw=0.8)
    )

    ax1.set_xticks(x_indices)
    ax1.set_xticklabels([f"C = {c}" for c in c_labels])
    ax1.set_xlabel("Số lượng kết nối đồng thời ($C$)")
    ax1.set_ylabel("Độ trễ $p_{95}$ (ms)")
    ax1.set_ylim(0, 220)
    ax1_qps.set_ylabel("Thông lượng truy vấn (QPS)")
    ax1_qps.set_ylim(0, 1450)
    ax1.set_title(r"(a) Độ trễ $p_{95}$ & QPS ở $C = 1\dots 128$ (8 nhân, max\_threads=2)")
    ax1.grid(True, linestyle=":", alpha=0.6)

    # Combined legend
    lines = l1 + l2 + [l_slo] + l3 + l4
    labels = [l.get_label() for l in lines]
    ax1.legend(lines, labels, loc="upper left", fontsize=7.8, framealpha=0.9)

    # --- Subplot (b): Luồng JSONEachRow 500 ms (Compact vs Wide) ---
    metrics = ["Commit MV\n$p_{50}$ (ms)", "Commit MV\n$p_{95}$ (ms)", "Read Query\n$p_{50}$ (ms)", "Read Query\n$p_{95}$ (ms)"]
    compact_vals = [16.55, 49.72, 13.87, 21.37]
    wide_vals = [17.02, 46.20, 15.15, 25.96]

    x2 = np.arange(len(metrics))
    w = 0.35

    bar1 = ax2.bar(x2 - w/2, compact_vals, w, label="Compact Part (Mặc định)", color="#2ca25f", edgecolor="k", linewidth=0.6)
    bar2 = ax2.bar(x2 + w/2, wide_vals, w, label="Wide Part (Ép ngưỡng 0 B)", color="#99d8c9", edgecolor="k", linewidth=0.6)

    for b in bar1:
        h = b.get_height()
        ax2.annotate(f"{h:.1f}", (b.get_x() + b.get_width()/2, h), xytext=(0, 2),
                     textcoords="offset points", ha="center", fontsize=8.5, fontweight="bold")
    for b in bar2:
        h = b.get_height()
        ax2.annotate(f"{h:.1f}", (b.get_x() + b.get_width()/2, h), xytext=(0, 2),
                     textcoords="offset points", ha="center", fontsize=8.5)

    # Annotate summary box
    ax2.text(
        0.04, 0.76,
        "Đọc song song (15 s, 16 luồng):\n"
        "• Compact: 16.795 query (1.849 QPS)\n"
        "• Wide: 15.105 query (1.127 QPS)\n"
        "Thông lượng Compact cao hơn +11,2%\n"
        "Số tệp cột của Wide gấp 7× gây nghẽn FD",
        transform=ax2.transAxes,
        fontsize=8,
        verticalalignment="top",
        bbox=dict(boxstyle="round,pad=0.35", facecolor="#ffffff", edgecolor="#aaaaaa", alpha=0.92)
    )

    ax2.set_xticks(x2)
    ax2.set_xticklabels(metrics)
    ax2.set_ylim(0, 58)
    ax2.set_ylabel("Thời gian (ms)")
    ax2.set_title(r"(b) Luồng micro-batch 500 ms (16 luồng đọc song song)")
    ax2.grid(True, linestyle=":", alpha=0.6, axis="y")
    ax2.legend(loc="upper right", framealpha=0.9)

    plt.tight_layout()
    out_file = output_dir / "fig5_2.png"
    plt.savefig(out_file, dpi=200, bbox_inches="tight")
    plt.close()
    print(f"[OK] Generated {out_file} (200 DPI)")


if __name__ == "__main__":
    root = ROOT / "results" / "addons"
    root.mkdir(parents=True, exist_ok=True)
    output_dir = Path(tempfile.mkdtemp(prefix="figures_", dir=root))
    plot_fig3_3(output_dir)
    plot_fig5_2(output_dir)
