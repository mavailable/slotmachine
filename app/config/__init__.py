"""Configuration package for the slot machine backend.

This package exposes a helper function :func:`load_config` which reads
the YAML configuration file from disk and returns a structured
configuration object composed of dataclasses. See ``config.yaml`` in
the project root for the available fields and default values. The
dataclasses defined here serve both as type hints and as a single
source of truth for configuration keys.
"""

from .config import Config, load_config  # noqa: F401