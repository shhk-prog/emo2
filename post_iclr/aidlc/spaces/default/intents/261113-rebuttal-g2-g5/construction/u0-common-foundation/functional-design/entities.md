# Entities: U0 共通基盤

技術に依存しない設計です（コードは書きません）。出典は `requirements`（FR2.1、FR5.1〜FR5.8、NFR1、NFR3〜NFR5）、`contract-summary`（C1〜C5）、`functional-design-questions.md`（Q1〜Q6）です。

```yaml
entities:
  - name: Run
    description: 1 回の実験の実行。出力先ディレクトリ 1 つに対応する
    attributes:
      - {name: run_id, type: string, required: true, unique: true, constraints: "自動生成か手動指定。パターンは contract C1"}
      - {name: analysis, type: string, required: true}
      - {name: experiment_id, type: enum, required: true, allowed: [g2, g3, g4, g5, u0_check]}
      - {name: run_kind, type: enum, required: true, allowed: [dry_run, production, cpu_test]}
      - {name: output_dir, type: path, required: true, unique: true}
    relationships:
      - {to: StartRecord, cardinality: "1..1", direction: has}
      - {to: Manifest, cardinality: "0..1", direction: has, note: "異常終了では存在しない"}
      - {to: ProtectionCheck, cardinality: "1..1", direction: has}
      - {to: ApprovalRecord, cardinality: "0..1", direction: has, note: "cpu_test では不要"}
      - {to: SplitRecord, cardinality: "0..1", direction: uses}
  - name: StartRecord
    description: 開始時に 1 度だけ作る manifest.start.json。未完了の判定に使う
    attributes:
      - {name: manifest_schema_version, type: integer, required: true, default: 2}
      - {name: run_id, type: string, required: true}
      - {name: started_at, type: timestamp, required: true}
      - {name: command, type: list_of_string, required: true}
      - {name: code_state, type: CodeState, required: true}
      - {name: environment, type: Environment, required: true}
      - {name: approval, type: ApprovalRecord, required: false}
      - {name: inputs_sha256, type: map_path_to_sha256, required: true}
      - {name: protection_before, type: ProtectionDigest, required: true}
      - {name: spec_ref, type: FileRef, required: false}
  - name: Manifest
    description: 終了時に 1 度だけ作る manifest.json（v2）。v1 の項目の意味は変えず項目を加える
    attributes:
      - {name: status, type: enum, required: true, allowed: [completed, failed], note: "v1 の項目。拡張しない"}
      - {name: execution_status, type: enum, required: true, allowed: [success, failed], note: "status と対応"}
      - {name: error, type: string, required: false}
      - {name: finished_at, type: timestamp, required: true}
      - {name: outputs_sha256, type: map_path_to_sha256, required: true}
      - {name: protection, type: ProtectionCheck, required: true}
      - {name: negative_result_saved, type: boolean, required: true}
      - {name: v1_fields, type: "contract C2 の v1_fields_unchanged", required: true}
      - {name: start_record_sha256, type: sha256, required: true, note: "同じ run の StartRecord との対応"}
  - name: CodeState
    description: 実験に使ったコードと設定の記録
    attributes:
      - {name: git_sha, type: string, required: true}
      - {name: git_diff_sha256, type: sha256, required: true, note: "git diff HEAD --binary のハッシュ。未追跡ファイルは含まれない"}
      - {name: git_dirty_paths, type: list_of_string, required: true}
      - {name: entrypoint, type: path, required: true}
      - {name: code_files, type: list_of_CodeFile, required: true}
      - {name: code_bundle_sha256, type: sha256, required: true}
      - {name: library_versions, type: map_string_string, required: true, note: "torch, transformers, numpy, scipy, pandas"}
  - name: CodeFile
    description: 記録するコード・設定・仕様・分割ファイル 1 つ
    attributes:
      - {name: path, type: path, required: true, unique: true}
      - {name: sha256, type: sha256, required: true}
      - {name: git_status, type: enum, required: true, allowed: [tracked_clean, tracked_modified, untracked, unknown]}
      - {name: role, type: enum, required: true, allowed: [entrypoint, python_module, config, spec, split_file]}
    constraints: "git_status が untracked のファイルは必ず sha256 を持つ"
  - name: Environment
    attributes:
      - {name: python, type: string, required: true}
      - {name: platform, type: string, required: true}
      - {name: host, type: string, required: true}
      - {name: torch, type: string, required: false}
      - {name: cuda_runtime, type: string, required: false}
      - {name: driver, type: string, required: false}
      - {name: gpus, type: list_of_Gpu, required: true, note: "cpu_test は空"}
      - {name: slurm, type: SlurmAllocation, required: true}
  - name: SlurmAllocation
    attributes:
      - {name: job_id, type: string, required: false}
      - {name: partition, type: string, required: false}
      - {name: node, type: string, required: false}
  - name: SplitRecord
    description: Discovery/Confirmation の分割（split.json）
    attributes:
      - {name: seed, type: integer, required: true}
      - {name: unit_of_split, type: enum, required: true, allowed: [pair_id]}
      - {name: ratio, type: pair_of_float, required: true, default: [0.5, 0.5]}
      - {name: discovery_pair_ids_sha256, type: sha256, required: true}
      - {name: confirmation_pair_ids_sha256, type: sha256, required: true}
      - {name: n_discovery, type: integer, required: true, min: 1}
      - {name: n_confirmation, type: integer, required: true, min: 1}
      - {name: disjoint_verified, type: boolean, required: true}
      - {name: source_dataset, type: FileRef, required: true}
      - {name: prior_usage_review, type: FileRef, required: true}
    constraints: ["discovery と confirmation の pair_id 集合は互いに素", "和集合はデータの pair_id 全体に一致する"]
  - name: ApprovalRecord
    description: GPU 実行の承認の「記録」。承認そのものではない
    attributes:
      - {name: kind, type: enum, required: true, allowed: [dry_run, production]}
      - {name: ref, type: string, required: true}
      - {name: approved_at, type: timestamp, required: false}
      - {name: recorded_at, type: timestamp, required: true}
      - {name: run_id, type: string, required: true}
      - {name: conditions, type: map, required: true, note: "コマンド、device、GPU、SLURM ジョブ ID"}
  - name: ProtectionDigest
    description: 保護対象の状態の 2 段階のダイジェスト
    attributes:
      - {name: listing_digest, type: sha256, required: true, note: "相対パス、サイズ、更新時刻 ns の一覧"}
      - {name: content_hashes, type: map_path_to_sha256, required: true, note: "重要な小ファイルと、run の入力に宣言した全ファイル"}
      - {name: roots, type: list_of_path, required: true}
      - {name: symlinks_followed, type: boolean, required: true, default: false}
  - name: ProtectionCheck
    attributes:
      - {name: before, type: ProtectionDigest, required: true}
      - {name: after, type: ProtectionDigest, required: true}
      - {name: unchanged, type: boolean, required: true}
      - {name: metadata_only_changes, type: list_of_path, required: true}
      - {name: content_mismatches, type: list_of_path, required: true}
      - {name: excluded, type: list_of_path, required: true, note: "この run の出力先と現在の Intent の作業文書"}
  - name: FileRef
    attributes:
      - {name: path, type: path, required: true}
      - {name: sha256, type: sha256, required: true}
```

## 概要

実行（Run）は、開始記録（StartRecord）と、終了時の記録（Manifest）の 2 つのファイルで表します。Manifest がなく StartRecord だけがある Run は「未完了」で、成功結果として使いません。コードの状態、環境、分割、承認、保護の確認は、StartRecord と Manifest に共通の部品として持ちます。

## Assumptions & Open Questions

- `StartRecord`（`manifest.start.json`）は契約 C2 への追加（`contract-summary.md` の「契約の変更の記録」）。
- ライブラリのバージョンを記録する対象の一覧（torch、transformers、numpy、scipy、pandas）は、Q3 の回答による。追加が必要になれば、項目の追加として扱う。
