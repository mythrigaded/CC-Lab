from kubernetes import client, config
from kubernetes.utils.quantity import parse_quantity
from kubernetes.client.exceptions import ApiException
from datetime import datetime
from pathlib import Path
from uuid import uuid4
import sqlite3

CONTEXT = "cloudops"
NAMESPACE = "cloudops-demo"
LABEL = "app=cloudops-demo"
DB = Path(__file__).with_name("cloudops.db")

def connect():
    api_client = config.new_client_from_config(context=CONTEXT)
    return client.CoreV1Api(api_client), client.CustomObjectsApi(api_client)

def quantity(value):
    return float(parse_quantity(str(value)))

def log(action, details):
    with sqlite3.connect(DB) as db:
        db.execute("""
            CREATE TABLE IF NOT EXISTS logs (
                time TEXT, action TEXT, details TEXT
            )
        """)
        db.execute(
            "INSERT INTO logs VALUES (?, ?, ?)",
            (datetime.now().isoformat(timespec="seconds"), action, details)
        )

def history():
    with sqlite3.connect(DB) as db:
        db.execute("""
            CREATE TABLE IF NOT EXISTS logs (
                time TEXT, action TEXT, details TEXT
            )
        """)
        return db.execute(
            "SELECT * FROM logs ORDER BY rowid DESC"
        ).fetchall()

def ensure_namespace(v1):
    try:
        v1.read_namespace(NAMESPACE)
    except ApiException as e:
        if e.status != 404:
            raise
        v1.create_namespace(
            client.V1Namespace(
                metadata=client.V1ObjectMeta(name=NAMESPACE)
            )
        )

def get_nodes(v1, metrics_api):
    readings = {}
    try:
        data = metrics_api.list_cluster_custom_object(
            "metrics.k8s.io", "v1beta1", "nodes"
        )
        readings = {
            x["metadata"]["name"]: x["usage"]
            for x in data["items"]
        }
    except ApiException:
        pass

    rows = []

    for node in v1.list_node().items:
        name = node.metadata.name
        alloc = node.status.allocatable
        usage = readings.get(name)
        labels = node.metadata.labels or {}

        ready = any(
            c.type == "Ready" and c.status == "True"
            for c in node.status.conditions
        )

        control = "node-role.kubernetes.io/control-plane" in labels

        blocked = any(
            t.effect in ("NoSchedule", "NoExecute")
            for t in (node.spec.taints or [])
        )

        rows.append({
            "Node": name,
            "Role": "Control plane" if control else "Worker",
            "Status": "Ready" if ready else "Not Ready",
            "CPU Capacity": quantity(alloc["cpu"]),
            "Memory Capacity": quantity(alloc["memory"]) / 1024**2,
            "CPU Usage": quantity(usage["cpu"]) if usage else None,
            "Memory Usage": quantity(usage["memory"]) / 1024**2 if usage else None,
            "Hostname": labels.get("kubernetes.io/hostname"),
            "Eligible": ready and not control and not blocked
                        and not node.spec.unschedulable
        })

    return rows

def get_pods(v1):
    ensure_namespace(v1)
    return v1.list_namespaced_pod(
        NAMESPACE, label_selector=LABEL
    ).items


def reserved_resources(v1):
    reservations = {}

    for pod in v1.list_pod_for_all_namespaces().items:
        node = pod.spec.node_name

        if not node or pod.status.phase in ("Succeeded", "Failed"):
            continue

        cpu = 0.0
        memory = 0.0

        for container in pod.spec.containers:
            req = (container.resources.requests or {}) if container.resources else {}
            cpu += quantity(req.get("cpu", "0"))
            memory += quantity(req.get("memory", "0")) / 1024**2

        init_cpu = 0.0
        init_mem = 0.0
        side_cpu = 0.0
        side_mem = 0.0

        for container in pod.spec.init_containers or []:
            req = (container.resources.requests or {}) if container.resources else {}
            c = quantity(req.get("cpu", "0"))
            m = quantity(req.get("memory", "0")) / 1024**2

            if getattr(container, "restart_policy", None) == "Always":
                side_cpu += c
                side_mem += m

            init_cpu = max(init_cpu, side_cpu + (0 if getattr(container, "restart_policy", None) == "Always" else c))
            init_mem = max(init_mem, side_mem + (0 if getattr(container, "restart_policy", None) == "Always" else m))

        overhead = pod.spec.overhead or {}

        cpu = max(cpu + side_cpu, init_cpu) + quantity(overhead.get("cpu", "0"))
        memory = max(memory + side_mem, init_mem) + quantity(overhead.get("memory", "0")) / 1024**2

        r = reservations.setdefault(node, [0.0, 0.0])
        r[0] += cpu
        r[1] += memory

    return reservations

