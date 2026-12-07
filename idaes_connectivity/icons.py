"""
Configure icons
"""

from dataclasses import dataclass
from io import IOBase
from pathlib import Path
import yaml


@dataclass
class IconData:
    """Data class representing icon for a given class.

    Attributes:
        icon_base_name (str): The base name of the icon.
        icon_variant (str | None): The variant of the icon, if any.
        class_name (str): The fully qualified class name.
        npm_package_name (str): The name of the associated npm package.
        npm_version (str): The version of the associated npm package.
    """

    icon_base_name: str
    icon_variant: str | None
    class_name: str
    npm_package_name: str
    npm_version: str

    @property
    def icon_name(self) -> str:
        if self.icon_variant is None:
            return self.icon_base_name
        return f"{self.icon_base_name}-{self.icon_variant}"


class IconConfig:
    """Configuration for icon mappings."""

    # config keys (poor-man's schema)
    _K_DEFAULT_PACKAGE = "default_python_package"
    _K_CLASS_ICONS = "class_icons"
    _K_IS_DEFAULT = "is_default"
    _K_GROUPS = "icon_groups"
    _K_NPM_PACKAGE_NAME = "npm_package_name"
    _K_NPM_PACKAGE_VERSION = "npm_package_version"

    def __init__(self, config_file: Path | IOBase):
        if isinstance(config_file, IOBase):
            self.config = yaml.safe_load(config_file)
        else:
            with open(config_file, "r") as f:
                self.config = yaml.safe_load(f)
        self._dg = self._default_group()

    def set_default_group(self, group: str):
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

        if default_group_name is None:
            if len(mappings) == 1:
                # special case, don't require default group marker if 1 group
                default_group_name = list(mappings.keys())[0]
            else:
                raise ValueError(
                    f"No icon_group marked as default and multiple groups exist. Available mappings: {', '.join(list(mappings.keys()))}"
                )

        return default_group_name

    def get_icon(self, obj, group: str | None = None) -> IconData:
        # determine which mapping to use
        if group is None:
            m, group = self.config[self._K_GROUPS][self._dg], self._dg
        else:
            m = self.config[self._K_GROUPS].get(group)
            if not m:
                raise ValueError(f"No mapping found for group '{group}'")

        # get fully qualified class name
        if hasattr(obj, "__declared_name__"):
            # use special ProcessBlock attributes for fully qualified name
            class_name = f"{obj.__declared_module__}.{obj.__declared_name__}"
        elif isinstance(obj, str):
            # use user-provided value
            class_name = obj
        else:
            # default to using the object's class module and name
            class_name = obj.__class__.__module__ + "." + obj.__class__.__name__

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
            raise ValueError(
                f"No icon found for class '{class_name}' in group '{group}'"
            )

        # split out icon variant, if any
        iname, ivariant = (
            icon_name.split("/") if "/" in icon_name else (icon_name, None)
        )

        return IconData(
            icon_base_name=iname,
            icon_variant=ivariant,
            class_name=class_name,
            npm_package_name=m[self._K_NPM_PACKAGE_NAME],
            npm_version=m[self._K_NPM_PACKAGE_VERSION],
        )


__example_config = """
icon_groups:
    idaes:
        default_python_package: idaes.models.unit_models
        npm_package_name: prommis/idaes-icons
        npm_package_version: 0.1.1
        class_icons:
            cstr.CSTR: icon1
            $idaes.models.unit_models.ExampleClass: icon2
            heat_exchanger_1D.HeatExchanger1D: icon3/variant1

"""
