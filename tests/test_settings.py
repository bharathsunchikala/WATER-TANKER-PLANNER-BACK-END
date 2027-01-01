"""Tests for the settings (SPEC.md, S5 and S6)."""

from datetime import date
from pathlib import Path

import pytest

from app.settings import NAMES, Settings, from_environment


def test_empty_settings_switch_things_off():
    assert from_environment({}) == Settings()


def test_the_settings_come_from_the_environment():
    settings = from_environment({"WATER_TANKER_PLANNER_LLM_KEY": "key", "WHATSAPP_KEY_ENDS": "2027-03-01", "DATABASE_URL": " postgresql://x "})
    assert (settings.ai_key, settings.whatsapp_key_ends, settings.database_url) == ("key", date(2027, 3, 1), "postgresql://x")


def test_s6_the_other_key_name_is_never_used():
    assert from_environment({"ANTHROPIC_API_KEY": "someone-elses"}).ai_key == ""


def test_s5_a_secret_never_shows_when_settings_are_printed():
    assert "top-secret" not in repr(from_environment({name: "top-secret" for name in NAMES.values() if name != "WHATSAPP_KEY_ENDS"}))


@pytest.mark.parametrize("name", [name for name in NAMES.values() if name != "DATABASE_URL"])
def test_s5_every_name_is_in_the_example_file_and_reaches_the_server(name):
    assert f"\n{name}=" in Path(".env.example").read_text(encoding="utf-8")
    assert f"{name}: ${{{name}" in Path("compose.yml").read_text(encoding="utf-8")
