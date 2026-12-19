import json
from dhundh.m1 import audit
def run():
    return audit.run_audit()
def main():
    print(json.dumps(run(), indent= 1))
