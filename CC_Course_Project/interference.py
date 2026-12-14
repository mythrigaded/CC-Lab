def calculate_risk(node, workload):
    cpu = (node["used_cpu"] + workload["CPU"]) / node["cpu"]
    ram = (node["used_ram"] + workload["RAM"]) / node["ram"]

    weights = {
        "CPU-intensive": (0.75, 0.25),
        "Memory-intensive": (0.25, 0.75),
        "Latency-sensitive": (0.5, 0.5)
    }

    a, b = weights[workload["Type"]]

    return 100 * (a * cpu + b * ram)
