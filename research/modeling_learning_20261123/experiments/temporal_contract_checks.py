"""Synthetic as-of-time contracts. This is not a fitted forecasting study."""
from __future__ import annotations
import argparse
from dataclasses import dataclass
import datetime as dt
import hashlib
import json
from pathlib import Path

UTC=dt.timezone.utc
START=dt.datetime(2026,1,1,tzinfo=UTC)


def day(i): return START+dt.timedelta(days=i)


@dataclass(frozen=True)
class Feature:
    name:str
    valid_for:dt.datetime
    available_at:dt.datetime


def available(features,origin):
    if origin.utcoffset() is None or any(f.available_at.utcoffset() is None or f.valid_for.utcoffset() is None for f in features):
        raise ValueError("Timezone-aware timestamps required in this fixture")
    return all(f.available_at<=origin for f in features)


def main():
    p=argparse.ArgumentParser()
    p.add_argument("--output-file",type=Path,required=True)
    args=p.parse_args()
    if args.output_file.exists(): raise FileExistsError(args.output_file)
    cutoff,horizon,release_delay=day(60),7,2
    rows=[{"group":g,"origin":day(i),"target_at":day(i+horizon),"target_available_at":day(i+horizon+release_delay)}
          for g in ["A","B","C","D"] for i in range(61)]
    train_groups,test_groups={"A","B"},{"C","D"}
    naive=[r for r in rows if r["group"] in train_groups and r["origin"]<=cutoff]
    proper=[r for r in naive if r["target_available_at"]<=cutoff]
    future_label_rows=[r for r in naive if r["target_available_at"]>cutoff]
    assert len(naive)==122 and len(proper)==104 and len(future_label_rows)==18
    assert max(r["origin"] for r in proper)==day(51)
    assert {r["group"] for r in proper}.isdisjoint(test_groups)
    # Training labels may occur after each historical row's own origin, while still known at model fit cutoff.
    assert all(r["target_at"]>r["origin"] and r["target_available_at"]<=cutoff for r in proper)
    features=[Feature("past_observation",day(59),day(59)),
              Feature("future_calendar",day(67),day(0)),
              Feature("weather_forecast_issued_before_origin",day(67),day(60))]
    assert available(features,cutoff)
    future_actual=Feature("future_actual_weather",day(67),day(67))
    revised_history=Feature("historical_value_revised_later",day(40),day(65))
    assert not available(features+[future_actual],cutoff)
    assert not available([revised_history],cutoff)
    try:
        available([Feature("naive_time",dt.datetime(2026,1,1),dt.datetime(2026,1,1))],cutoff)
    except ValueError:
        naive_time_rejected=True
    else:
        raise AssertionError("Naive times should not pass this contract")
    result={"not_competition_evidence":True,"status":"PASS","script_sha256":hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
            "cutoff_utc":cutoff.isoformat(),"horizon_days":horizon,"release_delay_days":release_delay,
            "training_rows_by_origin_only":len(naive),"training_rows_with_labels_available_at_fit":len(proper),
            "unavailable_training_labels_rejected":len(future_label_rows),
            "latest_training_row_origin_utc":max(r["origin"] for r in proper).isoformat(),
            "group_split":{"train":sorted(train_groups),"test":sorted(test_groups),"overlap":[]},
            "future_validity_can_be_known_now":[f.name for f in features if f.valid_for>cutoff],
            "future_actual_rejected":True,"later_revision_rejected":True,"naive_timestamp_rejected":naive_time_rejected,
            "limits":["Synthetic availability rules only; no real forecasts or accuracy claims","Release delay and horizon are chosen example values, not universal gap settings","Held-out-group history availability must be defined for the actual deployment task"]}
    args.output_file.parent.mkdir(parents=True,exist_ok=True)
    args.output_file.write_text(json.dumps(result,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print(json.dumps(result,ensure_ascii=False))


if __name__=="__main__": main()
