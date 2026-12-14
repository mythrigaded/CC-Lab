import streamlit as st
import pandas as pd
import altair as alt
from copy import deepcopy
from datetime import datetime

from workloads import DEFAULT_NODES, DEFAULT_WORKLOADS, TYPES
from scheduler import schedule
from metrics import compare, reduction

st.set_page_config(
    page_title="CloudOps",
    page_icon="☁️",
    layout="wide",
    initial_sidebar_state="expanded"
)

st.markdown("""
<style>
.block-container {
    padding-top: 2rem;
    padding-bottom: 2rem;
}
[data-testid="stMetric"] {
    background: #f8fafc;
    border: 1px solid #e2e8f0;
    padding: 16px;
    border-radius: 12px;
}
[data-testid="stSidebar"] {
    border-right: 1px solid #e2e8f0;
}
</style>
""", unsafe_allow_html=True)


mode = st.sidebar.selectbox(
    "Environment",
    ["Simulation", "Kubernetes"]
)

if mode == "Kubernetes":
    from kube_dashboard import render
    render()
    st.stop()

s = st.session_state

if "v2_nodes" not in s:
    s.v2_nodes = deepcopy(DEFAULT_NODES)

if "v2_jobs" not in s:
    s.v2_jobs = deepcopy(DEFAULT_WORKLOADS)

if "v2_logs" not in s:
    s.v2_logs = []

def log(action, details):
    s.v2_logs.insert(0, {
        "Time": datetime.now().strftime("%d %b %Y, %H:%M:%S"),
        "Action": action,
        "Details": details
    })

def invalidate():
    s.pop("v2_results", None)

def node_cards(nodes):
    for col, node in zip(st.columns(3), nodes):
        with col:
            with st.container(border=True):
                st.subheader(node["name"])
                st.caption("CPU allocation")
                st.progress(node["used_cpu"] / node["cpu"])
                st.caption(
                    f'{node["used_cpu"]} / {node["cpu"]} cores'
                )
                st.caption("Memory allocation")
                st.progress(node["used_ram"] / node["ram"])
                st.caption(
                    f'{node["used_ram"]} / {node["ram"]} GB'
                )

def table(df):
    st.dataframe(
        df,
        use_container_width=True,
        hide_index=True
    )

def chart(df, metric, value):
    data = df.melt(
        id_vars=[metric],
        var_name="Scheduler",
        value_name=value
    )

    graph = alt.Chart(data).mark_bar(
        cornerRadiusTopLeft=4,
        cornerRadiusTopRight=4
    ).encode(
        x=alt.X(f"{metric}:N", axis=alt.Axis(labelAngle=0)),
        xOffset="Scheduler:N",
        y=alt.Y(
            f"{value}:Q",
            scale=alt.Scale(domain=[0, 100])
        ),
        color=alt.Color(
            "Scheduler:N",
            scale=alt.Scale(
                domain=["First-fit", "Intelligent"],
                range=["#94a3b8", "#2563eb"]
            )
        ),
        tooltip=[metric, "Scheduler", value]
    ).properties(height=300)

    st.altair_chart(graph, use_container_width=True)

with st.sidebar:
    st.title("CloudOps")
    st.caption("Infrastructure Management")
    st.divider()

    page = st.radio(
        "Navigation",
        [
            "Overview",
            "Nodes",
            "Workloads",
            "Scheduler",
            "Analytics",
            "Activity Logs"
        ],
        label_visibility="collapsed"
    )

    st.divider()
    st.caption("● Simulation Mode")
    st.caption("Local environment")

nodes = s.v2_nodes
jobs = s.v2_jobs

if page == "Overview":
    st.title("Infrastructure Overview")

    a, b, c, d = st.columns(4)

    a.metric("Worker Nodes", len(nodes))
    b.metric("Workloads", len(jobs))
    c.metric("CPU Capacity", f'{sum(n["cpu"] for n in nodes)} cores')
    d.metric("Memory Capacity", f'{sum(n["ram"] for n in nodes)} GB')

    st.subheader("Initial Cluster Resources")
    node_cards(nodes)

    st.subheader("Workload Distribution")

    if jobs:
        df = pd.DataFrame(jobs)

        left, right = st.columns(2)

        with left:
            st.caption("By priority")
            st.bar_chart(df["Priority"].value_counts())

        with right:
            st.caption("By resource profile")
            st.bar_chart(df["Type"].value_counts())

        st.subheader("Workload Queue")
        table(df)
    else:
        st.info("No workloads configured.")

