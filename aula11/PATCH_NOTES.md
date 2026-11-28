# Patch Notes: aula11 / Reconhecimento de Afloramentos

Este arquivo registra **toda** alteração no projeto, de forma didática. Cada versão diz **o que mudou**, **por
quê**, mostra os **trechos antes/depois** e lista **o que foi instalado ou baixado e para quê**.
A versão mais nova fica no topo.

---

## v0.6: Logo como ícone do app

### PNG ou SVG?
**PNG.** O `assets/logo_app.svg` era um SVG só por fora: dentro dele não há nenhum desenho vetorial (`<path>`), só
uma **imagem PNG de 2000×2000 embutida em base64**, por isso os 5,6 MB.
- **SVG de verdade:** descreve formas com matemática e fica nítido em qualquer tamanho. É ótimo para ícones simples.
- **Este caso:** como a logo é uma ilustração com textura (rocha, martelo), ela é naturalmente uma imagem de pixels.
  Embrulhá-la num SVG só aumenta o arquivo.
- As ferramentas de ícone pedem PNG de 1024×1024. O Flutter também não exibe SVG sem um pacote extra.

### Ícone adaptativo: por que a logo foi reduzida
No Android 8+, **quem escolhe o formato do ícone é o celular**, não o app: círculo (Pixel, Motorola), squircle
(Samsung) ou retângulo arredondado. O ícone tem duas camadas, *frente* e *fundo*. O sistema mostra só o centro
(~66%) e recorta com a máscara do fabricante.
- A logo ia até as bordas, então o símbolo do canto superior esquerdo era cortado.
- Foram testadas 5 variantes (prévias em `build/icon_preview*.png`). A escolhida foi a **D**: a logo, com cantos
  arredondados, ocupa 58% do quadro, sobre o fundo azul `#68BFFB` (a cor média da borda da logo).
- Resultado: o símbolo aparece inteiro no squircle e no retângulo arredondado, e no círculo só encosta na borda.

### Arquivos
| Arquivo | O que é |
|---|---|
| `assets/icon/logo_app_1024.png` | A logo extraída do SVG e reduzida para 1024×1024 (fonte) |
| `assets/icon/logo_app_foreground.png` | Frente do ícone adaptativo: a logo arredondada sobre fundo transparente |
| `assets/icon/logo_app_icon.png` | Ícone completo (logo + moldura azul) para Android 7 e iOS |
| `android/.../mipmap-*/launcher_icon.png`, `drawable-*/ic_launcher_foreground.png`, `mipmap-anydpi-v26/launcher_icon.xml`, `values/colors.xml` | **Gerados** pelo pacote: os tamanhos que o Android pede |
| `ios/Runner/Assets.xcassets/AppIcon.appiconset/*` | **Gerados**: os 21 tamanhos do iOS |
| `AndroidManifest.xml` | `android:icon` passou de `@mipmap/ic_launcher` para `@mipmap/launcher_icon` (feito pelo pacote) |

O `logo_app.svg` original não foi alterado. Ele não está no `pubspec`, então não entra no app.

**`pubspec.yaml`**: nova seção de configuração.
```yaml
flutter_launcher_icons:
  android: "launcher_icon"
  ios: true
  image_path: "assets/icon/logo_app_icon.png"
  adaptive_icon_background: "#68BFFB"
  adaptive_icon_foreground: "assets/icon/logo_app_foreground.png"
  adaptive_icon_foreground_inset: 0   # sem isso o pacote encolhe a logo mais 16%
```
Para trocar o ícone no futuro: substitua as imagens em `assets/icon/` e rode `dart run flutter_launcher_icons`.

### O que foi instalado
| Pacote | Versão | Para que |
|---|---|---|
| `flutter_launcher_icons` | 0.14.4 | Gera todos os tamanhos de ícone do Android e do iOS a partir de um PNG. É `dev_dependency`: só roda no seu PC e **não vai no app** |

