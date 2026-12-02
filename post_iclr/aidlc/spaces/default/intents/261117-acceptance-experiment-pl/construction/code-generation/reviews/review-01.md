## Review

**Verdict:** READY
**Reviewer:** aidlc-architecture-reviewer-agent
**Date:** 2026-11-18T10:05:53Z
**Iteration:** 1
**Verdict Dictated:** no

### Findings

| ID | Severity | Location | Finding | Required action | Status |
|---|---|---|---|---|---|
| R-01 | Major | scripts/future/e1_positive_control.py > build_hf_engine（sys.path に scripts/rebuttal を追加して import u0_model）。scripts/future/e2_state_space.py > _load_bundle（同じ import） | 計画 §0 と §4.4 は「u0_* を import しない」と定めているが、GPU 経路の E1・E2 が u0_model を import している。u0_model は G6 が並行して変更中のファイルなので、G6 の変更で E1・E2 の読み込み挙動が黙って変わりうる。code-summary.md の「計画からの逸脱」にもこの点が書かれていない。 | u0_model の HFEngine とモデル読み込みの処理を future 側へ移す（読み取り専用の複製、または両者が使う中立の共通モジュールへの切り出し）。どちらにするかを決め、その結果を code-summary.md の逸脱の節に書く。CPU で確かめられる比較テストも 1 件加える。 | New |
| R-02 | Major | scripts/future/e1_gate_calibration.py > decide_label と run_calibration（allow_confirmatory=spec["allow_confirmatory_labels"]）。configs/future_e1_positive_control.yaml > spec.allow_confirmatory_labels | 確証的ラベルの拒否が設定ファイルの値 false にだけ依存している。allow_confirmatory_labels を true にすると、decide_label は接頭辞 exploratory_ を付けずに met や not_met を返す。計画の検証項目「確証的ラベルの拒否と exploratory_ 付与」は、コード上では満たされていない。 | run_calibration の入口で allow_confirmatory_labels が true なら PreregError を投げるか、decide_label から確証的になる経路を取り除き、独立性の値にかかわらず常に exploratory_ を付ける。設定を true にしたときに拒否されることを確かめるテストを 1 件加える。 | New |
| R-03 | Minor | configs/future_e2_state_space.yaml > experiment.output_root と configs/future_e1_positive_control.yaml > experiment.output_root（どちらも results/future）。scripts/future/e2_state_space.py の score 分岐（run_kind が dry_run のとき） | GPU の dry_run も results/future 配下に書かれる。隔離されているのは cpu_test（scratch/future_cpu_test）だけである。CLAUDE.md は、試験的な実行を別の出力先に書くよう定めている。results/ は追記専用の記録なので、dry_run の残骸が記録に混ざる。 | dry_run の出力先を scratch 配下（例: scratch/future_dry_run）に変えるか、設定に dry_run 専用の出力先を持たせる。dry_run が results/ 配下に書かないことを確かめるテストを加える。 | New |
| R-04 | Minor | src/affective_empathy_eval/future_runs.py > FutureRun.start（approval_ref の検査 `if not (approval_ref and str(approval_ref).strip())`） | 承認の参照は空でない文字列でありさえすればよい。決定ログや承認の記録と照合していないので、任意の文字列で GPU 実行を開始できる。承認の要件は形式上の確認にとどまる。 | approval_ref を、決定ログなど既存の承認記録の ID と照合する。少なくとも形式（例: 固定の接頭辞と ID の正規表現）を検査し、形式に合わない値を拒否するテストを加える。形式的な検査にとどまることを code-summary.md に明記する。 | New |
| R-05 | Minor | src/affective_empathy_eval/state_space.py > equivalence_verdict（sign_required が真でも r_s や r_ref が渡されないと sign_ok が True のまま）。scripts/future/e1_gate_calibration.py > run_calibration（引数 identity_ok の既定値 True） | 符号の一致が必要な状況なのに値が渡されないと、符号の条件が検査されないまま頑健と判定される。E1 の identity_ok も既定で True なので、呼び出し側が渡し忘れると恒等性の検査を通ったことになる。 | sign_required が真で r_s か r_ref がないときは not_evaluable を返す。identity_ok の既定値を外して必須の引数にする。どちらの経路もテストで確かめる。 | New |
| R-06 | Minor | tests/test_future_prereg.py、tests/test_future_e1.py、tests/test_future_e2.py、tests/test_future_e3.py（計画 §4.4 の比較テスト）。scripts/rebuttal/u0_runs.py が存在する | 計画 §4.4 は、scripts/rebuttal/u0_runs.py が存在する場合に、同じ入力で同じ拒否になることを読み取りだけで比較するテストを求めている。存在するのに、そのテストが新規テストファイルに見当たらない。 | u0_runs を import せずに、拒否条件（既存の出力先、管理ファイルの上書き、承認なしの GPU 実行など）が一致することを読み取りだけで確かめるテストを加える。計画どおり比較を省く場合は、その理由を code-summary.md に記す。 | New |
| R-07 | Minor | src/affective_empathy_eval/state_space.py > bootstrap_median_ci、identifiability_verdict、paired_corr_diff_ci（既定引数 n_boot=1000、seed=42、level=0.95）。configs/future_e2_state_space.yaml > spec.ci、difference_ci、identifiability.bootstrap | ブートストラップの回数・seed・水準が関数の既定引数に直接書かれている。E2 の呼び出しは設定値を渡しているが、既定値が残っているため、設定の外で値が決まる経路がある。NFR で求められた「モデル名・閾値・seed を configs/ に置く」方針から外れる。 | 既定引数を外し、呼び出し側から設定値を必ず渡す。既定値を使う経路が残らないことを確かめるテストを加える。 | New |
| R-08 | Minor | code-summary.md > テスト・検証と「計画からの逸脱・注意」（既存の追跡済みテスト 21 ファイルを ruff format で書式だけ変えたという記述）。tests/test_u0_*.py、tests/test_rebuttal_r2c.py ほか | 要約は 21 の既存テストファイルを書式変更したと書くが、これらは git で追跡されていないため差分で確かめられない。mtime を見ると tests/test_u0_*.py は 11-16 から 11-17 のままで、今回の作業で書き換えられた形跡がない。一方で `ruff format --check tests` は現在 21 ファイルで不一致になっている。記録と実態が合っていない。 | 21 ファイルが作業開始時と同じ内容か著者が確かめる。要約の記述を実態に合わせて直す。今後は既存の未追跡ファイルを整形の対象にしない。 | New |
| R-09 | Minor | configs/models.yaml > scale_3b・scale_7b の qwen と llama（base_revision、instruct_revision） | 追加した revision の値は、ローカルの Hugging Face キャッシュの snapshot から取られている。公式の配布元で同じ値として固定されているかは確かめられていない。E3 は revision の固定を前提にする。 | 各 revision の値を配布元のコミットと照合し、確かめた結果を docs/decision_log.md に追記する（既存行は変えない）。 | New |
| R-10 | Minor | configs/future_e3_scale.yaml > spec.scale_7b_gate（scale_3b_completed、author_approval_ref、gpu_admin_approval_ref）。scripts/future/e3_preflight.py > check_7b_gate | 7B の開始条件は、YAML に空でない値があるかだけを検査する。3B の完了は、results/ablation/scale_3b の manifest や記録と照合していない。自己申告で通ってしまう。 | 3B の完了を、その実行の manifest の存在と完了状態で検査する。難しい場合は、この検査が自己申告の確認にとどまることを code-summary.md に明記する。 | New |

