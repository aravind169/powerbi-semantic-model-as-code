"""Validate a TMDL semantic model against the team's modelling standards.

This is a lightweight, dependency-free linter designed to run in CI on every
pull request. It reads the TMDL text files directly (no Power BI needed) and checks:

* every measure has a description, a format string and a display folder
* measure names are unique and don't clash with column names in their table
* measures only reference measures that exist (catches broken renames)
* relationships point at tables and columns that exist
* foreign-key columns on the many side of a relationship are hidden
* a date table is marked (``dataCategory: Time`` plus an ``isKey`` column)
* every role defines at least one table permission on an existing table

Usage::

    python scripts/validate_tmdl.py RetailSales.SemanticModel/definition
    python scripts/validate_tmdl.py RetailSales.SemanticModel/definition --catalog docs/measures.md
"""

from __future__ import annotations

import argparse
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

NAME = r"(?:'(?:[^']|'')+'|[^\s=']+)"
OBJECT_LINE = re.compile(rf"^(measure|column|partition|hierarchy|tablePermission)\s+({NAME})")
MEASURE_REF = re.compile(r"(?<![\w'\]])\[([^\]]+)\]")


def unquote(name: str) -> str:
    """'Total Sales' -> Total Sales (TMDL escapes a quote by doubling it)."""
    name = name.strip()
    if name.startswith("'") and name.endswith("'"):
        return name[1:-1].replace("''", "'")
    return name


def indent_of(line: str) -> int:
    return len(line) - len(line.lstrip("\t"))


@dataclass
class Measure:
    table: str
    name: str
    expression: str = ""
    description: str = ""
    properties: dict[str, str] = field(default_factory=dict)


@dataclass
class Table:
    name: str
    columns: dict[str, dict[str, str]] = field(default_factory=dict)
    measures: list[Measure] = field(default_factory=list)
    properties: dict[str, str] = field(default_factory=dict)


@dataclass
class Model:
    tables: dict[str, Table] = field(default_factory=dict)
    relationships: list[dict[str, str]] = field(default_factory=list)
    roles: dict[str, list[str]] = field(default_factory=dict)

    @property
    def measures(self) -> list[Measure]:
        return [m for t in self.tables.values() for m in t.measures]


@dataclass(frozen=True)
class Issue:
    rule: str
    location: str
    message: str

    def __str__(self) -> str:
        return f"[{self.rule}] {self.location}: {self.message}"


def _parse_property(text: str) -> tuple[str, str]:
    key, _, value = text.partition(":")
    return key.strip(), value.strip()


def parse_table(text: str) -> Table:
    """Parse one ``tables/*.tmdl`` file into columns, measures and table properties."""
    lines = text.splitlines()
    table: Table | None = None
    current: dict | Measure | None = None
    in_expression = False
    pending_description: list[str] = []

    for line in lines:
        stripped = line.strip()
        depth = indent_of(line)
        if not stripped:
            continue
        if stripped.startswith("///"):
            pending_description.append(stripped[3:].strip())
            continue
        if depth == 0 and stripped.startswith("table "):
            table = Table(name=unquote(stripped[len("table "):]))
            pending_description = []
            continue
        if table is None:
            continue
        if depth == 1:
            in_expression = False
            match = OBJECT_LINE.match(stripped)
            kind, name = (match.group(1), unquote(match.group(2))) if match else (None, None)
            if kind == "measure":
                expression = stripped.split("=", 1)[1].strip() if "=" in stripped else ""
                current = Measure(table.name, name, expression, " ".join(pending_description))
                table.measures.append(current)
                in_expression = expression == ""
            elif kind == "column":
                current = {}
                table.columns[name] = current
            elif kind is None and ":" in stripped:
                key, value = _parse_property(stripped)
                table.properties[key] = value
                current = None
            elif kind is None:
                table.properties[stripped] = "true"
                current = None
            else:
                current = None
            pending_description = []
            continue
        if depth == 2 and current is not None:
            in_expression = False
            key, value = _parse_property(stripped) if ":" in stripped else (stripped, "true")
            props = current.properties if isinstance(current, Measure) else current
            props[key] = value
            continue
        if depth >= 3 and in_expression and isinstance(current, Measure):
            current.expression += " " + stripped
    if table is None:
        raise ValueError("no 'table' declaration found")
    return table


def parse_relationships(text: str) -> list[dict[str, str]]:
    relationships: list[dict[str, str]] = []
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith("relationship "):
            relationships.append({"name": stripped.split(" ", 1)[1]})
        elif relationships and ":" in stripped:
            key, value = _parse_property(stripped)
            relationships[-1][key] = value
    return relationships


def split_column_ref(ref: str) -> tuple[str, str]:
    """Sales.'Order Date' -> ('Sales', 'Order Date')."""
    match = re.match(rf"^({NAME})\.({NAME})$", ref.strip())
    if not match:
        raise ValueError(f"cannot parse column reference {ref!r}")
    return unquote(match.group(1)), unquote(match.group(2))