### Verificado
- O ícone foi remontado a partir dos arquivos gerados, nos três formatos do Android, e confere com a variante D.
- `flutter build apk --debug` compila.

### Para ver no celular
**Desinstale o app antigo antes** de rodar `flutter run`. Os launchers guardam o ícone em cache, e só reinstalar
pode continuar mostrando o ícone do Flutter.

---

## v0.5: 12 rochas novas + regra "tire outra foto" para rochas parecidas

### Base de rochas
- **Rochas novas (12):** 560 fotos, tiradas em 2026-11-26 e renomeadas pela skill `adicionar-rochas`:
  - diabásio (115), diabásio com clinopiroxênio e plagioclásio (41), diabásio médio-grosso (32)
  - gnaisse (29), gnaisse com hornblenda e biotita cortado por dique de pegmatito (41), gnaisse migmatítico (27),
    gnaisse milonítico com porfiroclastos (32), ilha de gnaisse (36)
  - granito (72), granito pegmatítico (35), granitoide (72)
  - rocha heterogênea com migmatito e pegmatito (28)
- **Total publicado:** 14 rochas (639 fotos) + 31 negativas.
- **Pastas com erro de digitação corrigidas** antes de virarem ID no Firestore: `plagiclasio` → `plagioclasio`,
  `pregmatito`/`pigmatito` → `pegmatito`.
- **Cadastros (`rocks.json`):** rascunhados pelo Claude e aprovados pelo usuário, com estes ajustes:
  - Diabásios: a litologia virou "Diabásio (rocha ígnea)" (o geólogo não confirmou "hipabissal básica"). Saíram a
    associação com o magmatismo Serra Geral e as menções a diques e soleiras.
  - Ilha de Gnaisse: descrita como "aglomerado de rochas de gnaisse".

### O problema
Com 14 rochas, várias parecidas, o acerto em blocos caiu de 100% para **92,2%**. Os erros eram confusões entre
rochas parecidas (granito ↔ diabásio ↔ gnaisse). Analisando os erros, quase sempre a 1ª e a 2ª rocha ficavam
**empatadas**: a diferença mediana era 0,005, contra 0,039 nos acertos.

### A solução: regra de margem
Se as duas rochas mais parecidas empatam (diferença < `min_margin` = 0,01), o app **pede outra foto** em vez de
arriscar:
> "Esta rocha se parece com mais de um exemplar cadastrado. Tire outra foto, mais de perto e com a rocha ocupando a
> maior parte da imagem."

| | Sem a regra | Com a regra |
|---|---|---|
| Reconhecida corretamente | 92,2% | 87,0% |
| "Tire outra foto" | — | 11,6% |
| **Rocha errada mostrada** | **7,8%** | **1,4%** |

### Trechos alterados
**`ml/common.py` → `decide()`**: novo resultado `ambiguous`.
```python
# depois (novo passo, depois do limiar)
if best_score - second_score < cfg.get("min_margin", 0.0):
    return {"status": "ambiguous", ...}
```
**`lib/recognition/similarity.dart`**: a mesma regra em Dart.
- Novo `RecognitionStatus.ambiguous` e novo campo `minMargin` no `RecognitionConfig`.
- Se o Firestore não tiver o campo, vale 0, ou seja, regra desligada. Isso mantém compatibilidade com bases antigas.

**`lib/bloc/recognition_bloc.dart`**: `case "ambiguous"` emite `NotRecognized` com o pedido de outra foto.
O provider repassa o status, e a tela não mudou: o card laranja de "não reconhecido" já existia.

**`ml/evaluate.py`**: nova seção "Com a regra de margem" na saída, e grava `min_margin` no `config.json`.

**`ml/upload_firestore.py`**
- Envia `minMargin` no `recognition_config/current`.
- O fixture de teste ganhou 3 consultas "empatadas" (mistura de duas rochas), para conferir que o Dart também pede
  outra foto.
- Os IDs passaram a ser `str` normais; antes apareciam como `np.str_` na saída.

