import re
from pathlib import Path

SRC = Path(__file__).resolve().parents[1] / "src" / "jizhang_mcp"
BANNED = re.compile(r"不构成.{0,4}(投资|理财)建议|不给理财建议|不给投资建议")


def test_no_server_side_advice_disclaimers_in_source():
    hits = []
    for path in SRC.rglob("*.py"):
        text = path.read_text(encoding="utf-8")
        for m in BANNED.finditer(text):
            hits.append(f"{path.name}: {m.group(0)}")
    assert not hits, "\n".join(hits)
