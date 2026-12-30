def _pairs(y_true, y_pred=None, y_proba=None):
    if y_pred is None:
        y_pred= [1 if p>= 0.5 else 0 for p in y_proba]
    return [(1 if bool(a) else 0, 1 if bool(b) else 0) for a, b in zip(y_true, y_pred)]


def precision(y_true, y_pred=None, y_proba=None):
    pairs= _pairs(y_true, y_pred, y_proba)
    tp= sum(1 for a, b in pairs if a== 1 and b== 1)
    fp= sum(1 for a, b in pairs if a== 0 and b== 1)
    if tp+ fp== 0:
        return None
    return tp/(tp+ fp)


def recall(y_true, y_pred=None, y_proba=None):
    pairs= _pairs(y_true, y_pred, y_proba)
    tp= sum(1 for a, b in pairs if a== 1 and b== 1)
    fn= sum(1 for a, b in pairs if a== 1 and b== 0)
    if tp+ fn== 0:
        return None
    return tp/(tp+ fn)


def false_alarm_rate(y_true, y_pred=None, y_proba=None):
    pairs= _pairs(y_true, y_pred, y_proba)
    fp= sum(1 for a, b in pairs if a== 0 and b== 1)
    tp= sum(1 for a, b in pairs if a== 1 and b== 1)
    return fp/(tp+ fp) if tp+ fp else None


def pr_auc(y_true, y_proba):
    positives= sum(bool(value) for value in y_true)
    if not positives or positives==len(y_true):
        return None
    pairs= sorted(zip(y_proba, y_true), key=lambda pair: pair[0], reverse= True)
    true_positive= 0
    seen= 0
    score= 0.0
    while seen<len(pairs):
        end= seen+ 1
        while end<len(pairs) and pairs[end][0]==pairs[seen][0]:
            end+= 1
        added= sum(bool(label) for _, label in pairs[seen:end])
        true_positive+= added
        score+= added/positives * true_positive/end
        seen= end
    return score


def brier_score(y_true, y_proba):
    if not y_true:
        return None
    total= 0.0
    for a, p in zip(y_true, y_proba):
        target= 1.0 if bool(a) else 0.0
        total+= (p- target)** 2
    return total/len(y_true)


def reliability(y_true, y_proba):
    if not y_true:
        return []
    pairs= sorted(zip(list(y_proba), list(y_true)))
    edges= [0.0, 0.2, 0.4, 0.6, 0.8, 1.0]
    out= []
    for i in range(len(edges)- 1):
        lo= edges[i]
        hi= edges[i+ 1]
        idxs= [k for k in range(len(pairs)) if lo<= pairs[k][0]< hi or (hi==1.0 and pairs[k][0]==1.0)]
        if not idxs:
            continue
        observed= sum(1 for k in idxs if bool(pairs[k][1]))/ len(idxs)
        mean_p= sum(pairs[k][0] for k in idxs)/ len(idxs)
        out.append({"interval": [lo, hi], "observed_rate": observed, "mean_probability": mean_p})
    return out

def confusion_matrix(y_true, y_pred):
    pairs= _pairs(y_true, y_pred)
    return {"true_positive": sum(1 for a, b in pairs if a== 1 and b== 1), "false_positive": sum(1 for a, b in pairs if a== 0 and b== 1), "false_negative": sum(1 for a, b in pairs if a== 1 and b== 0), "true_negative": sum(1 for a, b in pairs if a== 0 and b== 0)}

def evaluate(y_true, y_proba, threshold= 0.5):
    y_pred= [1 if probability>= threshold else 0 for probability in y_proba]
    return {"n": len(y_true), "positive": sum(1 for value in y_true if value), "pr_auc": pr_auc(y_true, y_proba), "precision": precision(y_true, y_pred), "recall": recall(y_true, y_pred), "false_alarm_rate": false_alarm_rate(y_true, y_pred), "brier_score": brier_score(y_true, y_proba), "confusion_matrix": confusion_matrix(y_true, y_pred), "reliability": reliability(y_true, y_proba)}
