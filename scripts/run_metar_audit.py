import json
from dhundh import config
from dhundh.pipelines import metar_audit


def run_windows(windows= None):
    return metar_audit.run_windows(windows)


def main_windows(windows= None):
    if windows is None:
        windows= config.WINTERS
    reports= run_windows(windows)
    print(json.dumps(reports, indent= 1))
    return reports
