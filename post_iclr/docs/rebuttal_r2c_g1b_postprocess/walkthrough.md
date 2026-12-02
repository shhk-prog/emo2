# walkthrough: R2c と G1-b 後処理

## 1. R2c の結果（run_id `r2c_wordcount_001`、CPU のみ）
- 保存済み `word_count` 列と本文の空白区切りの語数の一致率は、clinical・neutral の 384 文で 60.2%（Pearson 最小 0.846）。R2b の参考値 48.3% は 4 split の 480 文での値。不一致の原因（保存済み列の定義）は未確認。
- 語数（主）の Δr: C1（ΔWC のみ）は −0.026〜+0.009、C2（ΔWC＋感情）は −0.033〜+0.033。16 組すべて 0.05 未満で、保存値版 C2 にあった olmo_base/A の +0.052 は 0.05 未満に入った。C1・C2 は 16/16 で CI 下限 > 0、q < 0.05。
- 保存値版との差（推定値の最大絶対差）: C1 0.010、C2 0.020、C3 0.023、C4 0.020。
- 文字数・文数でも C1・C2 の Δr は 0.05 未満。
- ΔW を統制した C3・C4 は、どの定義でも全 16 組で Δr ≥ 0.19（最大 0.90）と大きく下がる。これは語数ではなく Writer 予測の統制による低下で、R2b から変わらない。
- **解釈の範囲**: 語数調整だけでは Reader–Self 結合が大きく下がらないという記述は、本文から計算した語数でも維持された。ただし語数交絡が排除されたとは言えない。トークン数や内容の長さは調整していない。Δr 0.05 は記述的な目安で、同等性の基準ではない。

## 2. G1-b 後処理の実装とテスト
- テスト 15 件（`tests/test_rebuttal_g1b_postprocess.py`）が合格。独立なオラクル（`compute_expected_va` を使う素朴なループ）との一致、VA 候補が同長のときの `sum_softmax_T<m>` = `mean_softmax`・`mode` = `mode_mean`、Topic 候補が違う長さのときの mean / sum / argmax の違い、記録の欠け・重複・dry-run 入力の拒否、同じ run の `rq1_results.json` との一致と改ざん検出を確認した。
- 既存の dry-run 出力（合成記録）でも最後まで動く。数値は解釈しない。
- 既存の rebuttal 系テスト 89 件が合格した（新規 23 件を含む）。

## 3. 再現性チェックの設計と未検証事項
- 設計: GPU 本番 run の `rq1_results.json`（同じ forward pass で得た値）と、保存値から mean_softmax で組み直した Gate 8 量の点・CI 端を 1e-6 以内で比べ、判定とチェックリストの真偽は完全一致を求める。主解析 `v3_rq1_results.json` との比較は参考値にする（別 GPU・別時刻・別コミット）。
- **未検証**: 実データでの再現性（合成 dry-run では証明できない）。方向を各スコア方式で推定し直した場合の結果。Topic の長さ違いの扱いが他の候補集合・他モデルでも同じ結論になるか。

## 4. GPU 本番前の最終準備（CPU のみ・実施済み）
### 4.1 実行環境の記録（`model_info.json`）
- ホスト、OS・カーネル（`os_uname`）、GPU 名・UUID・PCI バス・ドライバ（`nvidia_smi`）、torch・CUDA・cuDNN、`CUDA_VISIBLE_DEVICES`、SLURM の割り当て（ジョブ ID・ノード・GPU）。G1-a と同じ `collect_runtime_environment` を再利用し、実行前と実行後の 2 回記録する。
- 実際の dtype と attention 実装は、`AutoModelForCausalLM.from_pretrained` を素通しで包んで読み込んだモデルから観測する（`actual_dtype`、`attn_implementation`、`model_load`）。主解析のコードは変更していない。
### 4.2 コードの再現性
- 実行で読み込まれたプロジェクト内の Python ファイルの SHA-256（`code_sha256`、束の `code_bundle_sha256`、git 上の状態 `code_git_state`）を `model_info.json` と manifest の `inputs_sha256` に保存する。Git SHA だけに依存しない。
- `raw_recorder=None` で計算が変わらないことのテスト: (a) 偽モデルでの出力一致（既存）、(b) `raw_recorder` に関わる追加だけを取り除いた作業ツリーの AST が、コミット済み（HEAD）の `likelihood.py`・`run_rq1_state_induction.py`・`run_behavioral_aipsy.py` と同一であること（今回追加）。（b）はコミット後は自明に成り立つので、回帰検出としては弱くなる。
### 4.3 後処理との入出力の一致と検証
- G1-b 出力（records.csv・raw_va.npz・raw_topic.npz・model_info.json・rq1_results.json）を後処理が読む形式で、既存の dry-run 出力（合成記録）を処理するテストで一致を確認した。
- 構造チェック: VA 2182・Topic 174・train 134 行・test 58 行（実データの分割と式で検算）。rescore と後処理の両方で実施。
- mean-softmax の内部再構成（Gate 8 量の点・CI 端が 1e-6 以内、判定とチェックリストの真偽が完全一致）。
- 検証不合格: 結果は保存したまま、manifest status=`verification_failed`、終了コード 1。`summary.json` の `all_checks_passed` は false。
- 主解析との判定の違い: `primary_reproduction.status=non_reproduction` を summary と manifest の notes に書き、終了コード 2。結果は隠さず、閾値は変えない。
- Gate 閾値: V3 設定のまま。`model_info` の `gate_criteria` が V3 設定と違えば後処理が不合格にする。

