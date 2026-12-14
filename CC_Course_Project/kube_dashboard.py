import streamlit as st
import pandas as pd
import kube_backend as kb

def render():
    s = st.session_state

    if "live_queue" not in s:
        s.live_queue = []

    page = st.sidebar.radio(
        "Navigation",
        ["Overview", "Nodes", "Workloads", "Scheduler",
         "Analytics", "Activity Logs"],
        key="live_navigation"
    )

    st.sidebar.caption("Kubernetes Mode")
    st.sidebar.caption("Cluster: cloudops")

    if page == "Activity Logs":
        st.title("Activity Logs")
        df = pd.DataFrame(
            kb.history(),
            columns=["Time", "Action", "Details"]
        )
        st.dataframe(df, hide_index=True)
        st.download_button(
            "Export Logs",
            df.to_csv(index=False),
            "cloudops_live_logs.csv"
        )
        return

    try:
        v1, api = kb.connect()
        nodes = kb.get_nodes(v1, api)
    except Exception as e:
        st.error(f"Cluster connection failed: {e}")
        return

    st.sidebar.success("Cluster connected")

    if st.sidebar.button("Refresh Cluster"):
        st.rerun()

    if page == "Overview":
        st.title("Infrastructure Overview")
        pods = kb.get_pods(v1)

        a, b, c, d = st.columns(4)
        a.metric("Cluster Nodes", len(nodes))
        b.metric("Ready Nodes", sum(n["Status"] == "Ready" for n in nodes))
        c.metric("Test Pods", len(pods))
        d.metric("Running Pods", sum(p.status.phase == "Running" for p in pods))

        st.subheader("Live Cluster Resources")

        for n in nodes:
            with st.container(border=True):
                st.subheader(n["Node"])
                st.caption(f'{n["Role"]} | {n["Status"]}')

                x, y = st.columns(2)

                cpu = n["CPU Usage"]
                ram = n["Memory Usage"]

                x.metric(
                    "CPU Usage",
                    "Unavailable" if cpu is None else f"{cpu*1000:.1f} m"
                )
                y.metric(
                    "Memory Usage",
                    "Unavailable" if ram is None else f"{ram:.1f} MiB"
                )

    elif page == "Nodes":
        st.title("Cluster Nodes")
        df = pd.DataFrame(nodes).drop(columns=["Hostname"])
        st.dataframe(df.round(2), hide_index=True)
        st.caption("Capacity is Kubernetes-reported allocatable capacity. Local nodes share the underlying Docker host.")

    elif page == "Workloads":
        st.title("Workload Management")

        with st.form("live_workload", clear_on_submit=True):
            name = st.text_input("Workload name")
            priority = st.selectbox("Priority", ["High", "Medium", "Low"])
            profile = st.selectbox(
                "Resource profile",
                ["CPU-intensive", "Memory-intensive", "Latency-sensitive"]
            )

            cpu = st.slider("CPU request (millicores)", 50, 500, 200, 50)
            ram = st.slider("Memory request (MiB)", 64, 256, 128, 32)

            if st.form_submit_button("Add to Queue"):
                if name.strip():
                    if len(s.live_queue) >= 6:
                        st.error("Maximum six queued workloads.")
                    else:
                        s.live_queue.append({
                            "Workload": name.strip(),
                            "Priority": priority,
                            "Type": profile,
                            "CPU (m)": cpu,
                            "RAM (MiB)": ram
                        })
                        st.rerun()
                else:
                    st.warning("Enter a workload name.")

        st.subheader("Deployment Queue")
        st.dataframe(pd.DataFrame(s.live_queue), hide_index=True)

        if st.button("Clear Queue"):
            s.live_queue = []
            st.rerun()

        st.subheader("Deployed Pods")
        pods = kb.get_pods(v1)

        rows = [{
            "Pod": p.metadata.name,
            "Workload": (p.metadata.annotations or {}).get("cloudops/workload"),
            "Node": p.spec.node_name,
            "Priority": p.spec.priority_class_name or "Not assigned",
            "Policy": (p.metadata.labels or {}).get("policy"),
            "Status": p.status.phase,
            "Execution (seconds)": round(
                (
                    p.status.container_statuses[0].state.terminated.finished_at
                    - p.status.container_statuses[0].state.terminated.started_at
                ).total_seconds(), 2
            ) if (
                p.status.container_statuses
                and p.status.container_statuses[0].state.terminated
                and p.status.container_statuses[0].state.terminated.started_at
                and p.status.container_statuses[0].state.terminated.finished_at
            ) else None
        } for p in pods]

        st.dataframe(pd.DataFrame(rows), hide_index=True)

        if pods:
            selected = st.selectbox(
                "Select Pod",
                [p.metadata.name for p in pods]
            )

            if st.button("View Container Logs"):
                try:
                    st.code(v1.read_namespaced_pod_log(
                        selected, kb.NAMESPACE, tail_lines=100
                    ))
                except Exception as e:
                    st.warning(str(e))

            confirm = st.checkbox("Confirm deletion of selected Pod")

            if st.button("Delete Pod", disabled=not confirm):
                kb.delete_pod(v1, selected)
                st.rerun()

    elif page == "Scheduler":
        st.title("Workload Scheduler")

        st.dataframe(pd.DataFrame(s.live_queue), hide_index=True)

        policy = st.radio(
            "Placement Policy",
            ["Kubernetes Default", "Intelligent"]
        )

        st.caption("Intelligent mode orders the submitted batch by priority and selects worker nodes using live resource-pressure estimates.")

        if st.button("Deploy Workloads", type="primary"):
            if not s.live_queue:
                st.warning("Add workloads to the queue first.")
            else:
                try:
                    s.live_results = kb.deploy_batch(
                        v1, api, s.live_queue, policy
                    )
                except Exception as e:
                    st.error(str(e))

        if "live_results" in s:
            st.subheader("Deployment Results")
            st.dataframe(
                pd.DataFrame(s.live_results),
                hide_index=True
            )
            st.caption("Submitted does not mean Running. Check actual Pod status in Workloads.")

    elif page == "Analytics":
        st.title("Live Resource Analytics")

        rows = []

        for n in nodes:
            if n["CPU Usage"] is not None:
                rows.append({
                    "Node": n["Node"],
                    "CPU %": 100*n["CPU Usage"]/n["CPU Capacity"],
                    "Memory %": 100*n["Memory Usage"]/n["Memory Capacity"]
                })

        if rows:
            df = pd.DataFrame(rows).set_index("Node")
            st.bar_chart(df["CPU %"])
            st.bar_chart(df["Memory %"])
            st.dataframe(df.round(2))

            st.download_button(
                "Export Live Metrics",
                df.to_csv(),
                "cloudops_live_metrics.csv"
            )
        else:
            st.warning("Metrics Server readings are unavailable.")

        st.caption("Live utilization snapshot. This is not a controlled performance benchmark.")

        from benchmark import render_benchmark
        render_benchmark(v1, api)

