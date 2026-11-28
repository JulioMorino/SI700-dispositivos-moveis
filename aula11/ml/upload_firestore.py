"""Envia o índice de referência (vetores + descrições + limiares) para o Firestore.

Documentos gravados:
  rocks/{rockId}                 nome, descrição, minerais... + embeddings (float16 em base64)
  recognition_config/current     limiares, logitScale, frases do filtro "é rocha?" (vetores)

Pré-requisito (gratuito, plano Spark): chave de conta de serviço
  Console Firebase -> Configurações do projeto -> Contas de serviço -> "Gerar nova chave privada".
  Salve o JSON FORA do repositório e aponte a variável de ambiente:
    $env:GOOGLE_APPLICATION_CREDENTIALS = "C:\\chaves\\aula09-notes-firebase-adminsdk.json"

Uso:
  python upload_firestore.py --dry-run     # só mostra o que seria enviado
  python upload_firestore.py               # envia
  python upload_firestore.py --fixture     # gera test/fixtures/recognition_fixture.json (teste do Dart)
"""
import argparse
import json

import numpy as np

from common import (
    INDEX_PATH,
    ML_DIR,
    MODEL_VERSION,
    NEGATIVE_FOLDER,
    NOT_ROCK_PROMPTS,
    ROCK_PROMPTS,
    ROCKS_PATH,
    decide,
    f16_b64,
    load_config,
    logit_scale,
    prompt_embeddings,
)

FIXTURE_PATH = ML_DIR.parent / "test" / "fixtures" / "recognition_fixture.json"


def build_payload():
    data = np.load(INDEX_PATH)
    emb, labels = data["emb"], data["labels"]
    rocks_info = json.loads(ROCKS_PATH.read_text(encoding="utf-8"))
    cfg = load_config()

    rocks = {}
    for rock_id in sorted(str(x) for x in set(labels) - {NEGATIVE_FOLDER}):
        vecs = emb[labels == rock_id]
        info = rocks_info.get(rock_id, {})
        rocks[rock_id] = {
            "name": info.get("name", rock_id),
            "lithology": info.get("lithology", ""),
            "minerals": info.get("minerals", []),
            "description": info.get("description", ""),
            "modelVersion": MODEL_VERSION,
            "dim": int(vecs.shape[1]),
            "count": int(vecs.shape[0]),
            "embeddings": f16_b64(vecs),
        }

    config = {
        "modelVersion": MODEL_VERSION,
        "matchThreshold": cfg["match_threshold"],
        "rockThreshold": cfg["rock_threshold"],
        "topK": cfg["top_k"],
        "minMargin": cfg["min_margin"],
        "logitScale": logit_scale(),
        "dim": int(emb.shape[1]),
        "promptEmbeddings": f16_b64(prompt_embeddings()),
        "promptIsRock": [True] * len(ROCK_PROMPTS) + [False] * len(NOT_ROCK_PROMPTS),
        "prompts": ROCK_PROMPTS + NOT_ROCK_PROMPTS,
    }
    return rocks, config, emb, labels


def write_fixture(rocks, config, emb, labels):
    """Exemplos com a decisão do Python, para o teste do Dart conferir que dá o mesmo resultado.

    Os vetores de referência e de consulta passam por float16 (como no Firestore) antes de decidir.
    """
    def f16(a):
        return np.asarray(a, dtype=np.float16).astype(np.float32)

    pos = labels != NEGATIVE_FOLDER
    ref, ref_labels = f16(emb[pos]), labels[pos]
    cfg = {"match_threshold": config["matchThreshold"], "rock_threshold": config["rockThreshold"],
           "top_k": config["topK"], "min_margin": config["minMargin"]}

    queries = []
    for idx in [*np.where(labels == NEGATIVE_FOLDER)[0][:4], *np.where(pos)[0][::20]]:
        q = f16(emb[idx])
        queries.append({"embedding": f16_b64(q), "expected": decide(q, ref, ref_labels, cfg)})

    # Consultas "empatadas" (v0.5): mistura de fotos de duas rochas diferentes. Guardamos as que o
    # Python classifica como ambiguous, para o teste do Dart conferir que ele também pede outra foto.
    rng = np.random.default_rng(0)
    pos_idx = np.where(pos)[0]
    found = 0
    for _ in range(2000):
        a, b = rng.choice(pos_idx, 2, replace=False)
        if labels[a] == labels[b]:
            continue
        q = emb[a] + emb[b]
        q = f16(q / np.linalg.norm(q))
        exp = decide(q, ref, ref_labels, cfg)
        if exp["status"] == "ambiguous":
            queries.append({"embedding": f16_b64(q), "expected": exp})
            found += 1
            if found == 3:
                break

    FIXTURE_PATH.parent.mkdir(parents=True, exist_ok=True)
    FIXTURE_PATH.write_text(json.dumps({"config": config, "rocks": rocks, "queries": queries}, indent=1),
                            encoding="utf-8")
    print(f"Fixture com {len(queries)} consultas: {FIXTURE_PATH}")


