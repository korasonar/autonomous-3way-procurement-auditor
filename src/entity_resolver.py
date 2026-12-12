import re
from typing import Any

STOPWORDS = {"de", "del", "la", "el", "los", "las", "x", "por", "servicio", "bolsa", "bolsas", "barra", "barras", "varilla", "varillas", "cano", "canos", "rollo", "rollos"}

def tokenize_item(desc: str) -> set[str]:
    clean = re.sub(r"[^a-z0-9\s\.]", " ", desc.lower())
    clean = re.sub(r"(\d+)\s*(kg|mm|m|a)\b", r"\1\2", clean)
    tokens = {t for t in clean.split() if t not in STOPWORDS and len(t) > 1}
    normalized: set[str] = set()
    for t in tokens:
        if t in {"loma", "negra", "portland"}:
            normalized.add("cemento_portland")
        elif t in {"valvulas", "valvula"}:
            normalized.add("valvula")
        elif t in {"esfericas", "esferica"}:
            normalized.add("esferica")
        elif t in {"termomagneticas", "termomagnetica"}:
            normalized.add("termomagnetica")
        elif t in {"bipolares", "bipolar"}:
            normalized.add("bipolar")
        else:
            normalized.add(t)
    return normalized

def jaccard_similarity(a: set[str], b: set[str]) -> float:
    return round(len(a & b) / len(a | b), 4) if a and b else 0.0

def resolve_best_match(
    inv_desc: str, candidates: list[dict[str, Any]], used_indices: set[int], threshold: float = 0.35
) -> tuple[dict[str, Any] | None, int | None, float]:
    inv_tokens = tokenize_item(inv_desc)
    best_item: dict[str, Any] | None = None
    best_idx: int | None = None
    best_score = 0.0
    for idx, cand in enumerate(candidates):
        if idx in used_indices:
            continue
        score = jaccard_similarity(inv_tokens, tokenize_item(cand["description"]))
        if score > best_score:
            best_score = score
            best_item = cand
            best_idx = idx
    if best_score >= threshold and best_idx is not None:
        used_indices.add(best_idx)
        return best_item, best_idx, best_score
    return None, None, best_score