### Validation Tool Results

| Tool | Result | Interpretation |
|---|---|---|
| `.venv/bin/python -m pytest tests/test_future_prereg.py tests/test_future_e1.py tests/test_future_e2.py tests/test_future_e3.py -q` | PASS: 104 passed in 8.05s | 新規テストは全件通る。ただし GPU 経路（build_hf_engine、_load_bundle、score_va81_evaluation など）は実行されていない。 |
| `.venv/bin/python -m ruff check` （future_prereg.py、future_runs.py、state_space.py、scripts/future、tests/test_future_*.py） | PASS: All checks passed! | 静的な指摘はない。 |
| `.venv/bin/python -m ruff format --check`（同じ対象） | PASS: 15 files already formatted | 新規ファイルの書式は揃っている。 |
| `.venv/bin/python -m ruff format --check tests`（参考。全体） | FAIL: 21 files would be reformatted | 既存の未追跡テストの書式不一致。上の Minor の記録との照合に使った。 |

未実行: 既存スイートの全体（`-m 'not slow'`）は今回の再検査では実行していない（code-summary の 878 件合格の記録は未確認）。GPU を使う経路は、指示どおり実行していない。

### Summary

計画の主要な制約（GPU・SLURM の未実行、results/ や likelihood.py の非変更、decision_log の追記のみ、予約語の拒否、「基準の範囲で矛盾なし」と「未確認」だけの判定語）は、コードと差分の両方で確かめられた。主な懸念は二つで、GPU 経路が u0_model を import していること、確証的ラベルの拒否が設定値だけに頼っていることである。どちらも承認前に直すか、code-summary.md に逸脱として記録すべきである。重大な欠陥はなく、判定は READY とする。
