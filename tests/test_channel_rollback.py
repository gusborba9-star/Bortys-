import pathlib
ROOT = pathlib.Path(__file__).resolve().parents[1]

def test_the_rollback_runs_and_the_migration_applies_again(db):
    """Desfazer e refazer: o rollback precisa rodar de verdade (a ordem dos drops já falhou uma vez) e a migração precisa voltar."""
    _roundtrip(db)


def _roundtrip(db):
    down = (ROOT / "supabase/rollbacks/20261217100000_customer_channel_links.down.sql").read_text()
    up = (ROOT / "supabase/migrations/20261217100000_customer_channel_links.sql").read_text()
    db.admin(down)
    assert db.admin("select count(*) from pg_proc where proname = 'link_answer'")[0][0] == 0
    db.admin(up)
    assert db.admin("select count(*) from pg_proc where proname = 'link_answer'")[0][0] == 1
