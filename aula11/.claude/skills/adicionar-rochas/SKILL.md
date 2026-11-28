---
name: adicionar-rochas
description: Adiciona ou atualiza rochas/afloramentos no reconhecimento do app aula11. Renomeia as fotos que o usuário colocou em ml/dataset/<nome-da-rocha>/, cria e preenche o cadastro no rocks.json, recalcula os vetores (embeddings), reavalia os limiares e publica tudo no Firestore, para o app reconhecer as rochas novas. Use sempre que o usuário disser que colocou ou arrastou fotos de uma rocha nova numa pasta, quiser cadastrar, adicionar, subir ou publicar rochas, afloramentos ou exemplares, mandar mais fotos de uma rocha existente, ou remover uma rocha da base, mesmo que ele não fale em "skill", "Firestore" ou "embeddings".
---

# Adicionar rochas ao reconhecimento

O usuário é estudante (Flutter/BLoC, iniciante em ML) e quer **entender** o que acontece. Explique cada etapa em
uma ou duas frases simples enquanto executa. Ao terminar, atualize o `aula11/PATCH_NOTES.md` (regra permanente do projeto).

## Contexto rápido
- Fotos de referência: `aula11/ml/dataset/<id_da_rocha>/`. A pasta `_negativos/` guarda fotos que **não** são
  rochas cadastradas e serve para calibrar o "não reconheci".
- Cadastro: `aula11/ml/rocks.json` (`name`, `lithology`, `minerals`, `description`). O **id** é o nome da pasta.
- Python sempre pelo ambiente virtual, rodando de dentro de `aula11/ml`: `.\.venv\Scripts\python.exe <script>`.
- A chave do Firebase é lida de `ml/.credentials_path`, que fica fora do git. Nunca abra nem mostre o conteúdo da chave.
- O app relê o Firestore toda vez que a tela de reconhecimento abre, então não é preciso gerar o app de novo.
- Detalhes técnicos: `aula11/ml/RELATORIO_MODELO.md`.

## Passo a passo

### 1. Ver o plano (sem mudar nada)
```powershell
cd aula11\ml
.\.venv\Scripts\python.exe add_rocks.py --dry-run
```
Mostre ao usuário as pastas que serão renomeadas (ex.: `Granito Rosa` → `granito_rosa`), quantas fotos de cada
rocha serão renomeadas e os avisos.
- **Poucas fotos (< 10):** sugira tirar mais, variando ângulo, distância e luz, porque o k-NN precisa de exemplos
  variados. Pode seguir se o usuário quiser.
- **Formatos não suportados (ex.: `.heic` do iPhone):** peça para exportar em JPG. Esses arquivos são ignorados.
- **Pasta que colide com outra existente:** pergunte se é a mesma rocha (juntar as fotos) ou outra (escolher outro nome).

### 2. Aplicar a renomeação
```powershell
.\.venv\Scripts\python.exe add_rocks.py
```
O nome antigo de cada foto fica registrado em `dataset/renomeacao.csv`.

### 3. Preencher o cadastro das rochas novas
Rochas novas entram no `rocks.json` com `"_rascunho": true` e campos vazios. Para cada uma:
- Pergunte ao usuário o **nome** de exibição, a **litologia**, os **minerais** e uma **descrição** curta (2 a 3 frases).
- Se ele pedir, rascunhe a descrição a partir do nome. Avise que é um rascunho seu e que vale revisar com quem
  entende de geologia.
- Só remova `"_rascunho"` depois que o usuário aprovar o texto. Rascunhos não são publicados, porque o app mostraria
  texto não revisado.

### 4. Recalcular os vetores e reavaliar
```powershell
.\.venv\Scripts\python.exe build_index.py
.\.venv\Scripts\python.exe evaluate.py
```
- O `build_index.py` transforma cada foto num vetor de 512 números (embedding) com o mesmo modelo int8 do app.
- O `evaluate.py` mede o acerto e recalibra os limiares no `config.json`.

Ao mostrar o resultado:
- Informe o acerto em **blocos** (o mais realista), a nova faixa de similaridade das positivas e das negativas e os
  limiares novos.
- Informe também a seção **"Com a regra de margem"**. Ela é o que o usuário do app realmente vê:
  - % de rochas reconhecidas;
  - % de "tire outra foto" (empate entre duas rochas parecidas);
  - % de rocha **errada** mostrada.

  É esse último número que importa manter baixo (≈ 1–2%). O `min_margin` (padrão 0.01) fica no `config.json`.
- **Se a % de rocha errada (com a margem) passar de ~2%, ou se alguma negativa for aceita:**
  - Mostre a lista e explique a causa provável: fotos parecidas entre rochas, poucas fotos ou fotos ruins.
  - Pergunte antes de publicar.
  - Publicar com erros piora o app para todo mundo, então essa decisão é do usuário.
- **Se estiver dentro disso**, siga para a publicação e cite as rochas com menor acerto, para o usuário saber
  onde mais fotos ajudariam.

### 5. Publicar no Firestore
```powershell
.\.venv\Scripts\python.exe upload_firestore.py --dry-run
.\.venv\Scripts\python.exe upload_firestore.py
```
O `--dry-run` compara com o que já está no Firestore. Mostre:
- as rochas **novas**;
- as **atualizadas**;
- as rochas que estão no Firestore mas não estão mais no dataset.

Se o usuário apagou a pasta de uma rocha de propósito, confirme e use `--prune` para removê-la do Firestore. Sem a
confirmação, não apague, porque a remoção afeta o app de todos os usuários.

### 6. Atualizar o fixture do teste e conferir
```powershell
.\.venv\Scripts\python.exe upload_firestore.py --fixture
cd ..
flutter test test/recognition_similarity_test.dart
```
Isso confirma que o Dart continua decidindo igual ao Python com a base nova.

### 7. Fechar
- Adicione uma entrada curta no topo do `PATCH_NOTES.md`, no formato didático do arquivo:
  - quais rochas entraram, saíram ou foram atualizadas, e quantas fotos;
  - os limiares antigos → novos e o acerto;
  - qualquer aviso relevante.
- Diga ao usuário como testar: abrir o app, fazer login e entrar na tela de reconhecimento (a base nova é carregada
  ao abrir). Depois, fotografar a rocha nova, de preferência com fotos que **não** estão no dataset, porque fotos do
  próprio dataset sempre batem e superestimam o acerto.

## Quando algo dá errado
- **`Chave não encontrada`:** o `ml/.credentials_path` sumiu. Peça ao usuário o caminho da chave JSON e grave nesse arquivo.
- **`passaria do limite de 1 MiB`:** a rocha tem fotos demais (~700) para um único documento. Sugira manter as mais
  variadas e mover as outras para fora do dataset.
- **O app diz "A base de rochas é de outra versão do modelo":** o modelo foi re-exportado. É preciso gerar o app de
  novo com o `.onnx` atual.
