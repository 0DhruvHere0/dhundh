from dhundh.evaluation import verification


def test_unknown_observation_is_never_a_clear_label():
    report= verification.verify_predictions(
        [{"target_time": "2024-01-01T00:00:00Z", "probability": 0.8}],
        {"2024-01-01T00:00:00Z": "unknown"},
    )
    assert report["unknown"]==1
    assert report["fp"]==report["tn"]==0
    assert report["brier_score"] is None


def test_verify_predictions_counts_and_events():
    observations= {
        "2024-01-01T00:00:00Z": "fog",
        "2024-01-01T01:00:00Z": "clear",
        "2024-01-01T02:00:00Z": None,
    }
    predictions= [
        {"target_time": "2024-01-01T00:00:00Z", "probability": 0.9, "threshold": 0.5},
        {"target_time": "2024-01-01T01:00:00Z", "probability": 0.9, "threshold": 0.5},
        {"target_time": "2024-01-01T02:00:00Z", "probability": 0.9, "threshold": 0.5},
        {"target_time": "2024-01-01T03:00:00Z", "probability": 0.2, "threshold": 0.5},
    ]
    report= verification.verify_predictions(predictions, observations)
    assert report["tp"]== 1
    assert report["fp"]== 1
    assert report["tn"]== 0
    assert report["unknown"]== 2
    assert report["precision"]== 0.5
    assert report["recall"]== 1.0
    assert report["event_precision"]== 1.0
    assert report["event_recall"]== 1.0


def test_baseline_uses_issue_time():
    observations= {
        "2024-01-01T00:00:00Z": "fog",
        "2024-01-01T01:00:00Z": "clear",
    }
    predictions= [
        {"issue_time": "2024-01-01T00:00:00Z", "target_time": "2024-01-01T01:00:00Z", "probability": 0.2, "threshold": 0.5},
    ]
    report= verification.verify_predictions(predictions, observations)
    assert report["baseline"]["tp"]== 0
    assert report["baseline"]["fn"]== 0
    assert report["baseline"]["fp"]== 1
    assert report["baseline"]["tn"]== 0


def test_baseline_false_positive_and_false_negative_are_not_swapped():
    observations={
        "2024-01-01T00:00:00Z":"clear",
        "2024-01-01T01:00:00Z":"fog",
    }
    predictions=[
        {"issue_time":"2024-01-01T00:00:00Z","target_time":"2024-01-01T01:00:00Z","probability":0.2,"threshold":0.5},
    ]
    report= verification.verify_predictions(predictions,observations)
    assert report["baseline"]["fn"]== 1
    assert report["baseline"]["fp"]== 0


def test_event_matching_accepts_partial_overlap():
    observations={
        "2024-01-01T01:00:00Z":"fog",
        "2024-01-01T02:00:00Z":"fog",
    }
    predictions=[
        {"target_time":"2024-01-01T00:00:00Z","probability":0.9,"threshold":0.5},
        {"target_time":"2024-01-01T01:00:00Z","probability":0.9,"threshold":0.5},
    ]
    report= verification.verify_predictions(predictions, observations)
    assert report["event_precision"]== 1.0
    assert report["event_recall"]== 1.0


def test_load_fog_observations_missing_is_unknown():
    observations= verification.load_fog_observations("2024-01-01T00:00:00Z", "2024-01-01T23:00:00Z", network= False, cache_dir= None, data= "vsby")
    for key, value in observations.items():
        assert value in ("fog", "clear", None)
