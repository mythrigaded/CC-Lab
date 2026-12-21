BATCHFLOW — TEAM 6 — CLOUD COMPUTING EVALUATION 2 — PROBLEM 16

This is a local web dashboard connected to your existing Kubernetes cluster using kubectl.

START FROM SCRATCH:
1. Extract this ZIP into Downloads. It creates a folder named BatchFlow_Team6.
2. Open Terminal and run these commands one by one:

cd ~/Downloads/BatchFlow_Team6
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
kubectl config current-context
kubectl get nodes
python app.py

3. Open Safari at http://127.0.0.1:5050

If the kubectl context is not your lab cluster, run:
kubectl config get-contexts
kubectl config use-context kind-k8s-lab

DEMO:
A. One-time Job:
Name: team6-one-time
Task: date; echo Team 6 one-time batch task completed

B. CronJob:
Name: team6-scheduled
Schedule: */1 * * * *
Task: date; echo Team 6 scheduled task executed

C. Failure/retry:
Create another Job named team6-failure
Task: echo Simulating failure; exit 1
Job backoffLimit is set to 2. Observe failed attempts and final status.

Useful evidence commands:
kubectl get jobs
kubectl get cronjobs
kubectl get pods
kubectl describe job team6-failure
kubectl get events --sort-by=.metadata.creationTimestamp

Keep the dashboard local. It is a lab demonstration, not a production system.
