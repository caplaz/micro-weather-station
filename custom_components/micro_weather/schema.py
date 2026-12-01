"""Flow schema helpers that work on every supported Home Assistant version.

Home Assistant 2026.10 moved data entry flow schemas from voluptuous to
``probatio``. Home Assistant still aliases the module as ``voluptuous`` at
runtime, but the type information differs, so importing through this module
keeps both the runtime and the type checker working on older releases.

The fallback import below is only reached on releases that do not ship
``probatio``; there the assignment is correct and the ignore is unused, so the
``unused-ignore`` check is disabled for this file.
"""

# mypy: disable-error-code="unused-ignore"

from __future__ import annotations

try:  # Home Assistant 2026.10 and later
    from probatio import UNDEFINED, Optional, Required, Schema
except ImportError:  # pragma: no cover - Home Assistant 2025.1 to 2026.9
    # The two modules expose the same names with different types; mypy checks
    # both branches and only one of them is ever imported at runtime.
    from voluptuous import (  # type: ignore[assignment]
        UNDEFINED,
        Optional,
        Required,
        Schema,
    )

__all__ = ["Optional", "Required", "Schema", "UNDEFINED"]
