from bisect import bisect_left


def fit_isotonic(y_true, y_proba):
    if len(y_true)!=len(y_proba):
        raise ValueError("labels and probabilities must have equal lengths")
    groups= {}
    for label, probability in zip(y_true, y_proba):
        if not 0<= probability<= 1 or label not in (0, 1):
            raise ValueError("expected binary labels and probabilities between 0 and 1")
        total, count= groups.get(probability, (0.0, 0))
        groups[probability]= (total+ float(label), count+ 1)
    blocks= []
    for probability, (total, count) in sorted(groups.items()):
        blocks.append([probability, total, count])
        while len(blocks)>= 2 and blocks[-2][1]/blocks[-2][2]>blocks[-1][1]/blocks[-1][2]:
            a= blocks.pop()
            b= blocks.pop()
            blocks.append([a[0], b[1]+ a[1], b[2]+ a[2]])
    return {"breakpoints": [edge for edge, _, _ in blocks], "values": [total/count for _, total, count in blocks]}


def apply_isotonic(calibrator, probability):
    if not calibrator or probability is None:
        return None
    breakpoints= calibrator.get("breakpoints", [])
    values= calibrator.get("values", [])
    if not breakpoints or not values:
        return None
    index= bisect_left(breakpoints, probability)
    return float(values[min(index, len(values)-1)])


def isotonic_calibration(y_true, y_proba):
    calibrator= fit_isotonic(y_true, y_proba)
    out= [apply_isotonic(calibrator, probability) for probability in y_proba]
    result= [0.0]*len(out)
    for index, probability in enumerate(out):
        result[index]= probability
    return result


def select_threshold(y_true, y_proba):
    best_threshold= None
    best_score= -1.0
    for step in range(1, 100):
        threshold= round(0.01* step, 2)
        predictions= [1 if p>= threshold else 0 for p in y_proba]
        tp= sum(1 for a, b in zip(y_true, predictions) if a== 1 and b== 1)
        fp= sum(1 for a, b in zip(y_true, predictions) if a== 0 and b== 1)
        fn= sum(1 for a, b in zip(y_true, predictions) if a== 1 and b== 0)
        precision= tp/(tp+fp) if (tp+fp) else None
        recall= tp/(tp+fn) if (tp+fn) else None
        if precision is not None and recall is not None and precision+ recall> 0:
            score= 2* precision* recall/(precision+ recall)
        else:
            score= 0.0
        if score>= best_score:
            best_score= score
            best_threshold= threshold
    return best_threshold
