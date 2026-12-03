"""Consistency tests for strings.json, translations/en.json, and entity translation keys."""

from __future__ import annotations

import json
from pathlib import Path

from custom_components.ibc_boiler.binary_sensor import (
    BOILER_BINARY_DESCRIPTIONS,
    LOAD_BINARY_DESCRIPTIONS,
)
from custom_components.ibc_boiler.sensor import (
    LOAD_CONFIG_DESCRIPTIONS_BY_TYPE,
    LOAD_RUNTIME_DESCRIPTIONS,
    SENSOR_DESCRIPTIONS,
    IBCLastErrorSensor,
    _load_on_time_description,
)

INTEGRATION_DIR = (
    Path(__file__).resolve().parent.parent / "custom_components" / "ibc_boiler"
)


def test_strings_and_en_translation_match() -> None:
    strings = json.loads((INTEGRATION_DIR / "strings.json").read_text(encoding="utf-8"))
    en = json.loads(
        (INTEGRATION_DIR / "translations" / "en.json").read_text(encoding="utf-8")
    )
    assert strings == en


def test_all_entity_translation_keys_exist() -> None:
    strings = json.loads((INTEGRATION_DIR / "strings.json").read_text(encoding="utf-8"))
    sensor_keys = set(strings["entity"]["sensor"])
    binary_keys = set(strings["entity"]["binary_sensor"])

    expected_sensor_keys = {d.translation_key for d in SENSOR_DESCRIPTIONS}
    expected_sensor_keys.add(IBCLastErrorSensor._attr_translation_key)
    expected_sensor_keys.update(d.translation_key for d in LOAD_RUNTIME_DESCRIPTIONS)
    expected_sensor_keys.add(_load_on_time_description(1).translation_key)
    for descs in LOAD_CONFIG_DESCRIPTIONS_BY_TYPE.values():
        expected_sensor_keys.update(d.translation_key for d in descs)

    expected_binary_keys = {d.translation_key for d in BOILER_BINARY_DESCRIPTIONS}
    expected_binary_keys.update(d.translation_key for d in LOAD_BINARY_DESCRIPTIONS)

    assert expected_sensor_keys <= sensor_keys
    assert expected_binary_keys <= binary_keys
