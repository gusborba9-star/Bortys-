from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def test_onda1_closure_docs_match_integrated_pr69_state():
    closure = (ROOT / "docs/onda-1/12-auditoria-e-fechamento.md").read_text(encoding="utf-8")
    roadmap = (ROOT / "docs/ROADMAP_ONDAS.md").read_text(encoding="utf-8")

    assert "e5034a5df4020ac752096f9fcc9958ead04267f3" in closure
    assert "PR #69" in closure
    assert "ainda depende da CI no commit atual" not in closure
    assert "Onda 1 está concluída como definição" in closure
    assert "ainda sujeito à CI/merge" not in roadmap
    assert "nenhuma produção ou acesso externo liberado" in roadmap.lower()
