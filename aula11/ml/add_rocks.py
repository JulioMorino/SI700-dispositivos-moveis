"""Prepara rochas novas no dataset: padroniza nomes de pastas e fotos e cria o cadastro no rocks.json.

Como usar:
  1. Crie uma pasta por rocha em ml/dataset/ (ex.: ml/dataset/Granito Rosa/) e arraste as fotos para ela.
  2. python add_rocks.py --dry-run   # mostra o que será feito, sem mudar nada
  3. python add_rocks.py             # aplica

O que o script faz:
  - Pasta "Granito Rosa" vira "granito_rosa" (minúsculas, sem acento, _ no lugar de espaço).
    Esse nome é o ID da rocha no Firestore.
  - Fotos com nomes "soltos" (ex.: "WhatsApp Image ... (2).jpeg") viram granito_rosa_001.jpg, _002...
    Fotos que já estão no padrão ficam como estão, e a numeração continua de onde parou.
  - Registra cada renomeação em dataset/renomeacao.csv (dá para desfazer).
  - Cria no rocks.json uma entrada-rascunho para cada rocha nova ("_rascunho": true), que deve ser
    preenchida (nome, litologia, minerais, descrição) antes de publicar.
"""
import argparse
import csv
import json
import re
import sys
import unicodedata
from pathlib import Path

ML_DIR = Path(__file__).resolve().parent
SUPPORTED = {".jpg", ".jpeg", ".png", ".webp"}
NEGATIVE_FOLDER = "_negativos"
MIN_PHOTOS = 10
# horário no nome: "WhatsApp Image 2026-11-14 at 16.55.33 (3)", "Captura de tela 2026-11-14 170413", "IMG_20261114_165533"
TIME_PAT = re.compile(r"(\d{4})-?(\d{2})-?(\d{2})\D{0,5}(\d{2})[.:]?(\d{2})[.:]?(\d{2})(?:\s*\((\d+)\))?")


def slugify(name: str) -> str:
    s = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode()
    s = re.sub(r"[^a-zA-Z0-9]+", "_", s).strip("_").lower()
    return s or "rocha"


def display_name(folder_name: str) -> str:
    """'granito_rosa' ou 'Granito Rosa' -> 'Granito Rosa' (sugestão de nome para o rascunho)."""
    words = re.split(r"[_\s]+", folder_name.strip())
    return " ".join(w if w.isupper() else w.capitalize() for w in words if w)


def sort_key(p: Path):
    m = TIME_PAT.search(p.stem)
    if m:
        y, mo, d, h, mi, s, idx = m.groups()
        return (0, f"{y}{mo}{d}{h}{mi}{s}", int(idx or 0), p.name)
    return (1, f"{p.stat().st_mtime:020.6f}", 0, p.name)


def plan_folder(folder: Path, prefix: str):
    """Retorna (renomeações [(antigo, novo)], ignorados [arquivos com formato não suportado])."""
    done = re.compile(rf"^{re.escape(prefix)}_(\d{{3,}})$")
    files = [f for f in folder.iterdir() if f.is_file()]
    ignored = [f for f in files if f.suffix.lower() not in SUPPORTED]
    images = [f for f in files if f.suffix.lower() in SUPPORTED]
    existing = [int(m.group(1)) for f in images if (m := done.match(f.stem))]
    pending = sorted((f for f in images if not done.match(f.stem)), key=sort_key)
    n = max(existing, default=0)
    renames = []
    taken = {f.name.lower() for f in images}
    for f in pending:
        n += 1
        ext = ".jpg" if f.suffix.lower() in (".jpg", ".jpeg") else f.suffix.lower()
        new = f.with_name(f"{prefix}_{n:03d}{ext}")
        while new.name.lower() in taken:
            n += 1
            new = f.with_name(f"{prefix}_{n:03d}{ext}")
        taken.add(new.name.lower())
        renames.append((f, new))
    return renames, ignored, len(images)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true", help="só mostra o plano")
    ap.add_argument("--dataset", default=str(ML_DIR / "dataset"))
    ap.add_argument("--rocks-json", default=str(ML_DIR / "rocks.json"))
    args = ap.parse_args()
    dataset, rocks_path = Path(args.dataset), Path(args.rocks_json)
    apply = not args.dry_run

    rocks = json.loads(rocks_path.read_text(encoding="utf-8")) if rocks_path.exists() else {}
    log_rows, new_rocks, warnings = [], [], []

    for folder in sorted(p for p in dataset.iterdir() if p.is_dir()):
        original_name = folder.name
        if original_name == NEGATIVE_FOLDER:
            rock_id, prefix = NEGATIVE_FOLDER, "negativo"
        else:
            rock_id = prefix = slugify(original_name)
            if rock_id != original_name:
                target = folder.with_name(rock_id)
                if target.exists():
                    warnings.append(f"Pasta '{original_name}' vira '{rock_id}', mas '{rock_id}' já existe: junte as fotos manualmente.")
                    continue
                print(f"[pasta] '{original_name}' -> '{rock_id}'")
                if apply:
                    folder = folder.rename(target)

        renames, ignored, total = plan_folder(folder, prefix)
        print(f"[{rock_id}] {total} fotos, {len(renames)} para renomear")
        for old, new in renames:
            print(f"    {old.name}  ->  {new.name}")
            log_rows.append([rock_id, old.name, new.name])
        if apply:
            # duas fases: evita colisão se algum nome novo coincidir com um antigo
            tmp = [(old.rename(old.with_name("__tmp__" + old.name)), new) for old, new in renames]
            for t, new in tmp:
                t.rename(folder / new.name)
        for f in ignored:
            warnings.append(f"[{rock_id}] '{f.name}' ignorado: formato não suportado ({f.suffix}). Use JPG ou PNG.")

        if rock_id != NEGATIVE_FOLDER:
            if total < MIN_PHOTOS:
                warnings.append(f"[{rock_id}] só {total} fotos. Recomendado: {MIN_PHOTOS}+ (ângulos, distâncias e luz diferentes).")
            if rock_id not in rocks:
                rocks[rock_id] = {
                    "name": display_name(original_name),
                    "lithology": "",
                    "minerals": [],
                    "description": "",
                    "_rascunho": True,
                }
                new_rocks.append(rock_id)

    drafts = [k for k, v in rocks.items() if v.get("_rascunho")]
    if apply:
        if log_rows:
            log = dataset / "renomeacao.csv"
            new_file = not log.exists()
            with open(log, "a", newline="", encoding="utf-8") as fh:
                w = csv.writer(fh)
                if new_file:
                    w.writerow(["pasta", "nome_original", "nome_novo"])
                w.writerows(log_rows)
        rocks_path.write_text(json.dumps(rocks, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print("\n=== Resumo ===")
    print(f"Fotos renomeadas: {len(log_rows)}{' (simulação)' if not apply else ''}")
    print(f"Rochas novas no rocks.json: {new_rocks or 'nenhuma'}")
    print(f"Rochas com cadastro em RASCUNHO (preencher antes de publicar): {drafts or 'nenhuma'}")
    for w in warnings:
        print(f"AVISO: {w}")
    sys.exit(0)


if __name__ == "__main__":
    main()
