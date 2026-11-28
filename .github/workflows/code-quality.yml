import os
from pathlib import Path
from datetime import datetime, timezone
import requests
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle

OUT = Path("output/Code_Quality_Report.pdf")
OUT.parent.mkdir(parents=True, exist_ok=True)

def env(name, default="Not configured"):
    return os.getenv(name) or default

def sonar_get(path, params=None):
    host = os.getenv("SONAR_HOST_URL", "").rstrip("/")
    token = os.getenv("SONAR_TOKEN", "")
    if not host or not token:
        return {}
    response = requests.get(
        f"{host}/api/{path}",
        params=params,
        auth=(token, ""),
        timeout=30,
    )
    response.raise_for_status()
    return response.json()

def fetch_sonar_data():
    project = os.getenv("SONAR_PROJECT_KEY", "")
    if not project:
        return {}, [], "UNKNOWN"
    measures = {}
    issues = []
    gate = "UNKNOWN"
    try:
        data = sonar_get("measures/component", {
            "component": project,
            "metricKeys": ",".join([
                "bugs", "vulnerabilities", "code_smells", "coverage",
                "duplicated_lines_density", "ncloc", "reliability_rating",
                "security_rating", "sqale_rating"
            ])
        })
        measures = {
            item["metric"]: item.get("value", "N/A")
            for item in data.get("component", {}).get("measures", [])
        }
    except Exception as exc:
        measures["API note"] = f"Could not retrieve measures: {exc}"

    try:
        issue_data = sonar_get("issues/search", {
            "componentKeys": project, "ps": 20, "resolved": "false"
        })
        issues = issue_data.get("issues", [])
    except Exception as exc:
        measures["Issues API note"] = f"Could not retrieve issues: {exc}"

    try:
        gate_data = sonar_get("qualitygates/project_status", {"projectKey": project})
        gate = gate_data.get("projectStatus", {}).get("status", "UNKNOWN")
    except Exception as exc:
        measures["Quality Gate API note"] = f"Could not retrieve gate: {exc}"
    return measures, issues, gate

def main():
    measures, issues, gate = fetch_sonar_data()
    build_exit = env("MAVEN_EXIT_CODE", "1")
    build_status = "PASSED" if build_exit == "0" else "FAILED"
    overall = "PASSED" if build_status == "PASSED" and gate == "OK" else "FAILED / REVIEW REQUIRED"

    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle(name="Small", parent=styles["BodyText"], fontSize=8, leading=11))
    story = [
        Paragraph("Code Quality Report", styles["Title"]),
        Paragraph(f"Generated: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}", styles["Small"]),
        Spacer(1, 7*mm),
    ]

    metadata = [
        ["Repository", env("GITHUB_REPOSITORY")],
        ["Branch / ref", env("GITHUB_REF_NAME")],
        ["Commit", env("GITHUB_SHA")],
        ["Triggered by", env("GITHUB_ACTOR")],
        ["Workflow run", env("GITHUB_RUN_ID")],
        ["Build + test + analysis command", build_status],
        ["SonarQube Quality Gate", gate],
        ["Overall result", overall],
    ]
    table = Table(metadata, colWidths=[52*mm, 120*mm])
    table.setStyle(TableStyle([
        ("BACKGROUND", (0,0), (0,-1), colors.HexColor("#EAF0F6")),
        ("GRID", (0,0), (-1,-1), 0.4, colors.HexColor("#B8C4D1")),
        ("VALIGN", (0,0), (-1,-1), "TOP"),
        ("PADDING", (0,0), (-1,-1), 7),
        ("FONTNAME", (0,0), (0,-1), "Helvetica-Bold"),
    ]))
    story += [Paragraph("Execution summary", styles["Heading2"]), table, Spacer(1, 6*mm)]

    story.append(Paragraph("SonarQube metrics", styles["Heading2"]))
    metric_rows = [["Metric", "Value"]]
    labels = {
        "bugs":"Bugs", "vulnerabilities":"Vulnerabilities", "code_smells":"Code smells",
        "coverage":"Coverage (%)", "duplicated_lines_density":"Duplicated lines (%)",
        "ncloc":"Lines of code", "reliability_rating":"Reliability rating",
        "security_rating":"Security rating", "sqale_rating":"Maintainability rating"
    }
    for key, label in labels.items():
        metric_rows.append([label, str(measures.get(key, "N/A"))])
    for key in ("API note", "Issues API note", "Quality Gate API note"):
        if key in measures:
            metric_rows.append([key, str(measures[key])[:250]])
    mt = Table(metric_rows, colWidths=[75*mm, 97*mm], repeatRows=1)
    mt.setStyle(TableStyle([
        ("BACKGROUND", (0,0), (-1,0), colors.HexColor("#23395B")),
        ("TEXTCOLOR", (0,0), (-1,0), colors.white),
        ("GRID", (0,0), (-1,-1), 0.4, colors.HexColor("#B8C4D1")),
        ("ROWBACKGROUNDS", (0,1), (-1,-1), [colors.white, colors.HexColor("#F5F7FA")]),
        ("PADDING", (0,0), (-1,-1), 6),
    ]))
    story += [mt, Spacer(1, 6*mm), Paragraph("Open issues (up to 20)", styles["Heading2"])]

    if issues:
        rows = [["Type", "Severity", "Component", "Message"]]
        for issue in issues:
            rows.append([
                str(issue.get("type", "")),
                str(issue.get("severity", "")),
                str(issue.get("component", "").split(":")[-1])[:55],
                str(issue.get("message", ""))[:180],
            ])
        it = Table(rows, colWidths=[25*mm, 25*mm, 52*mm, 70*mm], repeatRows=1)
        it.setStyle(TableStyle([
            ("BACKGROUND", (0,0), (-1,0), colors.HexColor("#23395B")),
            ("TEXTCOLOR", (0,0), (-1,0), colors.white),
            ("GRID", (0,0), (-1,-1), 0.3, colors.grey),
            ("FONTSIZE", (0,0), (-1,-1), 7),
            ("VALIGN", (0,0), (-1,-1), "TOP"),
            ("PADDING", (0,0), (-1,-1), 4),
        ]))
        story.append(it)
    else:
        story.append(Paragraph("No open issues returned, or issue details were unavailable.", styles["BodyText"]))

    story += [
        Spacer(1, 7*mm),
        Paragraph("Report notes", styles["Heading2"]),
        Paragraph(
            "This report is generated from the current GitHub Actions run and SonarQube Web API. "
            "SonarQube metrics can be unavailable if analysis did not complete, the token lacks "
            "permissions, or the project key/URL is incorrect. Review the workflow logs and "
            "SonarQube project dashboard before making release decisions.",
            styles["Small"]
        ),
        Spacer(1, 3*mm),
        Paragraph(f"SonarQube project: {env('SONAR_PROJECT_KEY')}", styles["Small"]),
        Paragraph(f"Dashboard: {env('SONAR_HOST_URL')}/dashboard?id={env('SONAR_PROJECT_KEY')}", styles["Small"]),
    ]
    SimpleDocTemplate(str(OUT), pagesize=A4, rightMargin=16*mm, leftMargin=16*mm,
                      topMargin=15*mm, bottomMargin=15*mm).build(story)
    print(f"Created {OUT}")

if __name__ == "__main__":
    main()
