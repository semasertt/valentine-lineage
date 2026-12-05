"""Draw the project Kanban board as docs/kanban_m5.png.

To update the board, move cards between the three lists below and run
``python docs/kanban.py`` from the repository root. Each card is
(title, owner, milestone, due date).
"""

from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, Rectangle

STATE = "05.12.2026"
OUT = Path(__file__).resolve().parent / "kanban_m5.png"

DONE = [
    ("Topic, literature and team", "All", "M1", "26.10"),
    ("Milestone 1 presentation", "All", "M1", "26.10"),
    ("Environment and repository setup", "Sema", "M1", "26.10"),
    ("Data loading and ground truth", "Sema", "M2", "02.11"),
    ("Exploratory data analysis + report", "Sema", "M2", "09.11"),
    ("Tool selection + introductory notebook", "Sema", "M3", "16.11"),
    ("Pre-processing pipeline + notebook", "Sema", "M3", "16.11"),
    ("Run the 5 matchers on all 842 pairs", "Achraf", "M4", "22.11"),
    ("Column scores → table scores", "Alessandro", "M4", "22.11"),
    ("Evaluation: PR-AUC, AUROC, Hits@k, MRR", "Yiğit", "M4", "25.11"),
    ("Comparison with the GNN baseline", "Sema", "M4", "27.11"),
    ("Milestone 4 presentation", "All", "M4", "30.11"),
    ("Experiment: table names on/off", "Yiğit", "M5", "26.11"),
    ("Results per scenario type", "Yiğit", "M5", "26.11"),
    ("Report 6.1: first-iteration results", "Yiğit", "M5", "26.11"),
    ("Combine aggregations / matchers (stacking)", "Alessandro", "M5", "26.11"),
    ("05 notebook: summary tables and figures", "Alessandro", "M5", "26.11"),
    ("Report 6.2: second-iteration results", "Alessandro", "M5", "26.11"),
    ("Experiment: lineage direction signal", "Achraf", "M5", "26.11"),
    ("Paper comparison (Hits@10 vs negatives)", "Achraf", "M5", "26.11"),
    ("Report 6.3 + 7: comparison, limitations", "Achraf", "M5", "26.11"),
    ("Report 1-5 + 8, pipeline figure, references", "Sema", "M5", "26.11"),
    ("Report review and PDF build", "Sema", "M5", "26.11"),
    ("Plan, Kanban, Milestone 5 document fields", "Sema", "M5", "26.11"),
    ("Benchmark v2: regenerated dataset (205 links)", "Yiğit", "M5", "28.11"),
    ("Run the pipeline on benchmark v2", "Yiğit", "M5", "28.11"),
    ("Data check of the old exports (Claude AI)", "Sema", "M5", "05.12"),
    ("Merge benchmark-v2 into main", "Sema", "M5", "05.12"),
    ("EDA re-run on benchmark v2 (Claude AI)", "Sema", "M5", "05.12"),
    ("Report draft §3.1 + §7.1, TODO boxes (Claude AI)", "Sema", "M5", "05.12"),
]

IN_PROGRESS = [
    ("C1 EDA text for v2", "Sema", "M5", "08.12"),
    ("A1 Report §3: first data, what was wrong, v2", "Alessandro", "M5", "10.12"),
    ("P1 M5 slides: story steps 1-10, 12, 13", "Achraf", "M5", "12.12"),
]

TO_DO = [
    ("C2 Leak and overlap check in 03", "Sema", "M5", "09.12"),
    ("C3 README for v2", "Sema", "M5", "09.12"),
    ("A2 Report §5-6: v2 results", "Alessandro", "M5", "10.12"),
    ("C4 Reproducibility run (fresh clone)", "Sema", "M5", "11.12"),
    ("A3 Abstract, intro, §7, conclusions", "Alessandro", "M5", "11.12"),
    ("A4 Draft PDF + course document M2/M3", "Alessandro", "M5", "11.12"),
    ("P2 v2 figures and numbers in slides", "Achraf", "M5", "12.12"),
    ("Review draft report and slides", "All", "M5", "12.12"),
    ("P3 + submit Milestone 5", "All", "M5", "13.12"),
    ("C5 Direction without naming convention", "Sema", "M6", "20.12"),
    ("C6 Stacking stability across splits", "Sema", "M6", "20.12"),
    ("C7 Results per task like the paper", "Sema", "M6", "20.12"),
    ("A5 Apply Milestone 5 feedback", "Alessandro", "M6", "20.12"),
    ("C8 RDDL triples + SPARQL (optional)", "Sema", "M6", "21.12"),
    ("C9 Numbers freeze", "Sema", "M6", "22.12"),
    ("A6 Report §6.3 improvements", "Alessandro", "M6", "05.01"),
    ("A7 Report polish for the grading", "Alessandro", "M6", "08.01"),
    ("P4 Final presentation (full story)", "Achraf", "M6", "08.01"),
    ("C10 Final code, tag final", "Sema", "M6", "09.01"),
    ("P5 Rehearsal, final review", "All", "M6", "09.01"),
    ("A8 + P6 + submit final", "All", "M6", "10.01"),
]

COLORS = {"Sema": "#2a78d6", "Achraf": "#8a5cd6", "Alessandro": "#1baf7a", "Yiğit": "#eb6834", "All": "#898781"}
CARD, EDGE, TEXT, MUTED = "#f3f2ee", "#c3c2b7", "#222222", "#52514e"

COL_W, GAP, LEFT, TOP = 4.55, 0.3, 0.3, 1.25       # inches
CARD_H, CARD_GAP = 0.56, 0.14


def draw():
    columns = [("Done", DONE), ("In progress", IN_PROGRESS), ("To do", TO_DO)]
    rows = max(len(cards) for _, cards in columns)
    width = LEFT * 2 + 3 * COL_W + 2 * GAP
    height = TOP + rows * (CARD_H + CARD_GAP) + 0.2
    fig = plt.figure(figsize=(width, height), dpi=100)
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, width)
    ax.set_ylim(height, 0)
    ax.axis("off")

    ax.text(LEFT, 0.45, f"valentine-lineage · project board · state on {STATE}",
            fontsize=17, fontweight="bold", color=TEXT, va="center")
    for i, (name, cards) in enumerate(columns):
        x = LEFT + i * (COL_W + GAP)
        ax.text(x, 0.9, f"{name}  ({len(cards)})", fontsize=14, fontweight="bold", color=MUTED, va="center")
        for j, (title, owner, milestone, due) in enumerate(cards):
            y = TOP + j * (CARD_H + CARD_GAP)
            ax.add_patch(FancyBboxPatch((x, y), COL_W, CARD_H, boxstyle="round,pad=0,rounding_size=0.04",
                                        facecolor=CARD, edgecolor=EDGE, linewidth=1.2))
            ax.add_patch(Rectangle((x, y), 0.05, CARD_H, facecolor=COLORS[owner], edgecolor="none"))
            ax.text(x + 0.15, y + 0.19, title, fontsize=11.5, color=TEXT, va="center")
            ax.text(x + 0.15, y + 0.42, owner, fontsize=10.5, fontweight="bold", color=COLORS[owner], va="center")
            ax.text(x + COL_W - 0.15, y + 0.42, f"{milestone} · due {due}", fontsize=10.5, color=MUTED,
                    va="center", ha="right")
    fig.savefig(OUT, facecolor="white")
    print("written", OUT)


if __name__ == "__main__":
    draw()
