"""Write a dataset without touching files that the generator does not own."""

from pathlib import Path
from typing import Any

from eval.generator.build import build_dataset_documents, scenario_count_for
from eval.generator.codec import canonical_bytes, sha256_bytes
from eval.generator.spec import (
    ALLOWED_FILES,
    CURRENCY,
    DATE_WINDOW_DAYS,
    GENERATOR_VERSION,
    INPUT_FILES,
    INPUT_MANIFEST,
    LABEL_FILE,
    LABEL_MANIFEST,
    PRESET_TARGETS,
    SCHEMA_VERSION,
    SIGN_CONVENTION,
    WEIGHTS,
)
from eval.generator.validate import validate_directory

DIFFICULTIES = tuple(WEIGHTS)
PRESETS = tuple(PRESET_TARGETS)
SPLITS = ("development", "holdout")


class ConfigError(ValueError):
    """The requested generation settings cannot be used."""


def make_config(
    *,
    seed: int,
    difficulty: str,
    output_dir: Path,
    preset: str | None = None,
    scenario_count: int | None = None,
    split: str = "development",
    cover_scenarios: bool = False,
) -> dict[str, Any]:
    if type(seed) is not int or seed < 0:
        raise ConfigError("Seed must be a non-negative integer.")
    if difficulty not in WEIGHTS:
        raise ConfigError("Difficulty must be easy, medium, or hard.")
    if split not in SPLITS:
        raise ConfigError("Split must be development or holdout.")
    if preset is not None and preset not in PRESET_TARGETS:
        raise ConfigError("Preset must be small, medium, or large.")
    if preset is not None and scenario_count is not None:
        raise ConfigError("Choose a preset or a scenario count, not both.")
    if preset is None and scenario_count is None:
        raise ConfigError("Choose a preset or a scenario count.")
    if scenario_count is None:
        assert preset is not None
        scenario_count = scenario_count_for(preset, difficulty)
    if type(scenario_count) is not int or scenario_count < 1:
        raise ConfigError("Scenario count must be a positive integer.")
    return {
        "cover_scenarios": bool(cover_scenarios),
        "date_window_days": DATE_WINDOW_DAYS,
        "difficulty": difficulty,
        "output_dir": output_dir,
        "preset": preset,
        "scenario_count": scenario_count,
        "seed": seed,
        "split": split,
    }


def generate_dataset(config: dict[str, Any]) -> dict[str, Any]:
    """Build, write, and validate one dataset. Returns the public counts."""
    output = Path(config["output_dir"])
    _refuse_foreign_files(output)
    documents = build_dataset_documents(config)
    output.mkdir(parents=True, exist_ok=True)
    (output / "inputs").mkdir(exist_ok=True)
    (output / "labels").mkdir(exist_ok=True)
    written: dict[str, bytes] = {}
    for source, relative in INPUT_FILES.items():
        written[relative] = canonical_bytes(documents["inputs"][source])
    labels_bytes = canonical_bytes(documents["labels"])
    written[LABEL_FILE] = labels_bytes
    input_hashes = {relative: sha256_bytes(payload) for relative, payload in written.items() if relative in INPUT_FILES.values()}
    manifest = _manifest(config, documents["counts"], input_hashes)
    written[INPUT_MANIFEST] = canonical_bytes(manifest)
    label_manifest = _manifest(
        config,
        documents["counts"],
        {**input_hashes, LABEL_FILE: sha256_bytes(labels_bytes)},
    )
    written[LABEL_MANIFEST] = canonical_bytes(label_manifest)
    for relative, payload in written.items():
        _replace(output / relative, payload)
    validate_directory(output)
    return {
        "counts": documents["counts"],
        "difficulty": config["difficulty"],
        "output": str(output),
        "preset": config["preset"],
        "seed": config["seed"],
        "split": config["split"],
    }


def _manifest(config: dict[str, Any], counts: dict[str, int], file_hashes: dict[str, str]) -> dict[str, Any]:
    return {
        "configuration": {
            "cover_scenarios": config["cover_scenarios"],
            "currency": CURRENCY,
            "date_window_days": config["date_window_days"],
            "difficulty": config["difficulty"],
            "preset": config["preset"],
            "scenario_count": config["scenario_count"],
            "sign_convention": SIGN_CONVENTION,
            "split": config["split"],
        },
        "counts": counts,
        "file_hashes": file_hashes,
        "generator_version": GENERATOR_VERSION,
        "schema_version": SCHEMA_VERSION,
        "seed": config["seed"],
    }


def _refuse_foreign_files(output: Path) -> None:
    if not output.exists():
        return
    if not output.is_dir():
        raise ConfigError("Output path exists and is not a directory.")
    foreign = sorted(
        item.relative_to(output).as_posix()
        for item in output.rglob("*")
        if item.is_file() and item.relative_to(output).as_posix() not in ALLOWED_FILES
    )
    if foreign:
        raise ConfigError("Refusing to write because the output contains files this generator does not own: " + ", ".join(foreign))


def _replace(path: Path, payload: bytes) -> None:
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_bytes(payload)
    temporary.replace(path)