**Skill `adicionar-rochas`**: o passo 4 agora olha a % de rocha errada **com a margem** (meta ≈ 1–2%).

**`ml/RELATORIO_MODELO.md`**: nova seção 8.5 e a referência Lowe (2004), cujo "ratio test" inspira a regra.

### Verificado
- `flutter test`: 39 consultas (32 match, 3 ambiguous, 2 not_rock, 2 no_match). O Dart decide igual ao Python.
- Firestore lido de volta: 14 rochas com vetores íntegros, nenhum rascunho, `minMargin = 0.01`.

### ⚠️ Para a regra valer no celular
**Gere o app de novo** (`flutter run`). O app antigo continua funcionando com as 14 rochas, mas sem a regra de
margem: nos empates ele mostra a 1ª rocha, que pode estar errada.

### Nada foi instalado nesta versão.

---

## v0.4: Skill `adicionar-rochas` (cadastrar rochas novas arrastando fotos)

### Por quê
Antes, para adicionar uma rocha era preciso renomear as fotos à mão, editar o `rocks.json` e lembrar a ordem dos
scripts. Agora o fluxo é:
1. Você cria a pasta `ml/dataset/<Nome da Rocha>/` e arrasta as fotos.
2. Pede ao Claude algo como "adicionei fotos de granito".
3. A skill faz o resto: renomeia, cadastra, recalcula, avalia, publica no Firestore e testa.

### O que é uma "skill"?
É um arquivo de instruções (`SKILL.md`) que o Claude Code carrega quando o seu pedido combina com a descrição dela.
É uma "receita" que o Claude segue sempre do mesmo jeito. Fica em `aula11/.claude/skills/adicionar-rochas/SKILL.md`
e é versionada junto com o projeto.

### Arquivos novos
| Arquivo | Para que serve |
|---|---|
| `.claude/skills/adicionar-rochas/SKILL.md` | A receita: os 7 passos, quando parar e perguntar, como explicar ao usuário |
| `ml/add_rocks.py` | A parte repetitiva: padroniza o nome da pasta, renomeia as fotos, registra no `renomeacao.csv` e cria o rascunho no `rocks.json` |
| `ml/.credentials_path` | Uma linha com o caminho da chave do Firebase (fora do git). Evita digitar `$env:GOOGLE_APPLICATION_CREDENTIALS` |

**Regras do `add_rocks.py`**
- `Granito Rosa` → pasta `granito_rosa` (minúsculas, sem acento, `_` no lugar de espaço). Esse é o ID da rocha.
- Fotos com nome "solto" → `granito_rosa_001.jpg`, `_002`… em ordem de horário. Ele lê o horário do nome do
  WhatsApp, da captura de tela ou do `IMG_…`; se não achar, usa a data do arquivo.
- Fotos já no padrão não são tocadas, e a numeração continua de onde parou. Rodar duas vezes não estraga nada.
- `.heic` e outros formatos não suportados são ignorados, com aviso.
- Rochas com menos de 10 fotos geram um aviso.
- Rocha nova entra no `rocks.json` com `"_rascunho": true`.

### Mudanças
**`ml/upload_firestore.py`**
- Lê a chave do `.credentials_path` quando a variável de ambiente não está definida.
- **Recusa publicar cadastro em rascunho**, para o app não mostrar texto não revisado. Para forçar: `--allow-drafts`.
- O `--dry-run` agora **compara com o Firestore**: mostra as rochas novas, as atualizadas e as que estão lá mas
  saíram do dataset.
- `--prune` apaga do Firestore as rochas que você removeu do dataset.
- Para antes de estourar o limite de 1 MiB por documento.

**`lib/provider/recognition_provider.dart`**: o `prepare()` usa `load(forceRefresh: true)`.
```dart
// antes: carregava uma vez por execução do app (rocha nova só aparecia ao reiniciar)
ReferenceIndexProvider.helper.load(),
// depois: relê ao abrir a tela de reconhecimento (~3 leituras no Firestore)
ReferenceIndexProvider.helper.load(forceRefresh: true),
```

