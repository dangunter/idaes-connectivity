###############################################################################
# PrOMMiS was produced under the DOE Process Optimization and Modeling
# for Minerals Sustainability (“PrOMMiS”) initiative, and is
# Copyright © 2024-2025 by the software owners: The Regents of the
# University of California, through Lawrence Berkeley National
# Laboratory, National Technology & Engineering Solutions of Sandia, LLC,
# Carnegie Mellon University, West Virginia University Research
# Corporation, University of Notre Dame, and Georgia Institute of
# Technology. All rights reserved.
###############################################################################
"""
Tests for the icons module in idaes_connectivity.
"""

from types import SimpleNamespace
import pytest
from idaes.models.unit_models.cstr import CSTR
from idaes.models.unit_models.pressure_changer import PressureChanger

from idaes_connectivity import icons

__author__ = "Dan Gunter (LBNL)"


class FakeUnit1:
    pass


class FakeUnit2:
    pass


@pytest.fixture
def fake_units():
    return {"1": FakeUnit1, "2": FakeUnit2}


@pytest.fixture
def cstr_obj():
    return CSTR()


sc_data = SimpleNamespace(
    npm_package="prommis/idaes-icons",
    npm_version="0.1.1",
    pkg="idaes.models.unit_models",
)


@pytest.fixture
def simple_config():
    C = icons.IconConfig  # nickname
    cfg = f"""{C._K_GROUPS}:
    idaes:
        {C._K_IS_DEFAULT}: true
        {C._K_DEFAULT_ICON}: "box"
        {C._K_DEFAULT_PACKAGE}: idaes.models.unit_models
        {C._K_NPM_PACKAGE_NAME}: {sc_data.npm_package}
        {C._K_NPM_PACKAGE_VERSION}: {sc_data.npm_version}
        {C._K_CLASS_ICONS}:
            cstr.CSTR: icon1
            $idaes.models.unit_models.ExampleClass: icon2
            heat_exchanger_1D.HeatExchanger1D: icon3/variant1
            
    test:
        {C._K_DEFAULT_PACKAGE}: idaes_connectivity.tests.test_icons
        {C._K_NPM_PACKAGE_NAME}: {sc_data.npm_package}
        {C._K_NPM_PACKAGE_VERSION}: {sc_data.npm_version}
        {C._K_CLASS_ICONS}:
            FakeUnit1: icon/1
            FakeUnit2: icon/2
        """
    return icons.IconConfig(cfg)


@pytest.mark.unit
def test_get_icon_class(simple_config, cstr_obj):
    name = simple_config.get_icon_class(cstr_obj)
    assert name == "idaes.models.unit_models.cstr.CSTR"

    name = simple_config.get_icon_class("heat_exchanger_1D.HeatExchanger1D")
    assert name == "heat_exchanger_1D.HeatExchanger1D"


@pytest.mark.unit
def test_get_icon(simple_config, cstr_obj, fake_units):
    icon = simple_config.get_icon(cstr_obj)
    assert icon
    assert icon.class_name == "idaes.models.unit_models.cstr.CSTR"
    assert icon.base_name == "icon1"
    assert icon.name == icon.base_name
    assert icon.npm_package_name == sc_data.npm_package
    assert icon.npm_version == sc_data.npm_version

    icon = simple_config.get_icon(f"{sc_data.pkg}.heat_exchanger_1D.HeatExchanger1D")
    assert icon
    assert icon.base_name == "icon3"
    assert icon.extra_name == "variant1"
    assert icon.name == "icon3-variant1"

    for variant in "1", "2":
        fake_unit = fake_units[variant]
        name = simple_config.get_icon_class(fake_unit)
        assert name == FakeUnit1.__module__ + ".FakeUnit" + variant
        icon = simple_config.get_icon(fake_unit, group="test")
        assert icon.base_name == "icon"
        assert icon.extra_name == variant

    # not in group
    with pytest.raises(ValueError):
        _ = simple_config.get_icon(None)
    for group in ("idaes", "test"):
        for bad in ("", "not_found"):
            icon = simple_config.get_icon(bad, group=group)
            if group == "idaes":
                # default icon should be non-empty
                assert icon == simple_config.default_icon()
                assert icon is not None
            assert icon == simple_config.default_icon(group)

    # not in group (wrong group)
    assert simple_config.get_icon(
        FakeUnit1, group="idaes"
    ) == simple_config.default_icon("idaes")

    # no such group
    with pytest.raises(ValueError):
        _ = simple_config.get_icon("", group="does-not-exist")


@pytest.mark.unit
def test_bad_configs():
    C = icons.IconConfig
    cfg = {
        C._K_GROUPS: {
            "idaes": {
                C._K_IS_DEFAULT: True,
                C._K_DEFAULT_ICON: "box",
                C._K_DEFAULT_PACKAGE: "idaes.models.unit_models",
                C._K_NPM_PACKAGE_NAME: sc_data.npm_package,
                C._K_NPM_PACKAGE_VERSION: sc_data.npm_version,
                C._K_CLASS_ICONS: {"cstr.CSTR": "icon1"},
            },
            "test": {
                C._K_DEFAULT_PACKAGE: "idaes_connectivity.tests.test_icons",
                C._K_NPM_PACKAGE_NAME: sc_data.npm_package,
                C._K_NPM_PACKAGE_VERSION: sc_data.npm_version,
                C._K_CLASS_ICONS: {
                    "FakeUnit1": "icon/1",
                    "FakeUnit2": "icon/2",
                },
            },
        }
    }

    # first make sure base one is OK
    C(cfg)

    # remove default icon in default group
    bad = cfg.copy()
    del bad[C._K_GROUPS]["idaes"][C._K_DEFAULT_ICON]
    with pytest.raises(ValueError):
        C(bad)

    # remove default group marker
    bad = cfg.copy()
    del bad[C._K_GROUPS]["idaes"][C._K_IS_DEFAULT]
    with pytest.raises(ValueError):
        C(bad)


@pytest.fixture
def hda():
    from .hda import hda_flowsheet

    return hda_flowsheet.build_flowsheet()


@pytest.mark.unit
def test_default_config(hda):

    cfg = icons.default_config()

    # test attribute selection (needs a real model)
    obj = hda.fs.C101
    assert cfg.get_icon(obj).base_name == "compressor"
    obj.config.compressor = False
    assert cfg.get_icon(obj).base_name == "expander"