def parse_role(text: str) -> tuple[str, list[str]]:
    name, permissions = "", []
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith("role "):
            name = unquote(stripped[len("role "):])
        match = OBJECT_LINE.match(stripped)
        if match and match.group(1) == "tablePermission":
            permissions.append(unquote(match.group(2)))
    return name, permissions


def load_model(definition_dir: Path) -> Model:
    """Read every TMDL file under a semantic model's ``definition`` folder."""
    model = Model()
    for path in sorted((definition_dir / "tables").glob("*.tmdl")):
        table = parse_table(path.read_text(encoding="utf-8"))
        model.tables[table.name] = table
    relationships_file = definition_dir / "relationships.tmdl"
    if relationships_file.exists():
        model.relationships = parse_relationships(relationships_file.read_text(encoding="utf-8"))
    for path in sorted((definition_dir / "roles").glob("*.tmdl")):
        name, permissions = parse_role(path.read_text(encoding="utf-8"))
        model.roles[name] = permissions
    return model


# --- Rules ------------------------------------------------------------------------


def check_measure_metadata(model: Model) -> list[Issue]:
    issues = []
    for m in model.measures:
        location = f"{m.table}[{m.name}]"
        if not m.description:
            issues.append(Issue("measure-description", location, "add a /// description above the measure"))
        if "formatString" not in m.properties:
            issues.append(Issue("measure-format", location, "add a formatString"))
        if "displayFolder" not in m.properties:
            issues.append(Issue("measure-folder", location, "add a displayFolder"))
    return issues


def check_measure_names(model: Model) -> list[Issue]:
    issues, seen = [], set()
    for m in model.measures:
        key = m.name.lower()
        if key in seen:
            issues.append(Issue("measure-unique", f"{m.table}[{m.name}]", "measure name is used more than once"))
        seen.add(key)
        if m.name in model.tables[m.table].columns:
            issues.append(Issue("measure-unique", f"{m.table}[{m.name}]", "measure has the same name as a column"))
    return issues


def check_measure_references(model: Model) -> list[Issue]:
    known = {m.name.lower() for m in model.measures}
    issues = []
    for m in model.measures:
        for ref in MEASURE_REF.findall(m.expression):
            if ref.lower() not in known:
                issues.append(Issue("measure-reference", f"{m.table}[{m.name}]", f"references unknown measure [{ref}]"))
    return issues


def check_relationships(model: Model) -> list[Issue]:
    issues = []
    for rel in model.relationships:
        for end in ("fromColumn", "toColumn"):
            if end not in rel:
                issues.append(Issue("relationship", rel["name"], f"missing {end}"))
                continue
            table, column = split_column_ref(rel[end])
            if table not in model.tables or column not in model.tables[table].columns:
                issues.append(Issue("relationship", rel["name"], f"{rel[end]} does not exist"))
            elif end == "fromColumn" and "isHidden" not in model.tables[table].columns[column]:
                issues.append(Issue("hidden-foreign-key", rel["name"], f"hide foreign key column {rel[end]}"))
    return issues


def check_date_table(model: Model) -> list[Issue]:
    for table in model.tables.values():
        if table.properties.get("dataCategory") == "Time" and any("isKey" in c for c in table.columns.values()):
            return []
    return [Issue("date-table", "model", "mark a date table (dataCategory: Time and an isKey date column)")]


def check_roles(model: Model) -> list[Issue]:
    issues = []
    for role, tables in model.roles.items():
        if not tables:
            issues.append(Issue("role", role, "role has no tablePermission, so it filters nothing"))
        for table in tables:
            if table not in model.tables:
                issues.append(Issue("role", role, f"tablePermission on unknown table '{table}'"))
    return issues


RULES = (
    check_measure_metadata,
    check_measure_names,
    check_measure_references,
    check_relationships,
    check_date_table,
    check_roles,
)


def validate(model: Model) -> list[Issue]:
    return [issue for rule in RULES for issue in rule(model)]


def measure_catalog(model: Model) -> str:
    """Markdown table of every measure, grouped by display folder."""
    rows = sorted(model.measures, key=lambda m: (m.properties.get("displayFolder", ""), m.name))
    lines = ["| Display folder | Measure | Format | Description |", "| --- | --- | --- | --- |"]
    for m in rows:
        fmt = m.properties.get("formatString", "").replace("\\", "").replace("|", "\\|")
        lines.append(f"| {m.properties.get('displayFolder', '')} | {m.name} | `{fmt}` | {m.description} |")
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("definition_dir", type=Path, help="path to <Model>.SemanticModel/definition")
    parser.add_argument("--catalog", type=Path, help="also write a Markdown measure catalogue here")
    args = parser.parse_args(argv)

    model = load_model(args.definition_dir)
    issues = validate(model)
    if args.catalog:
        args.catalog.write_text(measure_catalog(model), encoding="utf-8")
    print(
        f"Checked {len(model.tables)} tables, {len(model.measures)} measures, "
        f"{len(model.relationships)} relationships, {len(model.roles)} roles."
    )
    for issue in issues:
        print(issue)
    print("TMDL validation passed." if not issues else f"{len(issues)} issue(s) found.")
    return 1 if issues else 0


if __name__ == "__main__":
    sys.exit(main())
