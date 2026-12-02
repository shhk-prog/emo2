# 共通設定（source して使う）。このファイルは何も実行しない。
REPO=/mnt/nas/home/hiromi/src/emo2
RUNROOT=${RUNROOT:-$REPO/docs/jp_paper_revision/gpu_verification_runs/rq3_6ce8318_20261115}
COMMIT=6ce8318
PY=$REPO/.venv/bin/python
MODEL_ID=Qwen/Qwen2.5-1.5B-Instruct
MODEL_REV=989aa7980e4cf806f80c7fef2b1adb7bc71aa306
DATA_SHA256=192b57bbb0dc27e55ac2263cbf6c1f902be59e692e278a98c2153d22a6e4f6ce
SEED=42
HERE_SCRIPTS=$REPO/docs/jp_paper_revision/gpu_verification_runs/scripts
