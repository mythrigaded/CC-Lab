DEFAULT_NODES = [
    {"name": "Node 1", "cpu": 8, "ram": 16, "used_cpu": 4, "used_ram": 8},
    {"name": "Node 2", "cpu": 8, "ram": 16, "used_cpu": 2, "used_ram": 4},
    {"name": "Node 3", "cpu": 8, "ram": 16, "used_cpu": 1, "used_ram": 2}
]

DEFAULT_WORKLOADS = [
    {"Workload": "Data Backup", "Priority": "Low", "CPU": 2, "RAM": 4, "Type": "Memory-intensive"},
    {"Workload": "Video Processing", "Priority": "Medium", "CPU": 3, "RAM": 4, "Type": "CPU-intensive"},
    {"Workload": "Payment API", "Priority": "High", "CPU": 2, "RAM": 2, "Type": "Latency-sensitive"},
    {"Workload": "Database", "Priority": "High", "CPU": 2, "RAM": 4, "Type": "Memory-intensive"},
    {"Workload": "Analytics", "Priority": "Low", "CPU": 2, "RAM": 2, "Type": "CPU-intensive"}
]

PRIORITIES = {"High": 3, "Medium": 2, "Low": 1}

TYPES = [
    "CPU-intensive",
    "Memory-intensive",
    "Latency-sensitive"
]
