from copy import deepcopy
import pandas as pd
from interference import calculate_risk
from workloads import PRIORITIES

def schedule(nodes, workloads, intelligent=False):
    cluster = deepcopy(nodes)
    jobs = deepcopy(workloads)
    results = []

    if intelligent:
        jobs.sort(
            key=lambda w: PRIORITIES[w["Priority"]],
            reverse=True
        )

    for job in jobs:
        eligible = [
            n for n in cluster
            if n["used_cpu"] + job["CPU"] <= n["cpu"]
            and n["used_ram"] + job["RAM"] <= n["ram"]
        ]

        if not eligible:
            results.append({
                **job,
                "Assigned Node": "Unassigned",
                "Risk Score": None,
                "Status": "Pending"
            })
            continue

        if intelligent:
            selected = min(
                eligible,
                key=lambda n: calculate_risk(n, job)
            )
        else:
            selected = eligible[0]

        risk = calculate_risk(selected, job)

        selected["used_cpu"] += job["CPU"]
        selected["used_ram"] += job["RAM"]

        results.append({
            **job,
            "Assigned Node": selected["name"],
            "Risk Score": round(risk, 2),
            "Status": "Scheduled"
        })

    return pd.DataFrame(results), cluster
