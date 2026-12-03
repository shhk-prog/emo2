#!/usr/bin/env python3
"""B6：評定出力への因果介入チェックリスト（表 1）と既存実験への当てはめ（CPU のみ）。"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
from followup_core.paths import FOLLOWUP_ROOT
from followup_core.runner import FollowupRun, make_run_id

CHECKLIST_ROWS = [
    {
        "item_id": "C1_readout",
        "dimension": "読み取り方式",
        "recommendation": "単一トークン数字（1〜9）の直接ロジット softmax を用い、候補列の平均対数尤度による実効温度 m の平坦化を避ける。数字外確率質量も併記する。",
        "iclr_2027": "未達成（VAD_729 平均対数尤度 softmax、T_eff ≈ 17 で平坦化）",
        "post_iclr_g6_g8": "部分的（VA_81 へ縮小するも依然同時尤度。B2・B3 で単一トークン検証）",
        "followup_phase_a": "達成（followup_core.readout.digit_distribution を標準採用）",
    },
    {
        "item_id": "C2_position",
        "dimension": "介入位置",
        "recommendation": "出力位置（pre_V）とプロンプト終端（prompt_end）の検出力を事前に比較し、応答が集約される位置での感度を明示する。",
        "iclr_2027": "未達成（prompt_end のみ、β ≈ 10^-3）",
        "post_iclr_g6_g8": "達成（prompt_end / pre_V / pre_A を比較、pre_V で β ≈ 0.95–1.19）",
        "followup_phase_a": "達成（pre_V 相対深さ 0.70–0.74＋浅層探索）",
    },
    {
        "item_id": "C3_positive_control",
        "dimension": "機能する陽性対照",
        "recommendation": "主仮説（課題間転移・部分空間）を判定する前に、同一課題内の全状態置換・部分空間置換（A1）で検出上限が成立することを確認する。",
        "iclr_2027": "未達成（機能する陽性対照なし）",
        "post_iclr_g6_g8": "達成（G8 pre_V 全状態置換で 6/8 モデル成立；E1 強陽性対照で CI_lo > 0）",
        "followup_phase_a": "達成（Self 全状態置換を上限、Self 部分空間 A1 を前提条件に固定）",
    },
    {
        "item_id": "C4_threshold_calibration",
        "dimension": "自然変化に対する閾値較正",
        "recommendation": "効果量閾値は絶対値で天下り設定せず、自然変化（aligned_natural）に対する相対比 β または事前登録の Discovery 較正で定義する。",
        "iclr_2027": "未達成（V3 Gate 閾値 0.10 が自然変化 0.072–0.085 を超過）",
        "post_iclr_g6_g8": "達成（P0a 自然変位ゲート＋相対傾き β・Δβ で評価）",
        "followup_phase_a": "達成（転移率 ρ = β_X / β_Self と事前登録同等性マージン [0.8, 1.2]）",
    },
    {
        "item_id": "C5_generation_order",
        "dimension": "生成順序との整合（後方経路防止）",
        "recommendation": "V の測定に V 数字より後の位置（pre_A 等）への介入を混ぜない。A は生成済み V の後の pre_A で読む。",
        "iclr_2027": "該当なし（prompt_end のみ）",
        "post_iclr_g6_g8": "未達成（G7/G8 の V 軸必要性が pre_A 介入＋同時尤度の後方経路を含む）",
        "followup_phase_a": "達成（V は pre_V 単一トークン、A は arousal_after_generated_v、必要性は pre_V で再測定）",
    },
    {
        "item_id": "C6_prereg_and_split",
        "dimension": "事前登録・分割分離・恒等性検査",
        "recommendation": "層・ランク・符号・判定基準を Confirmation 前にハッシュ固定し、介入量 0 でのビット一致恒等性とデータ重複ゼロを検証する。",
        "iclr_2027": "部分的（Discovery/Confirmation 分割あり、符号・恒等性検査は限定的）",
        "post_iclr_g6_g8": "達成（G6–G8 で spec_ref・identity_check・protection 検査を標準化）",
        "followup_phase_a": "達成（EmoBank-192b 新設＋a_prereg.yaml SHA-256 照合＋恒等性・保護検査）",
    },
]


def main() -> None:
    parser = argparse.ArgumentParser(
        description="B6: Recommended methodology checklist (CPU only)"
    )
    parser.add_argument(
        "--out-root", type=str, default=str(FOLLOWUP_ROOT / "b_measurement" / "results")
    )
    parser.add_argument("--run-id", type=str, default=None)
    parser.add_argument("--seq", type=int, default=1)
    args = parser.parse_args()

    run_id = args.run_id or make_run_id(
        "B6", "methodology", "checklist", "all", args.seq
    )
    with FollowupRun(args.out_root, run_id, "B6", extra_meta={"phase": "B"}) as run:
        df = pd.DataFrame(CHECKLIST_ROWS)
        df.to_csv(run.path("b6_checklist.csv"), index=False)

        lines = [
            "# 表 1：LLM 評定出力への因果介入実験における推奨チェックリスト（B6）",
            "",
            "| ID | 観点 | 推奨手順 | ICLR 2027 版 | post_iclr (G6–G8) | 1203 次期実験 (A) |",
            "| :--- | :--- | :--- | :--- | :--- | :--- |",
        ]
        for r in CHECKLIST_ROWS:
            lines.append(
                f"| `{r['item_id']}` | {r['dimension']} | {r['recommendation']} | {r['iclr_2027']} | {r['post_iclr_g6_g8']} | {r['followup_phase_a']} |"
            )
        run.path("b6_checklist.md").write_text(
            "\n".join(lines) + "\n", encoding="utf-8"
        )
        print(f"[B6 OK] {run.out_dir}")


if __name__ == "__main__":
    main()