## 5. GPU 本番に必要な条件と推奨コマンド（未実行・別途承認）
### 事前条件
1. GPU 実行の承認（共有 GPU の手順に従う。`emo/fairshare_gpu/fairshare_guidelines.md`）。
2. コードの固定: 未コミット差分があっても `code_sha256` で実行コードを特定できる。コミットで固定するかは任意（判断はユーザー）。
3. Qwen のみ（他 7 モデルは別途承認）。bfloat16、1 GPU、`--run-id` は未使用のもの（`g1b_*` は未使用を確認済み）。

### 推奨コマンド（実行しない）
フェアシェアの指針（パーティション明示・CPU 1〜2 コア・1 GPU）に従い、Qwen2.5-1.5B は a6000 を使う。
```bash
cd /mnt/nas/home/hiromi/src/emo2
sbatch --partition=a6000 --gres=gpu:a6000:1 --cpus-per-task=2 --time=01:00:00 \
  --job-name=g1b_qwen --output=logs/g1b_qwen_%j.out --wrap '
source .venv/bin/activate
nvidia-smi -L
python scripts/rebuttal/g1_rescore_v3_gate.py --device cuda:0 --run-id g1b_qwen_001
rc=$?
echo "g1_rescore exit=$rc"
if [ $rc -eq 0 ] || [ $rc -eq 2 ]; then
  python scripts/rebuttal/g1_postprocess_v3_gate.py \
    --g1b-run results/rebuttal/g1_scoring/g1b_qwen_001 --run-id g1b_post_qwen_001
  echo "postprocess exit=$?"
fi
exit $rc'
```
- SLURM は GPU を `CUDA_VISIBLE_DEVICES=0` として見せるので `--device cuda:0` で足りる。ログ用の `logs/` は事前に作る。
- 実行時間は未実測（G1-a の速度から数分〜十数分と見込むが推定）。

### 実行前の健全性確認（GPU を使うが重みは読まない。承認時に一緒に許可を得る）
```bash
srun --partition=a6000 --gres=gpu:a6000:1 --cpus-per-task=1 --time=00:05:00 \
  .venv/bin/python -c "
import sys; sys.path.insert(0,'scripts/rebuttal')
import g1_common as g, json
env = g.collect_g1b_environment('cuda:0')
print(json.dumps(env, ensure_ascii=False, indent=1, default=str))
print('problems:', g.preflight_cuda_problems(env, 'cuda:0'))"
```
`problems: []` を確認してから本番を投入する（本番スクリプトも同じ確認を run 作成前に行い、失敗なら終了コード 3 で止まる）。

### 停止手順
| 事象 | 見え方 | 手順 |
|---|---|---|
| CUDA 初期化失敗・GPU 無し・bf16 非対応 | 終了コード 3、stderr に理由と環境 JSON、run は作られない | 同じ run_id で再投入してよい（消費されていない）。原因（ノード・割り当て）を報告して止める |
| OOM・実行中のエラー | 例外、manifest status=failed | 失敗した run は記録として残す。再実行は新しい run_id で 1 回まで。原因を報告して止める |
| 構造チェック不合格 | 終了コード 1、manifest status=`verification_failed` | 結果は保存済み・合格扱いにしない。後処理の数値を解釈せず止めて報告 |
| 後処理の検証不合格（再構成誤差 > 1e-6、判定不一致） | 後処理の終了コード 1 | 以降の数値を解釈せず止めて報告 |
| 判定が主解析（NO_GO）と違う | 終了コード 2、`non_reproduction` | 結果は隠さず「非再現」として報告。閾値は変えない。他モデルへ進まない |
| 結果が望ましくない | — | 再実行で探索しない。良し悪しにかかわらず報告 |

### 結果の解釈の制約
絶対閾値を維持した判定のみを Gate の感度分析として報告する。閾値再較正は記述的な表で、Gate 判定にしない。方向は mean-softmax で固定済み。主解析の Gate 判定（NO_GO）は置き換えない。
