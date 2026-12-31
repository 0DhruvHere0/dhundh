import pytest

from dhundh.evaluation import metrics

def test_precision_recall_area_and_false_alarm_ratio():
    assert metrics.pr_auc([1, 0, 1], [0.9, 0.8, 0.7])== pytest.approx(5/6)
    assert metrics.pr_auc([1, 0], [0.5, 0.5])== 0.5
    assert metrics.false_alarm_rate([1, 0, 1], [1, 1, 0])== 0.5
    assert metrics.false_alarm_rate([0], [0]) is None
from dhundh.evaluation import pipeline


def test_metrics_on_perfect_separation():
    y_true= [0, 0, 1, 1]
    y_proba= [0.1, 0.2, 0.8, 0.9]
    assert metrics.precision(y_true, [0, 0, 1, 1])== 1.0
    assert metrics.recall(y_true, [0, 0, 1, 1])== 1.0
    assert metrics.false_alarm_rate(y_true, [0, 0, 1, 1])== 0.0
    assert metrics.pr_auc(y_true, y_proba)== 1.0
    assert abs(metrics.brier_score(y_true, y_proba)- 0.025)< 1e-9


def test_event_counting_with_gap_rule():
    records= [
        {"target": "2024-01-01T00:00:00Z", "fog": 1, "probability": 0.9},
        {"target": "2024-01-01T01:00:00Z", "fog": 0, "probability": 0.2},
        {"target": "2024-01-01T02:00:00Z", "fog": 1, "probability": 0.8},
        {"target": "2024-01-01T03:00:00Z", "fog": 1, "probability": 0.7},
        {"target": "2024-01-01T08:00:00Z", "fog": 1, "probability": 0.6},
    ]
    report= pipeline.evaluate_records(records)
    assert report["n_records"]== 5
    assert report["fog_event_count"]== 2
    assert report["fog_events"][0]== ["2024-01-01T00:00:00Z", "2024-01-01T02:00:00Z", "2024-01-01T03:00:00Z"]
    assert report["fog_events"][1]== ["2024-01-01T08:00:00Z"]


def test_bootstrap_ci_by_days():
    records= []
    for day in ["2024-01-01", "2024-01-02"]:
        for hour in range(4):
            records.append({"target": f"{day}T{hour:02d}:00:00Z", "fog": hour% 2, "probability": 0.9 if hour% 2 else 0.1})
    ci= pipeline.bootstrap_days(records, metric= "pr_auc", n_bootstrap= 50, seed= 1)
    assert ci is not None
    assert ci["metric"]== "pr_auc"
    assert ci["ci"][0] <= ci["ci"][1]


def test_compare_input_distributions():
    frame_a= {"d1": {"t2m": 10.0, "t925": 900.0}, "d2": {"t2m": 12.0, "t925": 890.0}}
    frame_b= {"d1": {"t2m": 20.0, "t925": 910.0}, "d2": {"t2m": 22.0, "t925": 920.0}}
    summary= pipeline.compare_input_distributions(frame_a, frame_b, ["t2m", "t925"])
    assert summary["t2m"]["comparable"] is True
    assert summary["t2m"]["mean_a"]== 11.0
    assert summary["t2m"]["mean_b"]== 21.0


def test_bootstrap_records_use_target_day_and_preserve_zero_threshold():
    import pandas as pd
    from scripts.evaluate_models import _records
    frame= pd.DataFrame([{"time": "2024-01-01T18:00:00Z", "valid_time": "2024-01-02T06:00:00Z", "label": 0}])
    records, warnings= _records(frame, [0.1], 0.0)
    assert records[0]["target"]== "2024-01-02T06:00:00Z"
    assert warnings== [1]
