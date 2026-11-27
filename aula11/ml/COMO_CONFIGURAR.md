# Como configurar o projeto em outro computador

Guia para quem vai rodar o app de reconhecimento de rochas, ou cadastrar rochas novas, num PC diferente do original.

## O que vem pelo GitHub e o que não vem

Ao clonar o repositório você já recebe quase tudo, **inclusive o modelo de IA** (`aula11/assets/models/clip_visual_int8.onnx`, 89 MB).
Algumas coisas ficam de fora **de propósito**:

| Fica de fora | Por quê | Como obter |
|---|---|---|
| `ml/.venv/` (ambiente virtual) | Tem caminhos e programas específicos de cada computador. Copiar de outro PC não funciona | **Recrie** com o passo a passo abaixo |
| `ml/dataset/` (fotos das rochas) | São fotos pesadas (~35 MB) e mudam com frequência | Peça ao dono do projeto (zip / Google Drive) |
| `ml/index.npz` | É gerado a partir das fotos | `build_index.py` gera de novo |
| Chave do Firebase e `ml/.credentials_path` | **Segredo**: quem tem a chave tem acesso total ao banco | Cada pessoa gera a **sua própria** chave (veja abaixo) |

> **O que é o venv?** É uma "caixa" com um Python e os pacotes só deste projeto (PyTorch, ONNX, Firebase…).
> Assim, o que é instalado aqui não interfere em outros projetos do computador. Por isso os comandos usam
> `.\.venv\Scripts\python.exe` em vez de só `python`.

---

## Cenário 1: só quero usar o app

Não precisa de Python. O modelo vem pelo git, e as rochas vêm do Firestore.

```powershell
git clone https://github.com/JulioMorino/SI700-dispositivos-moveis.git
cd SI700-dispositivos-moveis\aula11
flutter pub get
flutter run
```
No app, crie uma conta (e-mail e senha), entre e toque no botão com ícone de paisagem para reconhecer uma rocha.

Requisitos: Flutter 3.32+ e um celular com Android 7.0+.

---

## Cenário 2: quero cadastrar rochas novas (skill `adicionar-rochas`)

### 2.1 Instalar o Python
Python **3.13** ([python.org](https://www.python.org/downloads/)). Na instalação, marque "Add Python to PATH".

### 2.2 Criar o ambiente virtual e instalar os pacotes
```powershell
cd SI700-dispositivos-moveis\aula11\ml
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
# torch versão CPU primeiro (a versão com GPU é bem maior e não é necessária)
.\.venv\Scripts\python.exe -m pip install torch==2.15.0 torchvision==0.29.2 --index-url https://download.pytorch.org/whl/cpu
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```
Na primeira vez que um script rodar, o modelo CLIP (~600 MB) é baixado automaticamente. Ele fica em cache em
`C:\Users\<você>\.cache\huggingface`.

> ⚠️ **Erro `No such file or directory ... torch ... LICENSE` / "Windows Long Path support"?**
> O pacote do torch tem arquivos com caminhos muito longos, e o Windows recusa caminhos acima de 260 caracteres.
> Escolha uma das soluções:
> - Clonar o projeto numa pasta curta, ex.: `C:\dev\SI700-dispositivos-moveis`.
> - Ativar caminhos longos: PowerShell **como administrador** →
>   `New-ItemProperty -Path "HKLM:\SYSTEM\CurrentControlSet\Control\FileSystem" -Name LongPathsEnabled -Value 1 -PropertyType DWORD -Force`
>   e reiniciar o PC.
>
> Depois, apague o `.venv` e repita este passo.

### 2.3 Receber as fotos
Copie a pasta `dataset/` que o dono do projeto enviar para `aula11\ml\dataset\`. Ela deve ficar assim:
```
ml\dataset\gnaisse_granada_cianita\...
ml\dataset\tronco_silicificado\...
ml\dataset\_negativos\...
```
⚠️ **Por que precisa de todas as fotos, e não só das rochas novas?** A cada publicação, os scripts recalculam a base
**inteira** a partir da pasta local e recalibram os limiares com todas as rochas e com as negativas. Sem as fotos
antigas, a calibração sai errada e o reconhecimento das rochas antigas piora.
**Combinem uma pasta compartilhada** (ex.: Google Drive) como fonte oficial das fotos, e sempre atualizem a cópia
local antes de publicar. Senão, um de vocês pode sobrescrever o trabalho do outro no Firestore.

### 2.4 Ter acesso ao Firebase (com a sua própria chave)
1. **O dono do projeto** adiciona o seu e-mail: Console do Firebase → ⚙️ Configurações do projeto → **Usuários e
   permissões** → Adicionar membro → função **Editor**.
2. **Você** gera a sua chave: Console → ⚙️ Configurações do projeto → **Contas de serviço** → **Gerar nova chave
   privada**. Salve o JSON **fora** do repositório (ex.: `C:\Users\<você>\chaves\`).
3. Crie o arquivo `aula11\ml\.credentials_path` com uma única linha: o caminho completo da sua chave. Ele já está no
   `.gitignore` e não vai para o GitHub.

> Nunca mande a sua chave por WhatsApp, e-mail ou git. Se vazar, apague-a em Contas de serviço e gere outra.

### 2.5 Testar se está tudo certo
```powershell
.\.venv\Scripts\python.exe add_rocks.py --dry-run          # deve listar as pastas, sem nada para renomear
.\.venv\Scripts\python.exe upload_firestore.py --dry-run   # deve listar as rochas que já estão no Firestore
```

### 2.6 Cadastrar uma rocha
1. Crie a pasta `ml\dataset\<Nome da Rocha>\` e coloque as fotos (10 ou mais, em JPG/PNG, com ângulos, distâncias
   e luz variados).
2. No Claude Code, aberto na pasta `aula11`, diga algo como *"adicionei fotos de granito"*. A skill
   `adicionar-rochas` faz o resto e pergunta o que precisar.

Sem o Claude Code, a sequência manual é (detalhes em `.claude/skills/adicionar-rochas/SKILL.md`):
```powershell
.\.venv\Scripts\python.exe add_rocks.py            # renomeia + cria o rascunho no rocks.json (preencha!)
.\.venv\Scripts\python.exe build_index.py          # embeddings
.\.venv\Scripts\python.exe evaluate.py             # acerto + limiares
.\.venv\Scripts\python.exe upload_firestore.py     # publica
```

---

## Cenário 3: regerar o modelo (raro)
Só é necessário se você mudar o modelo (outra arquitetura ou outros pesos):
```powershell
.\.venv\Scripts\python.exe export_onnx.py
```
Isso troca o `.onnx` do app. Depois é preciso **gerar o app de novo** e **republicar a base** (build_index →
evaluate → upload), porque vetores de modelos diferentes não são comparáveis. Mude também o `MODEL_VERSION` em
`common.py` e o `modelVersion` em `lib/provider/embedding_service.dart`.

Mais detalhes técnicos: [RELATORIO_MODELO.md](RELATORIO_MODELO.md).
