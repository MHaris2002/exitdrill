from html import escape

from backend.app.engine.reporting import BusinessImpactReport


def esc(value: object) -> str:
    return escape(str(value), quote=True)


def percentage(value: float | None) -> str:
    if value is None:
        return "Not applicable"

    return f"{value:g}%"


def render_report_html(
    report: BusinessImpactReport,
) -> str:

    rows = []

    for node in report.nodes:

        requirements = []

        for group in node.non_available_requirements:

            alternatives = ", ".join(
                f"{node_id}: {status.value}"
                for node_id, status in group.alternatives
            )

            requirements.append(
                f"{group.group_id}: "
                f"{group.status.value} "
                f"({alternatives})"
            )

        explanation = "; ".join(requirements) or "-"

        rows.append(
            "<tr>"
            f"<td>{esc(node.label)}</td>"
            f"<td>{esc(node.kind)}</td>"
            f"<td>{'Yes' if node.critical else 'No'}</td>"
            f"<td>{esc(node.baseline_status.value)}</td>"
            f"<td>{esc(node.scenario_status.value)}</td>"
            f"<td>{esc(node.impact_type.replace('_', ' '))}</td>"
            f"<td>{esc(explanation)}</td>"
            "</tr>"
        )

    node_rows = "".join(rows)

    recommendations = "".join(
        f"<li>{esc(item)}</li>"
        for item in report.recommendations
    )

    critical = report.critical_processes

    before = percentage(
        report.critical_availability_before_pct
    )

    after = percentage(
        report.critical_availability_after_pct
    )

    created_at = report.created_at.isoformat()

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport"
      content="width=device-width, initial-scale=1">

<meta http-equiv="Content-Security-Policy"
      content="default-src 'none';
               style-src 'unsafe-inline';
               base-uri 'none';
               form-action 'none'">

<title>ExitDrill - {esc(report.name)}</title>

<style>
* {{ box-sizing: border-box; }}

body {{
    font-family: Arial, sans-serif;
    color: #172033;
    background: #f4f6f9;
    line-height: 1.6;
    margin: 0;
    padding: 35px 18px;
}}

main {{
    max-width: 1100px;
    margin: auto;
    background: white;
    padding: 36px;
    border-radius: 12px;
}}

header {{
    border-bottom: 3px solid #2563eb;
    padding-bottom: 20px;
    margin-bottom: 28px;
}}

h1, h2 {{ line-height: 1.3; }}

.brand {{
    color: #2563eb;
    font-size: 24px;
    font-weight: bold;
}}

.metadata {{
    color: #526174;
    font-size: 12px;
    overflow-wrap: anywhere;
}}

.metrics {{
    display: grid;
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 15px;
    margin: 25px 0;
}}

.metric {{
    border: 1px solid #dce3ec;
    background: #f8fafc;
    border-radius: 8px;
    padding: 18px;
}}

.metric strong {{
    display: block;
    font-size: 32px;
    color: #1d4ed8;
}}

.table-wrap {{ overflow-x: auto; }}

table {{
    width: 100%;
    border-collapse: collapse;
    font-size: 13px;
}}

th, td {{
    border-bottom: 1px solid #dce3ec;
    padding: 11px;
    text-align: left;
    overflow-wrap: anywhere;
}}

th {{ background: #edf2f7; }}

li {{ margin-bottom: 10px; }}

.notice {{
    background: #fffbeb;
    padding: 16px;
    border-left: 4px solid #d97706;
    margin-top: 30px;
}}

@media (max-width: 600px) {{
    main {{ padding: 20px; }}
    .metrics {{ grid-template-columns: 1fr; }}
}}

@media print {{
    body {{ background: white; padding: 0; }}
    main {{ max-width: none; padding: 0; }}
    .metric, tr {{ break-inside: avoid; }}
    .table-wrap {{ overflow: visible; }}
    table {{ font-size: 10px; }}
}}
</style>
</head>

<body>
<main>

<header>
    <div class="brand">ExitDrill</div>
    <h1>Business Impact Report</h1>
    <h2>{esc(report.name)}</h2>
    <div class="metadata">
        Simulation ID: {esc(report.simulation_id)}<br>
        Graph ID: {esc(report.graph_id)}<br>
        Engine: {esc(report.engine_version)}<br>
        Simulation date: {esc(created_at)}
    </div>
</header>

<section>
    <h2>Executive Summary</h2>
    <p>{esc(report.executive_summary)}</p>
</section>

<section class="metrics">
    <div class="metric">
        Critical availability before
        <strong>{esc(before)}</strong>
    </div>

    <div class="metric">
        Critical availability after
        <strong>{esc(after)}</strong>
    </div>

    <div class="metric">
        Injected failures
        <strong>{len(report.direct_failure_ids)}</strong>
    </div>

    <div class="metric">
        Cascading impacts
        <strong>{len(report.cascading_impact_ids)}</strong>
    </div>
</section>

<section>
    <h2>Critical Process Impact</h2>
    <p>
        Available: {critical.scenario.available} |
        Unavailable: {critical.scenario.unavailable} |
        Unknown: {critical.scenario.unknown}
    </p>
</section>

<section>
    <h2>Dependency Analysis</h2>

    <div class="table-wrap">
        <table>
            <thead>
                <tr>
                    <th>Component</th>
                    <th>Type</th>
                    <th>Critical</th>
                    <th>Baseline</th>
                    <th>Scenario</th>
                    <th>Impact</th>
                    <th>Explanation</th>
                </tr>
            </thead>
            <tbody>{node_rows}</tbody>
        </table>
    </div>
</section>

<section>
    <h2>Recommended Actions</h2>
    <ul>{recommendations}</ul>
</section>

<section class="notice">
    <strong>Simulation limitations</strong>
    <p>{esc(report.assumption)}</p>
</section>

</main>
</body>
</html>
"""
