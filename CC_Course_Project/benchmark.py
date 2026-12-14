import streamlit as st
import pandas as pd
import altair as alt
from uuid import uuid4
import kube_backend as kb

def seconds(start, end):
    if start is None or end is None:
        return None
    return (end - start).total_seconds()

def render_benchmark(v1, api):

    st.divider()
    st.header("Performance Benchmark")
    st.caption("Fixed-work experiments using actual Kubernetes containers.")

    policy = st.radio(
        "Benchmark Policy",
        ["Kubernetes Default", "Intelligent"],
        horizontal=True
    )

    pods = kb.get_pods(v1)

    active = [
        p for p in pods
        if p.status.phase not in ("Succeeded", "Failed")
    ]

    if active:
        st.info("An existing workload is active. Refresh after it completes.")

    if st.button(
        "Run Benchmark",
        type="primary",
        disabled=bool(active)
    ):
        run = uuid4().hex[:8]

        jobs = [
            {
                "Workload": "CPU Benchmark",
                "Priority": "Medium",
                "CPU (m)": 300,
                "RAM (MiB)": 128,
                "Type": "CPU-intensive"
            },
            {
                "Workload": "Memory Benchmark",
                "Priority": "Low",
                "CPU (m)": 200,
                "RAM (MiB)": 128,
                "Type": "Memory-intensive"
            },
            {
                "Workload": "Request Benchmark",
                "Priority": "High",
                "CPU (m)": 200,
                "RAM (MiB)": 128,
                "Type": "Latency-sensitive"
            }
        ]

        for job in jobs:
            job["Benchmark"] = True
            job["Run ID"] = run

        try:
            results = kb.deploy_batch(
                v1, api, jobs, policy
            )

            st.dataframe(
                pd.DataFrame(results),
                hide_index=True
            )

            if all(r["Result"] == "Submitted" for r in results):
                st.success("Benchmark submitted.")
            else:
                st.warning("Some workloads could not be submitted.")

        except Exception as e:
            st.error(str(e))

    if st.button("Refresh Benchmark Results"):
        st.rerun()

    rows = []

    for p in kb.get_pods(v1):
        labels = p.metadata.labels or {}

        if "benchmark" not in labels:
            continue

        created = p.metadata.creation_timestamp

        scheduled = next(
            (
                c.last_transition_time
                for c in (p.status.conditions or [])
                if c.type == "PodScheduled"
                and c.status == "True"
            ),
            None
        )

        terminated = None

        if p.status.container_statuses:
            terminated = (
                p.status.container_statuses[0]
                .state.terminated
            )

        rows.append({
            "Run": labels["benchmark"],
            "Policy": labels.get("policy"),
            "Workload": (
                p.metadata.annotations or {}
            ).get("cloudops/workload"),
            "Node": p.spec.node_name,
            "Status": p.status.phase,
            "Scheduling Delay (s)": seconds(
                created, scheduled
            ),
            "Execution (s)": seconds(
                terminated.started_at,
                terminated.finished_at
            ) if terminated else None,
            "End-to-End (s)": seconds(
                created,
                terminated.finished_at
            ) if terminated else None
        })

    if not rows:
        st.info("No benchmark results available.")
        return

    df = pd.DataFrame(rows)

    st.subheader("Benchmark Results")
    st.dataframe(df, hide_index=True)

    valid_runs = []

    for run, group in df.groupby("Run"):
        if (
            len(group) == 3
            and group["Workload"].nunique() == 3
            and group["Status"].eq("Succeeded").all()
        ):
            valid_runs.append(run)

    completed = df[df["Run"].isin(valid_runs)]

    if completed["Policy"].nunique() == 2:

        st.subheader("Measured Policy Comparison")

        summary = completed.groupby("Policy")[
            [
                "Scheduling Delay (s)",
                "Execution (s)",
                "End-to-End (s)"
            ]
        ].mean()

        st.dataframe(summary.round(3))

        chart_data = summary.reset_index().melt(
            id_vars="Policy",
            var_name="Metric",
            value_name="Seconds"
        )

        graph = alt.Chart(chart_data).mark_bar(
            cornerRadiusTopLeft=4,
            cornerRadiusTopRight=4
        ).encode(
            x=alt.X("Metric:N", axis=alt.Axis(labelAngle=0)),
            xOffset="Policy:N",
            y="Seconds:Q",
            color="Policy:N",
            tooltip=["Policy", "Metric", "Seconds"]
        ).properties(height=320)

        st.altair_chart(
            graph,
            use_container_width=True
        )

        st.caption(
            "Lower time is better. Results depend on cluster load, "
            "container startup and shared hardware conditions."
        )

    else:
        st.info(
            "Complete one successful benchmark batch under each policy "
            "to display the comparison."
        )

    st.download_button(
        "Export Benchmark Results",
        df.to_csv(index=False),
        "cloudops_benchmark.csv",
        "text/csv"
    )
