from flask import Flask, render_template, request, jsonify
import subprocess, json, re
app = Flask(__name__)

def kc(*args, input_text=None):
    p = subprocess.run(["kubectl", *args], input=input_text, text=True, capture_output=True, timeout=30)
    if p.returncode:
        raise RuntimeError(p.stderr.strip() or p.stdout.strip() or "kubectl failed")
    return p.stdout

def kj(*args):
    return json.loads(kc("get", *args, "-o", "json"))

def nm(v):
    s = re.sub(r"[^a-z0-9-]+", "-", (v or "").lower()).strip("-")
    if not re.fullmatch(r"[a-z0-9]([a-z0-9-]{0,48}[a-z0-9])?", s):
        raise ValueError("Use lowercase letters, numbers and hyphens for the resource name.")
    return s[:50]

def task(v):
    s = (v or "").strip()
    if not s or len(s) > 250:
        raise ValueError("Enter a task command of 1–250 characters.")
    return s

@app.get("/")
def index():
    return render_template("index.html")

@app.get("/api/cluster")
def cluster():
    try:
        nodes = kj("nodes").get("items", [])
        return jsonify(ok=True, context=kc("config", "current-context").strip(),
                       nodes=[{"name":n["metadata"]["name"],
                       "ready":any(c["type"]=="Ready" and c["status"]=="True" for c in n.get("status",{}).get("conditions",[]))}
                       for n in nodes])
    except Exception as e:
        return jsonify(ok=False, error=str(e)), 503

@app.get("/api/summary")
def summary():
    try:
        jobs=kj("jobs").get("items",[]); crons=kj("cronjobs").get("items",[])
        done=sum(j.get("status",{}).get("succeeded",0) for j in jobs)
        failed=sum(j.get("status",{}).get("failed",0) for j in jobs)
        active=sum(j.get("status",{}).get("active",0) for j in jobs)
        return jsonify(jobs=len(jobs), cronjobs=len(crons), succeeded=done, failed=failed, active=active)
    except Exception as e: return jsonify(error=str(e)),500

@app.get("/api/jobs")
def jobs():
    try:
        out=[]
        for j in kj("jobs").get("items",[]):
            s=j.get("status",{}); cond=s.get("conditions",[])
            state="Complete" if any(c["type"]=="Complete" and c["status"]=="True" for c in cond) else "Failed" if any(c["type"]=="Failed" and c["status"]=="True" for c in cond) else "Running" if s.get("active") else "Pending"
            out.append(dict(name=j["metadata"]["name"],status=state,success=s.get("succeeded",0),failed=s.get("failed",0),active=s.get("active",0)))
        return jsonify(items=out)
    except Exception as e: return jsonify(error=str(e)),500

@app.get("/api/cronjobs")
def cronjobs():
    try:
        out=[]
        for c in kj("cronjobs").get("items",[]):
            s=c.get("status",{}); spec=c.get("spec",{})
            out.append(dict(name=c["metadata"]["name"],schedule=spec["schedule"],paused=spec.get("suspend",False),last=s.get("lastScheduleTime") or "Not run yet"))
        return jsonify(items=out)
    except Exception as e: return jsonify(error=str(e)),500

@app.post("/api/jobs")
def create_job():
    try:
        d=request.get_json(force=True); name=nm(d.get("name")); cmd=task(d.get("task"))
        manifest=f"""apiVersion: batch/v1
kind: Job
metadata:
  name: {name}
spec:
  backoffLimit: 2
  template:
    spec:
      restartPolicy: Never
      containers:
      - name: batch-task
        image: busybox:1.36
        command: ["/bin/sh", "-c", {json.dumps(cmd)}]
"""
        kc("apply","-f","-",input_text=manifest)
        return jsonify(message=f"Job '{name}' created in Kubernetes.")
    except Exception as e: return jsonify(error=str(e)),400

@app.post("/api/cronjobs")
def create_cron():
    try:
        d=request.get_json(force=True); name=nm(d.get("name")); schedule=(d.get("schedule") or "").strip(); cmd=task(d.get("task"))
        if not re.fullmatch(r"[0-9*/,-]+(?:\s+[0-9*/,-]+){4}",schedule):
            raise ValueError("Use a five-field cron schedule, e.g. */1 * * * *")
        manifest=f"""apiVersion: batch/v1
kind: CronJob
metadata:
  name: {name}
spec:
  schedule: {json.dumps(schedule)}
  suspend: false
  concurrencyPolicy: Forbid
  successfulJobsHistoryLimit: 3
  failedJobsHistoryLimit: 2
  jobTemplate:
    spec:
      backoffLimit: 2
      template:
        spec:
          restartPolicy: Never
          containers:
          - name: batch-task
            image: busybox:1.36
            command: ["/bin/sh", "-c", {json.dumps(cmd)}]
"""
        kc("apply","-f","-",input_text=manifest)
        return jsonify(message=f"CronJob '{name}' created.")
    except Exception as e: return jsonify(error=str(e)),400

@app.get("/api/logs/<name>")
def logs(name):
    try:
        name=nm(name); pods=kj("pods","-l",f"job-name={name}").get("items",[])
        if not pods: return jsonify(pod="",logs="Pod has not started yet. Refresh shortly.")
        pods.sort(key=lambda p:p["metadata"].get("creationTimestamp",""))
        pod=pods[-1]["metadata"]["name"]
        try: output=kc("logs",pod,"--all-containers=true")
        except Exception as e: output=str(e)
        return jsonify(pod=pod,logs=output)
    except Exception as e: return jsonify(error=str(e)),400

@app.post("/api/cronjobs/<name>/toggle")
def toggle(name):
    try:
        name=nm(name); obj=kj("cronjob",name); pause=not obj["spec"].get("suspend",False)
        kc("patch","cronjob",name,"--type=merge","-p",json.dumps({"spec":{"suspend":pause}}))
        return jsonify(message="CronJob paused." if pause else "CronJob resumed.")
    except Exception as e: return jsonify(error=str(e)),400

@app.delete("/api/jobs/<name>")
def delete_job(name):
    try: kc("delete","job",nm(name),"--ignore-not-found=true"); return jsonify(message="Job deleted.")
    except Exception as e: return jsonify(error=str(e)),400

@app.delete("/api/cronjobs/<name>")
def delete_cron(name):
    try: kc("delete","cronjob",nm(name),"--ignore-not-found=true"); return jsonify(message="CronJob deleted.")
    except Exception as e: return jsonify(error=str(e)),400

if __name__=="__main__":
    app.run(host="127.0.0.1",port=5050,debug=False)
