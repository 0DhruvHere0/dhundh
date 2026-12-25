import datetime as dt

from dhundh.data_processing import observations as obs_pkg
from dhundh.pipelines.metar_audit import build_events
from dhundh.pipelines.metar_audit import classify


def previous_hour_key(key):
    try:
        moment= dt.datetime.strptime(key, "%Y-%m-%dT%H:%M:%SZ")- dt.timedelta(hours= 1)
    except (TypeError, ValueError):
        return None
    return moment.strftime("%Y-%m-%dT%H:00:00Z")


def load_fog_observations(start, end, **kwargs):
    hourly= obs_pkg.load_hourly(start, end, **kwargs)
    fog= {}
    for t, vis in hourly.items():
        fog[t]= classify(vis)
    return fog


def prediction_label(record):
    probability= record.get("probability", None)
    if probability is None:
        return None
    threshold= record.get("threshold", 0.5)
    return 1 if probability>= threshold else 0


def events_match(predicted, observed):
    matched_pred=set()
    matched_observed=set()
    for predicted_index, predicted_event in enumerate(predicted):
        predicted_start= dt.datetime.strptime(predicted_event[0], "%Y-%m-%dT%H:%M:%SZ")
        predicted_end= dt.datetime.strptime(predicted_event[-1], "%Y-%m-%dT%H:%M:%SZ")
        for observed_index, observed_event in enumerate(observed):
            if observed_index in matched_observed:
                continue
            observed_start= dt.datetime.strptime(observed_event[0], "%Y-%m-%dT%H:%M:%SZ")
            observed_end= dt.datetime.strptime(observed_event[-1], "%Y-%m-%dT%H:%M:%SZ")
            if predicted_start<= observed_end and observed_start<= predicted_end:
                matched_pred.add(predicted_index)
                matched_observed.add(observed_index)
                break
    return len(matched_pred), len(matched_observed)


def baseline_label(record, observations):
    target= record.get("target_time", None)
    if not target:
        return None
    previous= previous_hour_key(target)
    if previous is None:
        return None
    label= observations.get(previous, None)
    if label is None:
        return None
    return 1 if label== "fog" else 0


def verify_predictions(predictions, observations):
    tp= fp= fn= tn= unknown= 0
    pred_times= []
    obs_fog_times= []
    baseline_tp= baseline_fp= baseline_fn= baseline_tn= baseline_unknown= 0
    for record in predictions:
        target= record.get("target_time", None)
        y_pred= prediction_label(record)
        actual= observations.get(target, None) if target else None
        base= baseline_label(record, observations)
        if y_pred is None or actual is None:
            unknown+= 1
        else:
            if actual== "fog":
                obs_fog_times.append(target)
            if y_pred== 1:
                pred_times.append(target)
            if actual== "fog" and y_pred== 1:
                tp+= 1
            elif actual!= "fog" and y_pred== 1:
                fp+= 1
            elif actual== "fog" and y_pred== 0:
                fn+= 1
            else:
                tn+= 1
        if base is None or actual is None:
            baseline_unknown+= 1
        else:
            actual_fog= 1 if actual== "fog" else 0
            if base== 1 and actual_fog== 1:
                baseline_tp+= 1
            elif base== 1 and actual_fog== 0:
                baseline_fp+= 1
            elif base== 0 and actual_fog== 1:
                baseline_fn+= 1
            else:
                baseline_tn+= 1
    pred_events= build_events(pred_times)
    obs_events= build_events(obs_fog_times)
    matched_predicted, matched_observed= events_match(pred_events, obs_events)
    event_precision= matched_predicted/len(pred_events) if pred_events else None
    event_recall= matched_observed/len(obs_events) if obs_events else None
    total= tp+ fp+ fn+ tn
    precision= tp/(tp+ fp) if (tp+ fp) else None
    recall= tp/(tp+ fn) if (tp+ fn) else None
    far= fp/(fp+ fn) if (fp+ fn) else 0.0
    baseline_total= baseline_tp+ baseline_fp+ baseline_fn+ baseline_tn
    baseline_precision= baseline_tp/(baseline_tp+ baseline_fp) if (baseline_tp+ baseline_fp) else None
    baseline_recall= baseline_tp/(baseline_tp+ baseline_fn) if (baseline_tp+ baseline_fn) else None
    return {
        "n": total+ unknown,
        "tp": tp,
        "fp": fp,
        "fn": fn,
        "tn": tn,
        "unknown": unknown,
        "precision": precision,
        "recall": recall,
        "false_alarm_rate": far,
        "event_precision": event_precision,
        "event_recall": event_recall,
        "baseline": {
            "tp": baseline_tp,
            "fp": baseline_fp,
            "fn": baseline_fn,
            "tn": baseline_tn,
            "unknown": baseline_unknown,
            "precision": baseline_precision,
            "recall": baseline_recall,
        },
    }
