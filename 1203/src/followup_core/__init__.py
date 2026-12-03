"""1203 次期研究（B→A→C）共通基盤パッケージ。"""

from followup_core.freegen import (
    FreeGenSummary,
    SampledRatingItem,
    deterministic_seed_from_stimulus,
    parse_va_json_response,
    sample_ratings,
)
from followup_core.hooks import (
    FollowupHookContext,
    InterventionOp,
    LinearMap,
    full_replace,
    subspace_ablate,
    subspace_interchange,
    validate_orthonormal_basis,
)
from followup_core.paths import (
    DEFAULT_PROTECT_ROOTS,
    EMO2_ROOT,
    FOLLOWUP_ROOT,
    ICLR_SUBMITTED_ROOT,
    POST_ICLR_ROOT,
    ensure_post_iclr_imports,
)
from followup_core.readout import (
    DIGITS_1_TO_9,
    DigitReadout,
    DigitTokenizationError,
    arousal_after_generated_v,
    build_va_prefix,
    compute_digit_readout_from_logits,
    digit_distribution,
    joint81_expected,
    verify_pre_axis_position,
    verify_single_token_digits,
)
from followup_core.runner import (
    FollowupRun,
    file_sha256,
    make_run_id,
    take_followup_protection_digest,
    verify_prereg_hash,
)
from followup_core.sign import fix_sign_from_discovery, load_and_verify_sign
from followup_core.sites import MODEL_TO_G8_CONFIG, SiteSpec, resolve_site
from followup_core.stats import (
    classify_transfer_hypothesis,
    equivalence_test,
    ratio_ci,
    slope_beta,
)

__all__ = [
    "DEFAULT_PROTECT_ROOTS",
    "DIGITS_1_TO_9",
    "DigitReadout",
    "DigitTokenizationError",
    "EMO2_ROOT",
    "FOLLOWUP_ROOT",
    "FollowupHookContext",
    "FollowupRun",
    "FreeGenSummary",
    "ICLR_SUBMITTED_ROOT",
    "InterventionOp",
    "LinearMap",
    "MODEL_TO_G8_CONFIG",
    "POST_ICLR_ROOT",
    "SampledRatingItem",
    "SiteSpec",
    "arousal_after_generated_v",
    "build_va_prefix",
    "classify_transfer_hypothesis",
    "compute_digit_readout_from_logits",
    "deterministic_seed_from_stimulus",
    "digit_distribution",
    "ensure_post_iclr_imports",
    "equivalence_test",
    "file_sha256",
    "fix_sign_from_discovery",
    "full_replace",
    "joint81_expected",
    "load_and_verify_sign",
    "make_run_id",
    "parse_va_json_response",
    "ratio_ci",
    "resolve_site",
    "sample_ratings",
    "slope_beta",
    "subspace_ablate",
    "subspace_interchange",
    "take_followup_protection_digest",
    "validate_orthonormal_basis",
    "verify_pre_axis_position",
    "verify_prereg_hash",
    "verify_single_token_digits",
]
