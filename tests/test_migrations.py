from alembic.config import Config
from alembic.script import ScriptDirectory


def test_migrations_have_a_single_head():
    config = Config("alembic.ini")
    script = ScriptDirectory.from_config(config)

    assert script.get_heads() == ["0001_initial"]


def test_initial_migration_is_the_base():
    config = Config("alembic.ini")
    script = ScriptDirectory.from_config(config)
    base = script.get_revision("0001_initial")

    assert base.down_revision is None
