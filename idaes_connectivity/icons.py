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
Configure icons
"""

from dataclasses import dataclass
from importlib.resources import files
from io import IOBase, StringIO
import json
from pathlib import Path
import yaml

__author__ = "Dan Gunter (LBNL)"


@dataclass
class IconData:
    """Data class representing icon for a given class.

    Attributes:
        base_name (str): The name of the icon without extra/variant.
        extra_name (str | None): The extra (variant) name of the icon, if any.
        class_name (str): The fully qualified class name.
        npm_package_name (str): The name of the associated npm package.
        npm_version (str): The version of the associated npm package.
    """

    base_name: str
    extra_name: str | None
    class_name: str
    npm_package_name: str
    npm_version: str

    @property
    def name(self) -> str:
        if self.extra_name is None:
            return self.base_name
        return f"{self.base_name}-{self.extra_name}"


class IconConfig:
    """Configuration for icon mappings."""

    # config keys (poor-man's schema)
    _K_DEFAULT_PACKAGE = "default_python_package"
    _K_DEFAULT_ICON = "default_icon"
    _K_CLASS_ICONS = "class_icons"
    _K_IS_DEFAULT = "is_default"
    _K_GROUPS = "icon_groups"
    _K_NPM_PACKAGE_NAME = "npm_package_name"
    _K_NPM_PACKAGE_VERSION = "npm_package_version"

    def __init__(self, config: Path | IOBase | str | dict):
        """Constructor.

        Args:
            config: Configuration input. May be specified as a path to a
                    configuration file (in YAML format), an existing open
                    file, a string with the contents of a configuration file,
                    or a dictionary representing the parsed contents of a
                    configuration file. See class documentation for configuration
                    file format.
        """
        if isinstance(config, IOBase):
            self.config = yaml.safe_load(config)
        elif isinstance(config, str):
            config_io = StringIO(config)
            self.config = yaml.safe_load(config_io)
        elif isinstance(config, dict):
            self.config = config
        else:
            with open(config, "r") as f:
                self.config = yaml.safe_load(f)
        self._dg = self._default_group()
        self._param = self.config.get("parameters", {})

    def get_param(self, key: str, default=None) -> int | float | str:
        return self._param.get(key, default)

    @property
    def default_group(self) -> str:
        return self._dg

    def set_default_group(self, group: str):
        """Set group to use in for other methods, when none is specified."""
        if group not in self.config[self._K_GROUPS]:
            raise ValueError(f"Group '{group}' not found")
        self._dg = group

    def _default_group(self) -> str:
        mappings = self.config[self._K_GROUPS]

        # if no groups, raise error
        if not mappings:
            raise ValueError("No icon groups defined")

        # Find default group
        # At the same time, check each group for required keys
        default_group_name = None
        for k, v in mappings.items():
            if v.get("is_default", False):
                if default_group_name is not None:
                    raise ValueError(
                        f"Multiple default groups found: '{default_group_name}' and '{k}'"
                    )
                default_group_name = k
            try:
                _n, _v = v[self._K_NPM_PACKAGE_NAME], v[self._K_NPM_PACKAGE_VERSION]
            except KeyError as e:
                raise ValueError(f"Missing required key in group '{k}': {e}")

        # require (or infer) default group
        if default_group_name is None:
            if len(mappings) == 1:
                # special case, don't require default group marker if 1 group
                default_group_name = list(mappings.keys())[0]
            else:
                raise ValueError(
                    f"No icon_group marked as default and multiple groups exist. Available mappings: {', '.join(list(mappings.keys()))}"
                )

        # require default group to have a default icon
        if self._K_DEFAULT_ICON not in mappings[default_group_name]:
            raise ValueError(
                f"Default icon group {default_group_name} "
                f"does not define a default icon ({self._K_DEFAULT_ICON})"
            )
        return default_group_name

    def default_icon(self, group=None) -> IconData | None:
        """Get the icon to use, if no specific one is found."""
        if group is None:
            group = self._dg
        groups = self.config[self._K_GROUPS]
        group_cfg = groups.get(group, None)
        if group_cfg:
            name = group_cfg.get(self._K_DEFAULT_ICON, None)
            return IconData(
                base_name=name,
                extra_name=None,
                class_name="DEFAULT",
                npm_package_name=group_cfg[self._K_NPM_PACKAGE_NAME],
                npm_version=group_cfg[self._K_NPM_PACKAGE_VERSION],
            )
        else:
            icon = None
        return icon

    def get_icon_class(self, obj) -> str:
        """Get fully qualified icon class name for object."""
        if isinstance(obj, str):
            # use user-provided value
            class_name = obj
        elif hasattr(obj, "__declared_name__"):
            # use special ProcessBlock attributes for fully qualified name
            class_name = f"{obj.__declared_module__}.{obj.__declared_name__}"
        else:
            # default to using the object's class module and name
            class_name = obj.__module__ + "." + obj.__name__
        return class_name

    def get_icon(self, obj, group: str | None = None) -> IconData | None:
        # determine which mapping to use
        if group is None:
            m, group = self.config[self._K_GROUPS][self._dg], self._dg
        else:
            m = self.config[self._K_GROUPS].get(group)
            if not m:
                raise ValueError(f"No mapping found for group '{group}'")

        try:
            class_name = self.get_icon_class(obj)
        except AttributeError as err:
            raise ValueError("Cannot create class name for {obj}: {err}")

        # find matching icon for class
        pkg = m.get(self._K_DEFAULT_PACKAGE, "")
        icon_name = None
        for k, v in m[self._K_CLASS_ICONS].items():
            # if name starts with '$', use as-is
            if k.startswith("$"):
                match_name = k[1:]
            # otherwise, prepend the default package if available
            elif not pkg:
                match_name = k
            else:
                match_name = pkg + "." + k
            # check for match (case-sensitive)
            if match_name == class_name:
                icon_name = v
                break
        if not icon_name:
            return self.default_icon(group)

        # if icon 'name' is dict, then find the actual icon name
        # based on which one matches the conditions
        if isinstance(icon_name, dict):
            name_dict, icon_name = icon_name, None
            for _name, conditions in name_dict.items():
                # check if all conditions are met
                all_match = True
                for cond_key, cond_val in conditions.items():
                    # for keys starting with '_' look in CONFIG attribute
                    if cond_key.startswith("_"):
                        if not hasattr(obj, "config"):
                            all_match = False
                            break
                        cobj, cond_key = obj.config, cond_key[1:]
                    else:
                        cobj = obj
                    # check if attribute is present and matches
                    if (
                        not hasattr(cobj, cond_key)
                        or getattr(cobj, cond_key) != cond_val
                    ):
                        all_match = False
                        break
                if all_match:
                    icon_name = _name
                    break
        # if nothing matched the conditions, then even though the class
        # matched, use the default icon
        if not icon_name:
            return self.default_icon(group)

        # split out icon variant, if any
        iname, ivariant = (
            icon_name.split("/") if "/" in icon_name else (icon_name, None)
        )

        return IconData(
            base_name=iname,
            extra_name=ivariant,
            class_name=class_name,
            npm_package_name=m[self._K_NPM_PACKAGE_NAME],
            npm_version=m[self._K_NPM_PACKAGE_VERSION],
        )


def default_config() -> IconConfig:
    """Load default icon configuration from inside this package."""
    data_file = files("idaes_connectivity.data").joinpath("icons.yaml")
    content = yaml.safe_load(data_file.open("r", encoding="utf-8"))
    return IconConfig(content)
