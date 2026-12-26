import pandas as pd

from dhundh.evaluation import metrics
from dhundh.models.experiment import split_by_winter
from dhundh.models.experiment import winter_start

def test_winter_start_groups_january_with_previous_year():
    assert winter_start("2023-01-15T00:00:00Z")== 2022
    assert winter_start("2023-11-15T00:00:00Z")== 2023

def test_winter_split_is_chronological_and_disjoint():
    frame= pd.DataFrame({"time": ["2021-12-01T00:00:00Z", "2022-01-01T00:00:00Z", "2022-12-01T00:00:00Z", "2023-01-01T00:00:00Z", "2023-12-01T00:00:00Z", "2024-01-01T00:00:00Z"]})
    train, validation, test= split_by_winter(frame)
    assert len(train)== 2
    assert len(validation)== 2
    assert len(test)== 2
    assert set(train["time"]).isdisjoint(validation["time"])
    assert set(validation["time"]).isdisjoint(test["time"])

def test_evaluate_includes_confusion_and_reliability():
    report= metrics.evaluate([0, 0, 1, 1], [0.1, 0.4, 0.6, 0.9], 0.5)
    assert report["confusion_matrix"]== {"true_positive": 2, "false_positive": 0, "false_negative": 0, "true_negative": 2}
    assert report["pr_auc"]== 1.0
    assert report["reliability"]
