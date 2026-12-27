from hashlib import sha256
from html import escape
from io import BytesIO
from zipfile import ZIP_DEFLATED, ZipFile
import json


MAX_PACKAGE_BYTES = 20 * 1024 * 1024
MAX_PREVIEW_ROWS = 200


class PackageError(ValueError):
    pass


def json_bytes(value) -> bytes:

    return json.dumps(
        value,
        ensure_ascii=False,
        indent=2,
        allow_nan=False,
    ).encode("utf-8")


def esc(value) -> str:
    return escape(str(value), quote=True)


def html_page(title: str, body: str) -> bytes:

    content = f"""<!DOCTYPE html>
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
<title>{esc(title)}</title>
<style>
body {{
    font-family: Arial, sans-serif;
    color: #172033;
    background: #f4f6f9;
    padding: 24px;
    line-height: 1.6;
}}
main {{
    max-width: 1200px;
    background: white;
    margin: auto;
    padding: 30px;
    border-radius: 12px;
}}
h1, h2 {{ color: #173c78; }}
a {{ color: #2563eb; }}
table {{
    width: 100%;
    border-collapse: collapse;
    font-size: 13px;
}}
th, td {{
    text-align: left;
    padding: 10px;
    border-bottom: 1px solid #dce3ec;
    overflow-wrap: anywhere;
}}
th {{ background: #edf2f7; }}
.table-wrap {{ overflow-x: auto; }}
.notice {{
    padding: 15px;
    background: #fffbeb;
    border-left: 4px solid #d97706;
}}
</style>
</head>
<body>
<main>
{body}
</main>
</body>
</html>
"""

    return content.encode("utf-8")


def render_dataset_preview(
    name: str,
    columns,
    records,
) -> bytes:

    headers = "".join(
        f"<th>{esc(column)}</th>"
        for column in columns
    )

    rows = []

    for index, record in enumerate(
        records[:MAX_PREVIEW_ROWS],
        start=1,
    ):

        cells = "".join(
            f"<td>{esc(record.get(column) if record.get(column) is not None else '')}</td>"
            for column in columns
        )

        rows.append(
            f"<tr><td>{index}</td>{cells}</tr>"
        )

    body = f"""
    <p><a href="../index.html">Recovery workspace</a></p>

    <h1>{esc(name)}</h1>

    <p>
    Showing {min(len(records), MAX_PREVIEW_ROWS)}
    of {len(records)} records.
    The accompanying JSON file contains the complete
    exported dataset.
    </p>

    <div class="table-wrap">
    <table>
    <thead>
    <tr><th>Row</th>{headers}</tr>
    </thead>
    <tbody>
    {"".join(rows)}
    </tbody>
    </table>
    </div>
    """

    return html_page(name, body)


def render_workspace_index(
    simulation_name: str,
    datasets: list[dict],
) -> bytes:

    items = []

    for dataset in datasets:

        states = "; ".join(
            f"{item['node_id']}: {item['effective_state']}"
            for item in dataset["decisions"]
        )

        if not states:
            states = "No evidence decision"

        items.append(
            "<tr>"
            f"<td>{esc(dataset['name'])}</td>"
            f"<td>{dataset['row_count']}</td>"
            f"<td>{esc(states)}</td>"
            f"<td><a href='{esc(dataset['preview_file'])}'>"
            "View records</a></td>"
            f"<td><a href='{esc(dataset['data_file'])}'>"
            "Full JSON</a></td>"
            "</tr>"
        )

    body = f"""
    <h1>ExitDrill Offline Recovery Workspace</h1>

    <h2>{esc(simulation_name)}</h2>

    <p>
    This package documents a historical disruption
    simulation and contains explicitly selected datasets.
    </p>

    <h2>Recovery Datasets</h2>

    <div class="table-wrap">
    <table>
      <thead>
        <tr>
          <th>Dataset</th>
          <th>Records</th>
          <th>Historical evidence state</th>
          <th>Preview</th>
          <th>Full data</th>
        </tr>
      </thead>
      <tbody>
        {"".join(items)}
      </tbody>
    </table>
    </div>

    <h2>Supporting Documents</h2>

    <ul>
      <li><a href="impact-report.html">
          Business Impact Report</a></li>
      <li><a href="graph.json">
          Dependency Graph</a></li>
      <li><a href="simulation.json">
          Evidence-Linked Simulation</a></li>
      <li><a href="manifest.json">
          Package Manifest</a></li>
      <li><a href="README.txt">
          Recovery Package Instructions</a></li>
    </ul>

    <div class="notice">
    Historical verification results are not proof of
    current operational readiness. This package may
    contain sensitive data and must be protected.
    </div>
    """

    return html_page(
        "ExitDrill Recovery Workspace",
        body,
    )


def build_recovery_package(
    files: dict[str, bytes],
    metadata: dict,
) -> bytes:

    if "manifest.json" in files:
        raise PackageError(
            "Manifest is generated automatically"
        )

    entries = []

    for path, content in sorted(files.items()):

        if (
            path.startswith("/")
            or "\\" in path
            or any(
                part in ("", ".", "..")
                for part in path.split("/")
            )
        ):
            raise PackageError(
                "Unsafe archive file path"
            )

        entries.append({
            "path": path,
            "size_bytes": len(content),
            "sha256": sha256(content).hexdigest(),
        })

    manifest = {
        **metadata,
        "format_version": "exitdrill-package-v1",
        "files": entries,
    }

    archive_files = {
        **files,
        "manifest.json": json_bytes(manifest),
    }

    if sum(
        len(content)
        for content in archive_files.values()
    ) > MAX_PACKAGE_BYTES:

        raise PackageError(
            "Package exceeds uncompressed size limit"
        )

    buffer = BytesIO()

    with ZipFile(
        buffer,
        mode="w",
        compression=ZIP_DEFLATED,
        compresslevel=6,
    ) as archive:

        for path, content in sorted(
            archive_files.items()
        ):
            archive.writestr(
                path,
                content,
            )

    return buffer.getvalue()
