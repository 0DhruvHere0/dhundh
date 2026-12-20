import random
from datetime import date
from dhundh.pipelines.metar_audit import build_events
from dhundh.evaluation import metrics


def record_target(record):
    target= record.get("target", None)
    if not target or len(target)< 10:
        return None
    return target


def is_fog(record):
    return 1 if bool(record.get("fog", 0)) else 0


def ground_truth_events(y_true, targets):
    fog_times= [t for t, y in zip(targets, y_true) if y== 1]
    fog_times= sorted(fog_times)
    return build_events(fog_times)


def evaluate_records(records, test_winter=None):
    records= [r for r in records if record_target(r) is not None]
    if test_winter is not None:
        records= [r for r in records if r["target"][:8]!= test_winter]
    y_true= [is_fog(r) for r in records]
    y_proba= [float(r.get("probability", 0.5)) for r in records]
    targets= [r["target"] for r in records]
    y_pred= [1 if p>= 0.5 else 0 for p in y_proba]
    report= {
        "n_records": len(records),
        "precision": metrics.precision(y_true, y_pred),
        "recall": metrics.recall(y_true, y_pred),
        "false_alarm_rate": metrics.false_alarm_rate(y_true, y_pred),
        "pr_auc": metrics.pr_auc(y_true, y_proba),
        "brier_score": metrics.brier_score(y_true, y_proba),
        "fog_event_count": len(ground_truth_events(y_true, targets)),
        "fog_events": ground_truth_events(y_true, targets),
    }
    return report


def bootstrap_days(records, metric="pr_auc", n_bootstrap= 200, seed= 42):
    by_day= {}
    for r in records:
        target= record_target(r)
        if target is None:
            continue
        by_day.setdefault(target[:10], []).append(r)
    days= sorted(by_day.keys())
    if not days:
        return None
    rng= random.Random(seed)
    values= []
    for _ in range(n_bootstrap):
        sample_days= [days[rng.randrange(len(days))] for _ in range(len(days))]
        sample= [r for d in sample_days for r in by_day[d]]
        if metric=="pr_auc":
            y_true= [is_fog(r) for r in sample]
            y_proba= [float(r.get("probability", 0.5)) for r in sample]
            value= metrics.pr_auc(y_true, y_proba)
        else:
            value= None
        if value is not None:
            values.append(value)
    if not values:
        return None
    values.sort()
    lo= values[int(0.025* len(values))]
    hi= values[min(len(values)- 1, int(0.975* len(values)))]
    return {"metric": metric, "ci": [lo, hi]}


def compare_input_distributions(frames_a, frames_b, variables):
    summary= {}
    for var in variables:
        values_a= _values_for_var(frames_a, var)
        values_b= _values_for_var(frames_b, var)
        if not values_a or not values_b:
            summary[var]= {"comparable": False}
            continue
        summary[var]= {
            "comparable": True,
            "n_a": len(values_a),
            "n_b": len(values_b),
            "mean_a": sum(values_a)/ len(values_a),
            "mean_b": sum(values_b)/ len(values_b),
        }
    return summary


def _values_for_var(frame, var):
    values= []
    for data in frame.values():
        if isinstance(data, dict):
            value= data.get(var, None)
        else:
            value= None
        if value is not None:
            try:
                values.append(float(value))
            except (TypeError, ValueError):
                continue
    return values
