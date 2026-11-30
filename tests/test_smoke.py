"""Smoke test: the package and every component import cleanly."""

import importlib

import pytest

COMPONENTS = ["common", "simulator", "devices", "gateway", "dashboard", "attacker"]


def test_package_has_version():
    import trusttwin

    assert trusttwin.__version__


@pytest.mark.parametrize("name", COMPONENTS)
def test_component_imports(name):
    importlib.import_module(f"trusttwin.{name}")
