import numpy as np
try:
    import lightgbm as lgb
except Exception:
    lgb= None


def feature_names():
    names= ["t2m", "d2m", "u", "v", "blh", "lcc", "t925", "t850", "dew_point_depression", "relative_humidity", "wind_speed", "boundary_layer_height", "low_cloud_cover", "inversion_strength", "pressure_diff"]
    for var in ["t2m", "d2m", "t850", "t925"]:
        names.append("trend_3h_"+ var)
        names.append("trend_6h_"+ var)
    names.extend(["hour_sin", "hour_cos", "doy_sin", "doy_cos"])
    return names


def row_vector(row):
    vector= []
    for name in feature_names():
        value= row.get(name, None)
        if value is None:
            vector.append(float("nan"))
            continue
        try:
            value= float(value)
        except (TypeError, ValueError):
            vector.append(float("nan"))
            continue
        if value!= value:
            vector.append(float("nan"))
        else:
            vector.append(value)
    return vector


def chronological_split(y, val_fraction= 0.2):
    y= list(y)
    split= max(1, int(len(y)*(1- val_fraction)))
    return list(range(split)), list(range(split, len(y)))


def train_classifier(X, y, n_estimators= 300, learning_rate= 0.05, num_leaves= 15, early_stopping_rounds= 30):
    if lgb is None:
        raise RuntimeError("lightgbm is not available")
    X= np.asarray(X, dtype= "float64")
    y= np.asarray(y)
    params= {"objective": "binary", "learning_rate": learning_rate, "num_leaves": num_leaves, "seed": 42, "verbose": -1}
    if len(np.unique(y))== 2:
        params["is_unbalance"]= True
        params["early_stopping_rounds"]= early_stopping_rounds
    dtrain= lgb.Dataset(X, label= y)
    booster= lgb.train(params, dtrain, num_boost_round= n_estimators)
    return booster
