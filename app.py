
from flask import Flask, render_template, request, redirect, url_for, flash, send_file
import pandas as pd
import os
from datetime import datetime
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np

app = Flask(__name__)
app.secret_key = "replace_this_with_a_random_secret_key"
EXCEL_FILE = "checklist_data.xlsx"
PLOTS_DIR = os.path.join('static', 'plots')
os.makedirs(PLOTS_DIR, exist_ok=True)

USERS = {
    "admin":   {"password": "admin123", "department": "HR"},
    "leader1": {"password": "pass456",  "department": "Assembly"},
    "store01": {"password": "store789", "department": "Store"},
    "maint01": {"password": "mnt456",   "department": "Maintenance"},
    "wip01":   {"password": "wip456",   "department": "WIP"},
    "disp01":  {"password": "dsp456",   "department": "Dispatch"}
}

@app.route("/", methods=["GET"])
def login():
    return render_template("index.html")

@app.route("/checklist", methods=["POST"])
def checklist():
    username = request.form.get("username", "").strip()
    department = request.form.get("department", "").strip()
    password = request.form.get("password", "")

    user = USERS.get(username)
    if not user or user["password"] != password or user["department"] != department:
        flash("Invalid username, password, or department.")
        return redirect(url_for("login"))

    return render_template("checklist.html", username=username, department=department)

@app.route("/submit", methods=["POST"])
def submit():
    payload = {
        "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "username": request.form.get("username"),
        "department": request.form.get("department"),
        "date": request.form.get("date"),
        "line_machine": request.form.get("machine"),
        "line_leader": request.form.get("leader"),
        "shift_incharge": request.form.get("shift"),
        "process": request.form.get("process"),
        "auditor": request.form.get("auditor"),
    }
    for i in range(1, 23):
        payload[f"q{i}"] = request.form.get(f"q{i}")
        payload[f"r{i}"] = request.form.get(f"r{i}")

    new_df = pd.DataFrame([payload])
    if not os.path.exists(EXCEL_FILE):
        new_df.to_excel(EXCEL_FILE, index=False)
    else:
        try:
            old = pd.read_excel(EXCEL_FILE)
            out = pd.concat([old, new_df], ignore_index=True)
        except Exception:
            out = new_df
        out.to_excel(EXCEL_FILE, index=False)

    return render_template("success.html")

@app.route("/download", methods=["GET"])
def download():
    if not os.path.exists(EXCEL_FILE):
        flash("No data file found yet. Submit at least one checklist first.")
        return redirect(url_for("login"))
    return send_file(EXCEL_FILE, as_attachment=True)

@app.route("/analytics", methods=["GET"])
def analytics():
    if not os.path.exists(EXCEL_FILE):
        flash("No data yet. Submit at least one checklist.")
        return redirect(url_for("login"))

    df = pd.read_excel(EXCEL_FILE)

    if "timestamp" in df.columns:
        df["timestamp"] = pd.to_datetime(df["timestamp"], errors="coerce")
    if "date" in df.columns:
        df["date"] = pd.to_datetime(df["date"], errors="coerce")

    # Submissions over time
    if "date" in df.columns and df["date"].notna().any():
        by_date = df.dropna(subset=["date"]).groupby(df["date"].dt.date).size()
    else:
        by_date = df.groupby(df["timestamp"].dt.date).size() if "timestamp" in df.columns else pd.Series(dtype=int)

    plt.figure()
    by_date.sort_index().plot(kind="line", marker="o")
    plt.title("Submissions Over Time")
    plt.xlabel("Date"); plt.ylabel("Submissions"); plt.tight_layout()
    p1 = os.path.join(PLOTS_DIR, "submissions_over_time.png"); plt.savefig(p1); plt.close()

    # Department submissions
    by_dept = df["department"].value_counts().sort_index() if "department" in df.columns else pd.Series(dtype=int)
    plt.figure()
    by_dept.plot(kind="bar")
    plt.title("Submissions by Department")
    plt.xlabel("Department"); plt.ylabel("Submissions"); plt.tight_layout()
    p2 = os.path.join(PLOTS_DIR, "submissions_by_department.png"); plt.savefig(p2); plt.close()

    # Yes/No per question
    yes_counts, no_counts, labels = [], [], []
    for i in range(1, 23):
        qcol = f"q{i}"
        if qcol in df.columns:
            yes = (df[qcol] == "Yes").sum()
            no = (df[qcol] == "No").sum()
            yes_counts.append(yes); no_counts.append(no); labels.append(str(i))
    x = np.arange(len(labels))
    plt.figure(figsize=(10,5))
    plt.bar(x, yes_counts, label="Yes")
    plt.bar(x, no_counts, bottom=yes_counts, label="No")
    plt.title("Yes/No Count per Question")
    plt.xlabel("Question #"); plt.ylabel("Count"); plt.xticks(x, labels); plt.legend(); plt.tight_layout()
    p3 = os.path.join(PLOTS_DIR, "yes_no_per_question.png"); plt.savefig(p3); plt.close()

    # No-rate per question
    no_rate = [(n / (y+n) * 100 if (y+n) else 0.0) for y, n in zip(yes_counts, no_counts)]
    plt.figure(figsize=(10,5))
    plt.bar(x, no_rate)
    plt.title("No Rate per Question (%)")
    plt.xlabel("Question #"); plt.ylabel("No Rate (%)"); plt.xticks(x, labels); plt.tight_layout()
    p4 = os.path.join(PLOTS_DIR, "no_rate_per_question.png"); plt.savefig(p4); plt.close()

    return render_template("analytics.html",
        p1=url_for('static', filename='plots/submissions_over_time.png'),
        p2=url_for('static', filename='plots/submissions_by_department.png'),
        p3=url_for('static', filename='plots/yes_no_per_question.png'),
        p4=url_for('static', filename='plots/no_rate_per_question.png')
    )

if __name__ == "__main__":
    app.run(debug=True)