elif page == "Nodes":
    st.title("Worker Nodes")
    node_cards(nodes)

    st.subheader("Configure Node Resources")

    with st.form("node_config"):
        index = st.selectbox(
            "Select node",
            range(len(nodes)),
            format_func=lambda i: nodes[i]["name"]
        )

        cpu = st.number_input(
            "CPU capacity", 1, 128,
            value=nodes[index]["cpu"]
        )

        ram = st.number_input(
            "Memory capacity (GB)", 1, 512,
            value=nodes[index]["ram"]
        )

        used_cpu = st.number_input(
            "Initially allocated CPU",
            0, 128,
            value=nodes[index]["used_cpu"]
        )

        used_ram = st.number_input(
            "Initially allocated memory",
            0, 512,
            value=nodes[index]["used_ram"]
        )

        if st.form_submit_button("Save Configuration"):
            if used_cpu > cpu or used_ram > ram:
                st.error("Allocated resources cannot exceed capacity.")
            else:
                nodes[index].update({
                    "cpu": cpu,
                    "ram": ram,
                    "used_cpu": used_cpu,
                    "used_ram": used_ram
                })
                invalidate()
                log("Node updated", nodes[index]["name"])
                st.rerun()

    if st.button("Restore Default Nodes"):
        s.v2_nodes = deepcopy(DEFAULT_NODES)
        invalidate()
        log("Nodes reset", "Default configuration restored")
        st.rerun()

elif page == "Workloads":
    st.title("Workload Management")

    if jobs:
        table(pd.DataFrame(jobs))
    else:
        st.info("No workloads configured.")

    st.subheader("Create Workload")

    with st.form("create_workload", clear_on_submit=True):
        name = st.text_input("Workload name")

        a, b = st.columns(2)

        with a:
            priority = st.selectbox(
                "Priority", ["High", "Medium", "Low"]
            )
            cpu = st.number_input("CPU cores", 1, 128, 2)

        with b:
            kind = st.selectbox("Resource profile", TYPES)
            ram = st.number_input("Memory (GB)", 1, 512, 2)

        if st.form_submit_button("Create Workload", type="primary"):
            if not name.strip():
                st.error("Enter a workload name.")
            elif any(w["Workload"] == name.strip() for w in jobs):
                st.error("A workload with this name already exists.")
            else:
                jobs.append({
                    "Workload": name.strip(),
                    "Priority": priority,
                    "CPU": cpu,
                    "RAM": ram,
                    "Type": kind
                })
                invalidate()
                log("Workload created", name.strip())
                st.rerun()

    if jobs:
        st.subheader("Edit or Remove Workload")

        index = st.selectbox(
            "Select workload",
            range(len(jobs)),
            format_func=lambda i: jobs[i]["Workload"]
        )

        w = jobs[index]

        with st.form(f"edit_{index}"):
            priority = st.selectbox(
                "Priority",
                ["High", "Medium", "Low"],
                index=["High", "Medium", "Low"].index(w["Priority"])
            )

            cpu = st.number_input("CPU cores", 1, 128, w["CPU"])
            ram = st.number_input("Memory (GB)", 1, 512, w["RAM"])

            kind = st.selectbox(
                "Resource profile", TYPES,
                index=TYPES.index(w["Type"])
            )

            if st.form_submit_button("Save Changes"):
                w.update({
                    "Priority": priority,
                    "CPU": cpu,
                    "RAM": ram,
                    "Type": kind
                })
                invalidate()
                log("Workload updated", w["Workload"])
                st.rerun()

        if st.button("Delete Selected Workload"):
            removed = jobs.pop(index)
            invalidate()
            log("Workload deleted", removed["Workload"])
            st.rerun()

    a, b = st.columns(2)

    if a.button("Restore Default Workloads"):
        s.v2_jobs = deepcopy(DEFAULT_WORKLOADS)
        invalidate()
        log("Workloads reset", "Default workloads restored")
        st.rerun()

    if b.button("Clear All Workloads"):
        s.v2_jobs = []
        invalidate()
        log("Workloads cleared", "Workload queue emptied")
        st.rerun()