**`.gitignore`**: `/ml/.credentials_path` foi adicionado.

### Testado
- **Cópia temporária do dataset:**
  - Pasta com espaço e acento → id certo.
  - Fotos do WhatsApp e `IMG_` → ordem e numeração certas.
  - Foto nova numa rocha existente → continua no `_004`.
  - `.heic` → ignorado com aviso.
  - Segunda execução → nada muda.
- **Dataset real (simulação):**
  - 0 fotos a renomear.
  - Comparação com o Firestore: 2 rochas, ambas "atualizadas", nenhuma órfã.

### Nada foi instalado nesta versão.

---

## v0.3: Reconhecimento 100% no celular (ONNX) + rochas no Firestore

### Por quê
- **Antes (v0.2):** o app dependia de um servidor Python no PC, com o IP fixo no código. Só funcionava em casa, na
  mesma rede Wi-Fi.
- **Agora:** o modelo roda **dentro do celular**, e as rochas de referência ficam no **Firestore**.
- **Resultado:** funciona em qualquer lugar (ex.: na Unicamp, com dados móveis), sem servidor exposto, sem IP no
  código e sem cartão de crédito (plano Spark gratuito).

### A ideia em uma frase
O modelo PyTorch foi **convertido para ONNX** (formato que roda em qualquer plataforma), **comprimido para int8** e
colocado nos assets do app. O Firestore guarda só os **vetores** das fotos de referência e as descrições.

### 1. Python (`ml/`)
**Novos arquivos**
| Arquivo | Para que serve |
|---|---|
| `export_onnx.py` | PyTorch → ONNX fp32 (352 MB) → quantização int8 (**89 MB**) → teste de fidelidade → copia para `assets/models/` |
| `upload_firestore.py` | Publica `rocks/{id}` e `recognition_config/current` no Firestore. `--fixture` gera os dados do teste do Dart |
| `check_preprocess_parity.py` | Mede se o pré-processamento do Dart dá o mesmo resultado que o do Python |
| `RELATORIO_MODELO.md` | Relatório técnico: pipeline, hiperparâmetros, avaliação, referências, receita |

**`common.py`: pré-processamento próprio**
- Antes era usada a função pronta do open_clip, impossível de copiar exatamente em Dart.
- Agora há uma função simples, reimplementada igualzinha no app:
```python
# depois
img = img.resize((nw, nh), Image.BOX)        # lado menor -> 224, média de área
img = img.crop(...)                          # corte central 224x224
x = (x/255 - CLIP_MEAN) / CLIP_STD           # normalização
```
- `embed_images(..., backend="onnx")`: o índice passa a ser gerado com o **mesmo modelo int8 do app**. Vetores de
  modelos diferentes não são comparáveis.
- Nova função `decide()`: a regra de decisão num lugar só. O servidor, o upload e o teste do Dart usam a mesma.

**Recalibração com o modelo int8**: `match_threshold` 0.782 → **0.765** e `rock_threshold` 0.15 → **0.30**. O acerto
continua em 100% / 100%.

**O que foi instalado (venv)**
| Pacote | Para que |
|---|---|
| `onnx` | Formato de arquivo do modelo exportado |
| `onnxruntime` | Executa o ONNX no PC (fidelidade e índice) e faz a quantização int8 |
| `onnxscript` | Dependência do exportador ONNX do PyTorch |
| `firebase-admin` | Escreve no Firestore a partir do PC, com chave de conta de serviço |

### 2. Firestore
- Nova coleção `rocks/{id}`: nome, litologia, minerais, descrição e `embeddings`.
  - Os vetores são guardados em **float16 + base64**, porque o Firestore não aceita listas dentro de listas.
  - Isso dá ~53 KB por rocha com 40 fotos.
- Novo documento `recognition_config/current`: limiares, `logitScale`, as frases do filtro "é rocha?" e o `modelVersion`.
- Novo arquivo `firestore.rules`:
  - `rocks` e `recognition_config`: só leitura, e só para quem está logado.
  - Notas: cada usuário lê e escreve só as suas.
  - Todo o resto: bloqueado.

