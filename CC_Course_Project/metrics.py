import pandas as pd

def summarize(df):
    scheduled = df[df["Status"] == "Scheduled"]
    high = scheduled[scheduled["Priority"] == "High"]

    return {
        "Scheduled workloads": len(scheduled),
        "Pending workloads": len(df) - len(scheduled),
        "Mean estimated risk": scheduled["Risk Score"].mean(),
        "High-priority estimated risk": high["Risk Score"].mean()
    }

def compare(standard, intelligent):
    return pd.DataFrame({
        "First-fit": summarize(standard),
        "Intelligent": summarize(intelligent)
    })

def reduction(old, new):
    if pd.isna(old) or pd.isna(new) or old == 0:
        return None
    return (old - new) / old * 100
