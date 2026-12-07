"""The TMDL validator must pass the real model and catch each kind of standards breach."""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest

from scripts.validate_tmdl import load_model, main, measure_catalog, parse_table, validate

DEFINITION = Path(__file__).resolve().parent.parent / "RetailSales.SemanticModel" / "definition"


@pytest.fixture
def model_copy(tmp_path: Path) -> Path:
    """A writable copy of the model definition, for breaking on purpose."""
    target = tmp_path / "definition"
    shutil.copytree(DEFINITION, target)
    return target


def _edit(path: Path, old: str, new: str) -> None:
    text = path.read_text(encoding="utf-8")
    assert old in text, f"test setup: {old!r} not found in {path.name}"
    path.write_text(text.replace(old, new, 1), encoding="utf-8")


def _rules(definition: Path) -> set[str]:
    return {issue.rule for issue in validate(load_model(definition))}


def test_real_model_passes_all_rules() -> None:
    model = load_model(DEFINITION)
    assert validate(model) == []
    assert len(model.measures) >= 20
    assert main([str(DEFINITION)]) == 0


def test_parser_reads_multiline_measure_and_properties() -> None:
    table = parse_table((DEFINITION / "tables" / "Sales.tmdl").read_text(encoding="utf-8"))
    fytd = next(m for m in table.measures if m.name == "Sales FYTD")
    assert "REMOVEFILTERS" in fytd.expression
    assert fytd.properties["displayFolder"] == "2. Time Intelligence"
    assert fytd.description.startswith("Australian financial-year-to-date")


def test_missing_description_is_reported(model_copy: Path) -> None:
    _edit(model_copy / "tables" / "Sales.tmdl", "\t/// Number of units sold.\n", "")
    assert "measure-description" in _rules(model_copy)


def test_missing_format_string_is_reported(model_copy: Path) -> None:
    _edit(model_copy / "tables" / "Sales.tmdl", "\t\tformatString: #,0\n\t\tdisplayFolder: 1. Base Measures", "\t\tdisplayFolder: 1. Base Measures")
    assert "measure-format" in _rules(model_copy)


def test_missing_display_folder_is_reported(model_copy: Path) -> None:
    _edit(model_copy / "tables" / "Sales.tmdl", "\t\tdisplayFolder: 5. Population\n", "")
    assert "measure-folder" in _rules(model_copy)


def test_broken_measure_reference_is_reported(model_copy: Path) -> None:
    _edit(model_copy / "tables" / "Sales.tmdl", "[Total Sales] - [Total Cost]", "[Total Sales] - [Total Costs]")
    assert "measure-reference" in _rules(model_copy)


def test_relationship_to_missing_column_is_reported(model_copy: Path) -> None:
    _edit(model_copy / "relationships.tmdl", "toColumn: Product.'Product ID'", "toColumn: Product.'Product Key'")
    assert "relationship" in _rules(model_copy)


def test_visible_foreign_key_is_reported(model_copy: Path) -> None:
    _edit(
        model_copy / "tables" / "Store.tmdl",
        "\tcolumn 'State Code'\n\t\tdataType: string\n\t\tisHidden\n",
        "\tcolumn 'State Code'\n\t\tdataType: string\n",
    )
    assert "hidden-foreign-key" in _rules(model_copy)


def test_unmarked_date_table_is_reported(model_copy: Path) -> None:
    _edit(model_copy / "tables" / "Date.tmdl", "\tdataCategory: Time\n", "")
    assert "date-table" in _rules(model_copy)


def test_role_on_unknown_table_is_reported(model_copy: Path) -> None:
    _edit(model_copy / "roles" / "Regional Manager.tmdl", "tablePermission State =", "tablePermission Region =")
    assert "role" in _rules(model_copy)


def test_cli_fails_and_catalog_lists_every_measure(model_copy: Path, tmp_path: Path) -> None:
    _edit(model_copy / "tables" / "Sales.tmdl", "\t/// Number of units sold.\n", "")
    catalog = tmp_path / "measures.md"
    assert main([str(model_copy), "--catalog", str(catalog)]) == 1
    text = catalog.read_text(encoding="utf-8")
    assert all(f"| {m.name} |" in text for m in load_model(model_copy).measures)
    assert measure_catalog(load_model(DEFINITION)).count("\n") == len(load_model(DEFINITION).measures) + 2