### 3. Flutter
**Novos arquivos**
| Arquivo | Para que serve |
|---|---|
| `lib/recognition/similarity.dart` | A regra de decisão em Dart puro: decodifica float16, filtro é-rocha, k-NN top-3, limiares |
| `lib/provider/embedding_service.dart` | Carrega o ONNX e transforma a foto em vetor. O pré-processamento roda em outro isolate (`compute`) para não travar a tela |
| `lib/provider/reference_index_provider.dart` | Lê `rocks` e `recognition_config` (padrão singleton `helper`, igual ao `GenericCrudProvider`) e confere o `modelVersion` |
| `test/recognition_similarity_test.dart` | Confere que o Dart decide **igual** ao Python |
| `test/preprocess_parity_test.dart` | Gera os tensores do Dart para comparar com o Python |

**`lib/provider/recognition_provider.dart`: reescrito, com a mesma assinatura**
```dart
// antes (v0.2): HTTP para o PC
Response response = await _dio.post("/recognize", data: form);
// depois (v0.3): tudo local
final index = await ReferenceIndexProvider.helper.load();     // Firestore
final query = await EmbeddingService.helper.embed(bytes);     // ONNX no celular
final r = decide(query, index.rocks, index.config);           // k-NN + limiares
```
💡 **Lição de arquitetura:** a tela e o BLoC praticamente não mudaram, porque o Provider esconde **de onde** vem o
resultado. É para isso que serve separar as camadas.

**`lib/bloc/recognition_bloc.dart`**
- Novo evento `PrepareRecognition`: pré-carrega o modelo e a base ao abrir a tela.
- O `catch` agora separa três casos, cada um com sua mensagem:
  - `RecognitionException`: mensagem pronta (ex.: "base ainda não publicada").
  - `FirebaseException`: permissão negada ou sem internet.
  - Outros erros.

**`lib/bloc/manage_bloc.dart`**: `onError` no stream de notas. Com as regras novas, quando ninguém está logado
(uid "default") a leitura é negada, e antes isso virava um erro não tratado.

**`lib/view/list_note.dart`**: o botão de reconhecimento dispara `ResetRecognition` + `PrepareRecognition`.

**O que foi instalado (pub)**
| Pacote | Versão | Para que |
|---|---|---|
| `flutter_onnxruntime` | 1.9.0 | Executa o modelo ONNX no Android/iOS (ONNX Runtime nativo 1.28.0) |
| `image` | 4.13.1 | Decodificar, girar (EXIF), redimensionar e cortar a foto em Dart puro |

### 4. Android
- `android/app/build.gradle`: `minSdkVersion` 23 → **24** (Android 7.0), o mínimo exigido pelo ONNX Runtime.
- `android/gradle.properties`: memória do Gradle de 1.5 GB → **4 GB**. O build falhava com `Java heap space`
  (o asset de 89 MB pesa).
- `android/app/proguard-rules.pro` (novo): `-keep class ai.onnxruntime.**`, para o R8 não remover as classes que o
  código nativo usa.
- `AndroidManifest.xml`: **removido** o `usesCleartextTraffic`, já que não existe mais HTTP local. Fica só o `INTERNET`.
- `pubspec.yaml`: o asset `assets/models/clip_visual_int8.onnx` foi registrado.

### 5. `.gitignore`
- Antes, `/ml` ignorava a pasta inteira, scripts inclusive.
- Agora são ignorados só as fotos (`ml/dataset/`), o `.venv`, o `index.npz`, os `.onnx` e as chaves de serviço do
  Firebase. Os scripts e o relatório passam a ser versionados.

