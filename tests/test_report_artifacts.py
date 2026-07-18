from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def test_core_report_artifacts_exist():
    required = [
        "reports/domain_router_evaluation_report.md",
        "reports/candidate_generation_full_report.md",
        "reports/recommender_improvement_master_report.md",
        "reports/stabilization_plan.md",
    ]
    missing = [path for path in required if not (ROOT / path).exists()]
    assert not missing, f"Missing report artifacts: {missing}"


def test_core_evaluation_json_artifacts_exist():
    required = [
        "models/evaluation_domain_router_results.json",
        "models/evaluation_candidate_generation_full.json",
    ]
    missing = [path for path in required if not (ROOT / path).exists()]
    assert not missing, f"Missing evaluation JSON artifacts: {missing}"