elif page == "Scheduler":
    st.title("Workload Scheduler")
    st.caption(f"{len(jobs)} workloads ready for allocation")

    if jobs:
        table(pd.DataFrame(jobs))

    if st.button(
        "Optimize Workloads",
        type="primary",
        use_container_width=True
    ):
        if not jobs:
            st.warning("Create at least one workload.")
        else:
            standard, standard_nodes = schedule(nodes, jobs)
            intelligent, intelligent_nodes = schedule(
                nodes, jobs, intelligent=True
            )

            s.v2_results = (
                standard, intelligent,
                standard_nodes, intelligent_nodes
            )

            log(
                "Scheduling completed",
                f"{len(jobs)} workloads evaluated by both algorithms"
            )

            for _, row in intelligent.iterrows():
                log(
                    row["Status"],
                    f'{row["Workload"]}: {row["Assigned Node"]}'
                )

            st.success("Scheduling comparison completed.")

    if "v2_results" in s:
        standard, intelligent, sn, inn = s.v2_results

        t1, t2 = st.tabs([
            "First-fit Scheduler",
            "Intelligent Scheduler"
        ])

        with t1:
            table(standard)
            st.subheader("Final Resource Allocation")
            node_cards(sn)

        with t2:
            table(intelligent)
            st.subheader("Final Resource Allocation")
            node_cards(inn)

elif page == "Analytics":
    st.title("Performance Analytics")

    if "v2_results" not in s:
        st.info("Run workload optimization from the Scheduler page.")
    else:
        standard, intelligent, sn, inn = s.v2_results

        comparison = compare(standard, intelligent)

        overall = reduction(
            comparison.loc["Mean estimated risk", "First-fit"],
            comparison.loc["Mean estimated risk", "Intelligent"]
        )

        high = reduction(
            comparison.loc["High-priority estimated risk", "First-fit"],
            comparison.loc["High-priority estimated risk", "Intelligent"]
        )

        a, b, c, d = st.columns(4)

        a.metric(
            "Overall Risk Reduction",
            "N/A" if overall is None else f"{overall:.2f}%"
        )

        b.metric(
            "High-Priority Risk Reduction",
            "N/A" if high is None else f"{high:.2f}%"
        )

        c.metric(
            "Scheduled",
            int(comparison.loc["Scheduled workloads", "Intelligent"])
        )

        d.metric(
            "Pending",
            int(comparison.loc["Pending workloads", "Intelligent"])
        )

        st.subheader("Scheduling Comparison")
        table(comparison.round(2).reset_index(names="Metric"))

        st.subheader("Estimated Interference")
        risk = comparison.iloc[2:].reset_index(names="Metric")

        risk["Metric"] = [
            "Overall Risk",
            "High-Priority Risk"
        ]

        chart(risk, "Metric", "Risk")

        st.subheader("Final CPU Allocation")

        cpu_data = pd.DataFrame({
            "Node": [n["name"] for n in sn],
            "First-fit": [
                100*n["used_cpu"]/n["cpu"] for n in sn
            ],
            "Intelligent": [
                100*n["used_cpu"]/n["cpu"] for n in inn
            ]
        })

        chart(cpu_data, "Node", "CPU Percent")

        st.caption(
            "Risk represents estimated resource pressure at placement, not measured application performance."
        )

        a, b = st.columns(2)

        a.download_button(
            "Export Comparison CSV",
            comparison.to_csv(),
            file_name="cloudops_comparison.csv",
            mime="text/csv"
        )

        b.download_button(
            "Export Allocations CSV",
            intelligent.to_csv(index=False),
            file_name="cloudops_allocations.csv",
            mime="text/csv"
        )

elif page == "Activity Logs":
    st.title("Activity Logs")

    if s.v2_logs:
        df = pd.DataFrame(s.v2_logs)
        table(df)

        st.download_button(
            "Export Logs",
            df.to_csv(index=False),
            file_name="cloudops_logs.csv",
            mime="text/csv"
        )
    else:
        st.info("No activity recorded in this session.")