def deploy_batch(v1, api, jobs, policy):
    ensure_namespace(v1)

    if len(get_pods(v1)) + len(jobs) > 12:
        raise ValueError("Maximum 12 test Pods. Delete old Pods first.")

    nodes = [
        n for n in get_nodes(v1, api)
        if n["Eligible"] and n["Hostname"]
    ]

    if not nodes:
        raise ValueError("No eligible worker nodes.")

    reserved = reserved_resources(v1)

    for n in nodes:
        n["Reserved CPU"], n["Reserved Memory"] = reserved.get(
            n["Node"], [0.0, 0.0]
        )

    jobs = list(jobs)

    if policy == "Intelligent":
        priorities = {"High": 3, "Medium": 2, "Low": 1}
        jobs.sort(key=lambda j: priorities[j["Priority"]], reverse=True)

        if any(n["CPU Usage"] is None for n in nodes):
            raise ValueError("Live metrics are required for intelligent placement.")

    results = []

    weights = {
        "CPU-intensive": (0.75, 0.25),
        "Memory-intensive": (0.25, 0.75),
        "Latency-sensitive": (0.5, 0.5)
    }

    for job in jobs:
        cpu = int(job["CPU (m)"])
        ram = int(job["RAM (MiB)"])
        profile = job["Type"]
        selected = None
        risk = None

        if policy == "Intelligent":
            a, b = weights[profile]

            def score(n):
                c = (n["CPU Usage"] + cpu / 1000) / n["CPU Capacity"]
                m = (n["Memory Usage"] + ram) / n["Memory Capacity"]
                return 100 * (a * c + b * m)

            candidates = [
                n for n in nodes
                if n["Reserved CPU"] + cpu / 1000 <= n["CPU Capacity"]
                and n["Reserved Memory"] + ram <= n["Memory Capacity"]
            ]

            if not candidates:
                results.append({
                    "Workload": job["Workload"],
                    "Result": "Not submitted",
                    "Target": "No suitable node"
                })
                continue

            selected = min(candidates, key=score)
            risk = round(score(selected), 2)

        scripts = {
            "CPU-intensive": """
import time
end = time.monotonic() + 120
print("CPU workload started", flush=True)
while time.monotonic() < end:
    sum(i*i for i in range(20000))
print("CPU workload completed", flush=True)
""",
            "Memory-intensive": f"""
import time
data = bytearray({max(1, ram//2)} * 1024 * 1024)
print("Memory workload started", flush=True)
time.sleep(120)
print("Memory workload completed", flush=True)
""",
            "Latency-sensitive": """
import time
print("Periodic workload started", flush=True)
for i in range(120):
    time.sleep(1)
print("Periodic workload completed", flush=True)
"""
        }


        if job.get("Benchmark"):
            scripts = {
                "CPU-intensive": """
import time
start = time.monotonic()
print("Benchmark started", flush=True)
total = sum(i*i for i in range(40000000))
print("Result:", total, flush=True)
print("Compute seconds:", time.monotonic()-start, flush=True)
""",
                "Memory-intensive": """
import time
import hashlib
start = time.monotonic()
data = bytearray(32 * 1024 * 1024)
for i in range(100):
    hashlib.sha256(data).digest()
print("Compute seconds:", time.monotonic()-start, flush=True)
""",
                "Latency-sensitive": """
import time
import hashlib
start = time.monotonic()
for i in range(3000000):
    hashlib.sha256(b"cloudops").digest()
print("Compute seconds:", time.monotonic()-start, flush=True)
"""
            }

        name = "cloudops-" + uuid4().hex[:10]

        pod = client.V1Pod(
            metadata=client.V1ObjectMeta(
                name=name,
                labels={
                    "app": "cloudops-demo",
                    "priority": job["Priority"].lower(),
                    "policy": policy.lower().replace(" ", "-"),
                    **({"benchmark": job["Run ID"]} if job.get("Benchmark") else {})
                },
                annotations={
                    "cloudops/workload": job["Workload"],
                    "cloudops/profile": profile
                }
            ),
            spec=client.V1PodSpec(
                restart_policy="Never",
                priority_class_name="cloudops-" + job["Priority"].lower(),
                active_deadline_seconds=300,
                automount_service_account_token=False,
                node_selector={
                    "kubernetes.io/hostname": selected["Hostname"]
                } if selected else None,
                affinity=client.V1Affinity(
                    node_affinity=client.V1NodeAffinity(
                        required_during_scheduling_ignored_during_execution=
                        client.V1NodeSelector(
                            node_selector_terms=[
                                client.V1NodeSelectorTerm(
                                    match_expressions=[
                                        client.V1NodeSelectorRequirement(
                                            key="kubernetes.io/hostname",
                                            operator="In",
                                            values=[n["Hostname"] for n in nodes]
                                        )
                                    ]
                                )
                            ]
                        )
                    )
                ),
                containers=[
                    client.V1Container(
                        name="workload",
                        image="python:3.12-alpine",
                        command=["python", "-u", "-c", scripts[profile]],
                        resources=client.V1ResourceRequirements(
                            requests={
                                "cpu": f"{cpu}m",
                                "memory": f"{ram}Mi"
                            },
                            limits={
                                "cpu": f"{cpu}m",
                                "memory": f"{ram}Mi"
                            }
                        )
                    )
                ]
            )
        )

        try:
            v1.create_namespaced_pod(NAMESPACE, pod)

            target = selected["Node"] if selected else "Kubernetes chooses"

            if selected:
                selected["Reserved CPU"] += cpu / 1000
                selected["Reserved Memory"] += ram
                selected["CPU Usage"] += cpu / 1000
                selected["Memory Usage"] += ram

            log(
                "Pod submitted",
                f'{job["Workload"]} | {policy} | {name} | {target}'
            )

            results.append({
                "Workload": job["Workload"],
                "Pod": name,
                "Target": target,
                "Estimated Risk": risk,
                "Result": "Submitted"
            })

        except ApiException as e:
            results.append({
                "Workload": job["Workload"],
                "Result": f"Failed: {e.reason} | {e.body}"
            })

    return results

def delete_pod(v1, name):
    pod = v1.read_namespaced_pod(name, NAMESPACE)

    if (pod.metadata.labels or {}).get("app") != "cloudops-demo":
        raise ValueError("Only CloudOps test Pods may be deleted.")

    v1.delete_namespaced_pod(name, NAMESPACE)
    log("Pod deleted", name)