### 6. Verificações feitas
| Teste | Resultado |
|---|---|
| ONNX fp32 vs. PyTorch | cosseno 1.0000 |
| ONNX int8 vs. PyTorch | cosseno médio 0.976 (quantização por canal testada: 0.737, descartada) |
| Pré-processamento Dart vs. Python (19 fotos) | cosseno médio 0.982, **19/19 decisões corretas** |
| `flutter test` (Dart decide igual ao Python) | ✅ passou |
| `flutter analyze` | sem erros |
| APK de release | 95 MB (armv7) · 105 MB (arm64) · 112 MB (x86_64) |

### Publicação da base (2026-11-14)
- ✅ **Chave de serviço** gerada e salva **fora** do repositório, em `C:\Users\<você>\chaves\`.
  - A variável `GOOGLE_APPLICATION_CREDENTIALS` diz ao `firebase-admin` onde está a chave.
  - Ela só vale na janela do terminal em que foi definida.
- ✅ **Base enviada** com `upload_firestore.py` e conferida lendo de volta do Firestore:
  - `rocks/gnaisse_granada_cianita`: 40 vetores (40 × 512)
  - `rocks/tronco_silicificado`: 39 vetores (39 × 512)
  - `recognition_config/current`: match 0.765 · rock 0.30 · topK 3 · 18 frases
- ⏳ **Publicar as regras** (você): colar `firestore.rules` em Firestore → Regras → Publicar.
- ⏳ **Testar no celular com dados móveis:** `flutter run`.

**Para atualizar a base no futuro** (fotos novas ou descrição alterada no `rocks.json`):
```powershell
cd aula11\ml
$env:GOOGLE_APPLICATION_CREDENTIALS = "C:\Users\<você>\chaves\<arquivo-da-chave>.json"
.\.venv\Scripts\python.exe build_index.py
.\.venv\Scripts\python.exe evaluate.py
.\.venv\Scripts\python.exe upload_firestore.py
```
O app não precisa ser gerado de novo: ele lê a base nova do Firestore.

---

## v0.2: Protótipo de reconhecimento (servidor Python no PC)

### Por quê
Primeira versão de ponta a ponta da ideia "tiro a foto → o app diz qual rocha é". O reconhecimento roda num
servidor Python no PC, e o celular manda a foto pela rede Wi-Fi de casa.

### 1. Dataset renomeado
- As fotos de `ml/dataset/<classe>/` ganharam nomes legíveis: `gnaisse_granada_cianita_001.jpg`,
  `tronco_silicificado_001.jpg`, `negativo_001.jpg`.
- A numeração segue a ordem do horário que estava no nome original do WhatsApp.
- `ml/dataset/renomeacao.csv` guarda `nome_original → nome_novo`, então dá para desfazer.
- Contagem: 40 fotos do gnaisse, 39 do tronco e 31 negativas.

### 2. Pasta `ml/` (Python)
| Arquivo | Para que serve |
|---|---|
| `requirements.txt` | Lista de pacotes Python do projeto |
| `common.py` | Carrega o modelo CLIP, transforma foto em vetor e faz o filtro "é rocha?" |
| `build_index.py` | Gera `index.npz`: um vetor por foto do dataset |
| `evaluate.py` | Mede o acerto e **calibra** os limiares (grava `config.json`) |
| `server.py` | Servidor HTTP (FastAPI) com `POST /recognize` |
| `rocks.json` | Nome e descrição de cada rocha (o "cadastro") |

### 3. O que foi instalado (no ambiente virtual `ml/.venv`)
O ambiente virtual (`python -m venv .venv`) é uma "caixinha" de pacotes só deste projeto, para não misturar com o
Python do sistema.
| Pacote | O que é | Por que |
|---|---|---|
| `torch` (PyTorch), versão CPU | Biblioteca de redes neurais da Meta | É o "motor" que executa o modelo CLIP. A versão CPU é bem menor que a com CUDA (GPU) |
| `open_clip_torch` | Implementação aberta do CLIP | Fornece a arquitetura ViT-B/32 e os pesos pré-treinados |
| `pillow` | Leitura de imagens | Abre JPG/PNG e corrige a rotação EXIF |
| `numpy` | Arrays numéricos | Contas com os vetores (similaridade) |
| `fastapi`, `uvicorn`, `python-multipart` | Servidor web | Recebem a foto do app pela rede |

**Download dos pesos do modelo (~600 MB)**: na primeira execução, o open_clip baixou do Hugging Face os pesos
`ViT-B-32 / laion2b_s34b_b79k`. Eles ficam em cache em `C:\Users\<você>\.cache\huggingface` e não são baixados de novo.

### 4. Flutter
**Novos arquivos**
- `lib/provider/recognition_provider.dart`: envia a foto ao servidor com `dio` (POST multipart).
- `lib/bloc/recognition_bloc.dart`:
  - Evento `RecognizeRequest` e estados `Recognizing` → `Recognized` / `NotRecognized` / `RecognitionError`.
  - Mesmo padrão do `ManageBloc`.
- `lib/view/recognize_screen.dart`:
  - Moldura com a foto, cuja borda muda de cor conforme o resultado.
  - Card com animação (fade + slide via `AnimatedSwitcher`).

**`main.dart`**: o novo BLoC foi registrado no `MultiBlocProvider`.
```dart
// depois
BlocProvider(create: (context) { return RecognitionBloc(); }),
```

**`list_note.dart`**: botão novo (ícone de paisagem) que abre a `RecognizeScreen`. O `heroTag` é próprio para não
conflitar com os outros FABs.

**`AndroidManifest.xml` (main)**
- Adicionada a permissão `INTERNET`, que antes só existia nos manifests de debug/profile.
- Adicionado `android:usesCleartextTraffic="true"`, para permitir HTTP sem "s" ao servidor local.

### Resultado medido
- Tronco × gnaisse: 100% de acerto.
- Negativas: 100% rejeitadas.
- Limiares: `match_threshold = 0.782` e `rock_threshold = 0.15`.

---

## v0.1: Correção: foto da câmera não subia para o Firestore

### O problema
A foto da câmera aparecia na moldura ("piscava duas vezes"), mas não era salva no banco, e nenhum erro aparecia.

### A causa
1. **O Firestore aceita no máximo 1 MiB por documento.** Uma foto da câmera tem vários MB, e o base64 ainda
   aumenta ~33%.
2. **O erro era engolido**: o código chamava `add()` sem `await`. O Future falhava "no vazio" e ninguém via.

### O que mudou
**`lib/view/widgets/pick_a_file.dart`**: a foto é reduzida já na captura.
```dart
// antes
await ImagePicker().pickImage(source: ImageSource.camera);
// depois
await ImagePicker().pickImage(
  source: ImageSource.camera,
  maxWidth: 800, maxHeight: 800, imageQuality: 60,   // ~100 KB
);
```
No FilePicker: `withData: true` (no Android os `bytes` vinham `null` sem isso) e `FileType.image`.

**`lib/provider/generic_crud_provider.dart`**: `await` nas escritas, para o erro "subir" até quem chamou.
```dart
// antes
noteCollection.doc(uid).collection("my_notes").add(note.toMap());
// depois
await noteCollection.doc(uid).collection("my_notes").add(note.toMap());
```

**`lib/bloc/manage_bloc.dart`**
- `on<SubmitEvent>` e `on<DeleteEvent>` passaram a ser `async`, com `try/catch` + `debugPrint`.
- Novo evento `SubscribeNoteStreamEvent`.
  - **Problema que ele resolve:** o BLoC começava a ouvir o Firestore no construtor, quando o `uid` ainda era
    `"default"`. Depois do login ele continuava ouvindo a pasta errada.
  - **Como resolve:** cancela a assinatura antiga e assina de novo com o `uid` atual.

**`lib/view/wrapper.dart`**: quando o `AuthBloc` muda para logado ou deslogado, o `listener` dispara
`SubscribeNoteStreamEvent` e `GetNoteListEvent` no `ManageBloc`. É a View fazendo a ponte entre os dois BLoCs.

### Nada foi instalado nesta versão.
