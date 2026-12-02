# Cross-Unit Traceability: G2〜G5

`aidlc engine sensor-traceability --stage build-and-test` の出力に基づく。

**判定: PASS**(ID 31 件。未カバー: 0 件)

| ID | カバー | 実装した Unit とファイル |
|---|---|---|
| FR1.1 | ○ | u1-g2-positive-control: scripts/rebuttal/g2_positive_control.py |
| FR1.2 | ○ | u1-g2-positive-control: scripts/rebuttal/g2_positive_control.py |
| FR1.3 | ○ | u1-g2-positive-control: scripts/rebuttal/g2_positive_control.py |
| FR1.4 | ○ | u1-g2-positive-control: scripts/rebuttal/g2_positive_control.py |
| FR1.5 | ○ | u1-g2-positive-control: scripts/rebuttal/g2_positive_control.py |
| FR2.1 | ○ | u0-common-foundation: scripts/rebuttal/u0_split.py; u2-g3-independent-evaluation: scripts/rebuttal/g3_independent_gate.py |
| FR2.2 | ○ | u2-g3-independent-evaluation: scripts/rebuttal/g3_independent_gate.py |
| FR2.3 | ○ | u2-g3-independent-evaluation: scripts/rebuttal/g3_independent_gate.py |
| FR2.4 | ○ | u2-g3-independent-evaluation: scripts/rebuttal/g3_independent_gate.py |
| FR2.5 | ○ | u2-g3-independent-evaluation: scripts/rebuttal/g3_independent_gate.py |
| FR2.6 | ○ | u2-g3-independent-evaluation: scripts/rebuttal/g3_independent_gate.py |
| FR3.1 | ○ | u3-g4-free-generation: scripts/rebuttal/g4_free_generation.py |
| FR3.2 | ○ | u3-g4-free-generation: scripts/rebuttal/g4_free_generation.py |
| FR3.3 | ○ | u3-g4-free-generation: scripts/rebuttal/g4_free_generation.py |
| FR4.1 | ○ | u4-g5-e4-redesign: scripts/rebuttal/g5_e4_redesign.py |
| FR4.2 | ○ | u4-g5-e4-redesign: scripts/rebuttal/g5_e4_redesign.py |
| FR4.3 | ○ | u4-g5-e4-redesign: scripts/rebuttal/g5_e4_redesign.py |
| FR5.1 | ○ | u0-common-foundation: scripts/rebuttal/u0_runs.py |
| FR5.2 | ○ | u0-common-foundation: scripts/rebuttal/u0_runs.py |
| FR5.3 | ○ | u0-common-foundation: tests/test_rebuttal_g1.py |
| FR5.4 | ○ | u0-common-foundation: scripts/rebuttal/u0_gates.py; u1-g2-positive-control: scripts/rebuttal/g2_positive_control.py; u2-g3-independent-evaluation: scripts/rebuttal/g3_independent_gate.py |
| FR5.5 | ○ | u0-common-foundation: scripts/rebuttal/u0_gates.py |
| FR5.6 | ○ | u0-common-foundation: scripts/rebuttal/u0_config.py; u1-g2-positive-control: scripts/rebuttal/g2_positive_control.py; u2-g3-independent-evaluation: scripts/rebuttal/g3_independent_gate.py; u3-g4-free-generation: scripts/rebuttal/g4_free_generation.py; u4-g5-e4-redesign: scripts/rebuttal/g5_e4_redesign.py |
| FR5.7 | ○ | u0-common-foundation: scripts/rebuttal/u0_gates.py |
| FR5.8 | ○ | u0-common-foundation: scripts/rebuttal/u0_stats.py; u1-g2-positive-control: scripts/rebuttal/g2_positive_control.py; u2-g3-independent-evaluation: scripts/rebuttal/g3_independent_gate.py; u3-g4-free-generation: scripts/rebuttal/g4_free_generation.py; u4-g5-e4-redesign: scripts/rebuttal/g5_e4_redesign.py |
| NFR1 | ○ | u0-common-foundation: NFR1.1; u0-common-foundation: NFR1.2; u0-common-foundation: NFR1.3; u0-common-foundation: NFR1.4; u0-common-foundation: NFR1.5; u0-common-foundation: NFR1.6; u1-g2-positive-control: NFR1.1; u1-g2-positive-control: NFR1.6; u1-g2-positive-control: NFR1.11; u2-g3-independent-evaluation: NFR1.1; u2-g3-independent-evaluation: NFR1.6; u2-g3-independent-evaluation: NFR1.21; u3-g4-free-generation: NFR1.1; u3-g4-free-generation: NFR1.6; u3-g4-free-generation: NFR1.31; u3-g4-free-generation: NFR1.32; u4-g5-e4-redesign: NFR1.1; u4-g5-e4-redesign: NFR1.6 |
| NFR2 | ○ | u0-common-foundation: NFR2.1; u0-common-foundation: NFR2.7; u0-common-foundation: NFR2.2; u0-common-foundation: NFR2.3; u0-common-foundation: NFR2.4; u0-common-foundation: NFR2.5; u0-common-foundation: NFR2.6; u0-common-foundation: NFR2.8; u0-common-foundation: NFR2.9; u1-g2-positive-control: NFR2.11; u1-g2-positive-control: NFR2.12; u1-g2-positive-control: NFR2.13; u1-g2-positive-control: NFR2.3; u1-g2-positive-control: NFR2.7; u1-g2-positive-control: NFR2.1; u1-g2-positive-control: NFR2.9; u2-g3-independent-evaluation: NFR2.23; u2-g3-independent-evaluation: NFR2.24; u2-g3-independent-evaluation: NFR2.3; u2-g3-independent-evaluation: NFR2.7; u2-g3-independent-evaluation: NFR2.1; u2-g3-independent-evaluation: NFR2.9; u2-g3-independent-evaluation: NFR2.21; u2-g3-independent-evaluation: NFR2.22; u2-g3-independent-evaluation: NFR2.8; u3-g4-free-generation: NFR2.1; u3-g4-free-generation: NFR2.6; u4-g5-e4-redesign: NFR2.43; u4-g5-e4-redesign: NFR2.44; u4-g5-e4-redesign: NFR2.3; u4-g5-e4-redesign: NFR2.7; u4-g5-e4-redesign: NFR2.1; u4-g5-e4-redesign: NFR2.6; u4-g5-e4-redesign: NFR2.41; u4-g5-e4-redesign: NFR2.42; u4-g5-e4-redesign: NFR2.8 |
| NFR3 | ○ | u0-common-foundation: NFR3.1; u0-common-foundation: NFR3.2; u0-common-foundation: NFR3.3; u0-common-foundation: NFR3.4; u0-common-foundation: NFR3.5; u1-g2-positive-control: NFR3.12; u1-g2-positive-control: NFR3.1; u1-g2-positive-control: NFR3.5; u1-g2-positive-control: NFR3.11; u2-g3-independent-evaluation: NFR3.21; u2-g3-independent-evaluation: NFR3.1; u2-g3-independent-evaluation: NFR3.5; u3-g4-free-generation: NFR3.1; u3-g4-free-generation: NFR3.5; u3-g4-free-generation: NFR3.31; u4-g5-e4-redesign: NFR3.42; u4-g5-e4-redesign: NFR3.1; u4-g5-e4-redesign: NFR3.5; u4-g5-e4-redesign: NFR3.41 |
| NFR4 | ○ | u0-common-foundation: NFR4.1; u0-common-foundation: NFR4.2; u0-common-foundation: NFR4.3; u0-common-foundation: NFR4.4; u0-common-foundation: NFR4.5; u0-common-foundation: NFR4.6; u1-g2-positive-control: NFR4.11; u1-g2-positive-control: NFR4.12; u1-g2-positive-control: NFR4.1; u1-g2-positive-control: NFR4.6; u2-g3-independent-evaluation: NFR4.21; u2-g3-independent-evaluation: NFR4.22; u2-g3-independent-evaluation: NFR4.1; u2-g3-independent-evaluation: NFR4.6; u3-g4-free-generation: NFR4.1; u3-g4-free-generation: NFR4.6; u3-g4-free-generation: NFR4.31; u4-g5-e4-redesign: NFR4.41; u4-g5-e4-redesign: NFR4.1; u4-g5-e4-redesign: NFR4.6 |
| NFR5 | ○ | u0-common-foundation: NFR5.1; u0-common-foundation: NFR5.2; u0-common-foundation: NFR5.3; u0-common-foundation: NFR5.4; u0-common-foundation: NFR5.5; u1-g2-positive-control: NFR5.1; u1-g2-positive-control: NFR5.5; u1-g2-positive-control: NFR5.11; u2-g3-independent-evaluation: NFR5.1; u2-g3-independent-evaluation: NFR5.5; u2-g3-independent-evaluation: NFR5.21; u3-g4-free-generation: NFR5.1; u3-g4-free-generation: NFR5.5; u3-g4-free-generation: NFR5.31; u4-g5-e4-redesign: NFR5.1; u4-g5-e4-redesign: NFR5.5; u4-g5-e4-redesign: NFR5.41 |
| NFR6 | ○ | u0-common-foundation: NFR6.1; u0-common-foundation: NFR6.2; u1-g2-positive-control: NFR6.1; u1-g2-positive-control: NFR6.2; u2-g3-independent-evaluation: NFR6.1; u2-g3-independent-evaluation: NFR6.2; u3-g4-free-generation: NFR6.1; u3-g4-free-generation: NFR6.2; u4-g5-e4-redesign: NFR6.1; u4-g5-e4-redesign: NFR6.2 |
