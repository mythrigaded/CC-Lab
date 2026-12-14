# CloudOps

Interference- and Priority-Aware Scheduling for Mixed Workloads

## Run
source venv/bin/activate
python -m streamlit run app.py

## Modules
app.py - Dashboard and navigation
scheduler.py - First-fit and priority-aware scheduling
interference.py - Resource-pressure risk heuristic
workloads.py - Default simulation inputs
metrics.py - Comparison and risk reduction

## Current scope
Local scheduling simulation using virtual nodes.
First-fit is a simplified baseline, not Kubernetes default scheduling.
Risk scores are estimates, not measured hardware interference.
Workloads, results and activity logs are stored in session memory.
Real Kubernetes integration and experimental validation are pending.
