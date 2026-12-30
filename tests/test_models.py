import numpy as np
import dhundh.models.lgbm as lgbm
from dhundh.models import calibration
from dhundh.models import registry


def test_feature_names_cover_frame_keys():
    row= {"time": "2024-01-01T00:00:00Z"}
    names= lgbm.feature_names()
    assert len(names)== len(set(names))
    for var in ["t2m", "d2m", "u", "v", "blh", "lcc", "t925", "t850", "dew_point_depression", "relative_humidity", "wind_speed", "boundary_layer_height", "low_cloud_cover", "inversion_strength", "pressure_diff"]:
        assert var in names
    for var in ["t2m", "d2m", "t850", "t925"]:
        assert "trend_3h_"+ var in names
        assert "trend_6h_"+ var in names
    for name in ["hour_sin", "hour_cos", "doy_sin", "doy_cos"]:
        assert name in names


def test_row_vector_maps_missing_to_nan():
    row= {"time": "2024-01-01T00:00:00Z", "t2m": 10.0, "d2m": None, "u": None, "v": None, "blh": None, "lcc": None, "t925": None, "t850": None, "dew_point_depression": None, "relative_humidity": None, "wind_speed": None, "boundary_layer_height": None, "low_cloud_cover": None, "inversion_strength": None, "pressure_diff": None, "hour_sin": 0.0, "hour_cos": 1.0, "doy_sin": 0.0, "doy_cos": 1.0}
    for var in ["t2m"]:
        row[var]= 10.0
    vector= lgbm.row_vector(row)
    assert len(vector)== len(lgbm.feature_names())
    assert vector[0]== 10.0
    assert np.isnan(vector[1])


def test_chronological_split():
    y= [0, 0, 1, 1, 0]
    train, val= lgbm.chronological_split(y)
    assert train== [0, 1, 2, 3]
    assert val== [4]


def test_isotonic_calibration_is_monotonic():
    y_true= [0, 0, 1, 1]
    y_proba= [0.1, 0.2, 0.8, 0.9]
    out= calibration.isotonic_calibration(y_true, y_proba)
    assert out== sorted(out)
    assert out[0]<= out[1]<= out[2]<= out[3]


def test_isotonic_calibrator_can_be_applied_to_new_probability():
    calibrator= calibration.fit_isotonic([0, 0, 1, 1], [0.1, 0.2, 0.8, 0.9])
    assert calibration.apply_isotonic(calibrator, 0.85)== 1.0

def test_isotonic_pools_labels_and_tied_probabilities():
    calibrator= calibration.fit_isotonic([1, 0, 0, 1], [0.1, 0.1, 0.2, 0.9])
    assert calibration.apply_isotonic(calibrator, 0.1)== 1/3
    assert calibration.apply_isotonic(calibrator, 0.2)== 1/3
    assert calibration.apply_isotonic(calibrator, 0.9)== 1.0


def test_select_threshold():
    y_true= [0, 0, 1, 1]
    y_proba= [0.1, 0.2, 0.8, 0.9]
    threshold= calibration.select_threshold(y_true, y_proba)
    assert 0.2< threshold <= 0.8


def test_run_training_with_mocked_classifier(monkeypatch, tmp_path):
    import scripts.train_models as train_script
    class FakeBooster:
        def predict(self, X):
            return [0.9]
        def save_model(self, path):
            with open(path, "w") as f:
                f.write("fake")
    monkeypatch.setattr(train_script.lgbm, "train_classifier", lambda X, y, **kwargs: FakeBooster())
    frame= {
        "2024-01-01T00:00:00Z": {"t2m": 10.0, "d2m": 5.0, "u": 1.0, "v": 1.0, "blh": 500.0, "lcc": 2.0, "t925": 900.0, "t850": 850.0},
        "2024-01-01T01:00:00Z": {"t2m": 11.0, "d2m": 6.0, "u": 1.0, "v": 1.0, "blh": 510.0, "lcc": 2.0, "t925": 899.0, "t850": 851.0},
        "2024-01-01T02:00:00Z": {"t2m": 12.0, "d2m": 7.0, "u": 1.0, "v": 1.0, "blh": 520.0, "lcc": 2.0, "t925": 898.0, "t850": 852.0},
    }
    vis= {"2024-01-01T01:00:00Z": 500.0, "2024-01-01T02:00:00Z": 2000.0, "2024-01-01T03:00:00Z": 500.0}
    models= train_script.run_training(frame, vis, horizons= (1,), output_dir= str(tmp_path))
    assert 1 in models
    assert models[1]["threshold"] is not None
    assert models[1]["calibrated"] is True
