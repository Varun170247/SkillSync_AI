from pathlib import Path
from storage.database import DEFAULT_SCHEMA_PATH, load_db_config


def test_schema_file_exists_and_valid_syntax():
    assert DEFAULT_SCHEMA_PATH.exists()
    content = DEFAULT_SCHEMA_PATH.read_text(encoding="utf-8")
    assert "CREATE TABLE IF NOT EXISTS companies" in content
    assert "CREATE TABLE IF NOT EXISTS jobs" in content
    assert "CREATE TABLE IF NOT EXISTS skills" in content
    assert "CREATE TABLE IF NOT EXISTS job_skills" in content
    assert "BIGINT GENERATED ALWAYS AS IDENTITY" in content


def test_db_config_loader(monkeypatch):
    monkeypatch.setenv("DB_HOST", "db.internal")
    monkeypatch.setenv("DB_PORT", "5433")
    monkeypatch.setenv("DB_NAME", "testdb")
    monkeypatch.setenv("DB_USER", "tester")
    monkeypatch.setenv("DB_PASSWORD", "secret")
    monkeypatch.delenv("DATABASE_URL", raising=False)

    config = load_db_config()
    assert config["host"] == "db.internal"
    assert config["port"] == 5433
    assert config["dbname"] == "testdb"
    assert config["user"] == "tester"
    assert config["password"] == "secret"