CREDENTIALS_FILE = ML_DIR / ".credentials_path"  # 1 linha com o caminho da chave; fora do git
MAX_DOC_BYTES = 900_000  # Firestore aceita até 1 MiB por documento


def _client():
    import os

    import firebase_admin
    from firebase_admin import firestore

    if not os.environ.get("GOOGLE_APPLICATION_CREDENTIALS") and CREDENTIALS_FILE.exists():
        os.environ["GOOGLE_APPLICATION_CREDENTIALS"] = CREDENTIALS_FILE.read_text(encoding="utf-8").strip()
    if not os.environ.get("GOOGLE_APPLICATION_CREDENTIALS"):
        raise SystemExit("Chave não encontrada: defina GOOGLE_APPLICATION_CREDENTIALS ou crie ml/.credentials_path")
    if not firebase_admin._apps:
        firebase_admin.initialize_app()
    return firestore.client(), firestore


def remote_rock_ids():
    db, _ = _client()
    return {ref.id for ref in db.collection("rocks").list_documents()}


def upload(rocks, config, prune_ids=()):
    db, firestore = _client()
    batch = db.batch()
    for rock_id, doc in rocks.items():
        batch.set(db.collection("rocks").document(rock_id), {**doc, "updatedAt": firestore.SERVER_TIMESTAMP})
    batch.set(db.collection("recognition_config").document("current"),
              {**config, "updatedAt": firestore.SERVER_TIMESTAMP})
    for rock_id in prune_ids:
        batch.delete(db.collection("rocks").document(rock_id))
    batch.commit()
    print("Enviado para o Firestore." + (f" Removidas: {sorted(prune_ids)}" if prune_ids else ""))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true", help="mostra o que seria enviado (e compara com o Firestore)")
    ap.add_argument("--fixture", action="store_true")
    ap.add_argument("--allow-drafts", action="store_true", help="publica mesmo com cadastro em rascunho")
    ap.add_argument("--prune", action="store_true", help="apaga do Firestore rochas que não estão mais no dataset")
    args = ap.parse_args()

    rocks, config, emb, labels = build_payload()
    rocks_info = json.loads(ROCKS_PATH.read_text(encoding="utf-8"))
    for rock_id, doc in rocks.items():
        size = len(doc["embeddings"])
        print(f"rocks/{rock_id}: {doc['count']} fotos, embeddings {size / 1024:.1f} KB")
        if size > MAX_DOC_BYTES:
            raise SystemExit(f"rocks/{rock_id} passaria do limite de 1 MiB do Firestore ({doc['count']} fotos).")
    print(f"recognition_config/current: match={config['matchThreshold']} rock={config['rockThreshold']} "
          f"topK={config['topK']} logitScale={config['logitScale']:.2f}")

    if args.fixture:
        write_fixture(rocks, config, emb, labels)
        return

    drafts = [r for r in rocks if rocks_info.get(r, {}).get("_rascunho")]
    if drafts:
        print(f"ATENÇÃO: cadastro em rascunho: {drafts}")
        if not args.allow_drafts and not args.dry_run:
            raise SystemExit("Preencha o rocks.json (e remova \"_rascunho\") ou use --allow-drafts.")

    remote = remote_rock_ids()
    new_ids, orphans = sorted(set(rocks) - remote), sorted(remote - set(rocks))
    print(f"Novas no Firestore: {new_ids or 'nenhuma'} | atualizadas: {sorted(set(rocks) & remote) or 'nenhuma'}")
    if orphans:
        print(f"No Firestore mas fora do dataset: {orphans} -> {'serão APAGADAS' if args.prune else 'mantidas (use --prune para apagar)'}")

    if not args.dry_run:
        upload(rocks, config, orphans if args.prune else ())


if __name__ == "__main__":
    main()
