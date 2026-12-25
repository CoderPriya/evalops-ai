import os
import pytest
from pathlib import Path
import json
from fastapi.testclient import TestClient
from alembic.config import Config
from alembic import command
from evalops.config import Settings
from evalops.api import create_app

@pytest.fixture
def env(tmp_path,monkeypatch):
    url=os.getenv('TEST_DATABASE_URL') or f'sqlite:///{tmp_path}/test.db'
    monkeypatch.setenv('DATABASE_URL',url)
    cfg=Config(str(Path(__file__).resolve().parents[1]/'alembic.ini'))
    command.upgrade(cfg,'head')
    settings=Settings(database_url=url,api_keys={'tenant-a-secret-key-123':'tenant-a','tenant-b-secret-key-123':'tenant-b'},lease_seconds=10)
    app=create_app(settings)
    if os.getenv('TEST_DATABASE_URL'):
        from sqlalchemy import text
        with app.state.sessions.begin() as s: s.execute(text('DELETE FROM runs'))
    with TestClient(app) as client: yield client,app.state.sessions,settings

@pytest.fixture
def baseline(): return json.loads((Path(__file__).resolve().parents[1]/'examples/baseline.json').read_text())
@pytest.fixture
def candidate(): return json.loads((Path(__file__).resolve().parents[1]/'examples/candidate.json').read_text())
