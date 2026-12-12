# UKA Kitchen

[![Build Windows](https://github.com/SaneHyuke/UKA-Kitchen/actions/workflows/build-windows.yml/badge.svg)](https://github.com/SaneHyuke/UKA-Kitchen/actions/workflows/build-windows.yml)
[![Build Linux (.deb)](https://github.com/SaneHyuke/UKA-Kitchen/actions/workflows/build-linux-deb.yml/badge.svg)](https://github.com/SaneHyuke/UKA-Kitchen/actions/workflows/build-linux-deb.yml)
[![Release](https://github.com/SaneHyuke/UKA-Kitchen/actions/workflows/release.yml/badge.svg)](https://github.com/SaneHyuke/UKA-Kitchen/actions/workflows/release.yml)

**UKA Kitchen** é uma ROM Kitchen moderna para desktop, inspirada nos fluxos do CRB Kitchen 4.x e do MIO Kitchen, com foco em uma interface limpa (Material 3 Expressive), modularidade e automação de build.

> Stack principal: **Python 3.11+ + PySide6 (Qt)** no desktop (Windows/Linux). O motor é Python puro e os binários externos ficam separados por plataforma (nunca commitados no git).

## ✨ Recursos

- **Desktop:** Windows (portátil `.zip`) e Linux (`.deb`, portátil `.tar.gz` e executável único).
- **Android:** APK via Qt for Android (`pyside6-android-deploy`), apenas manual no CI.
- **UI moderna:** Material 3 Expressive dark (verde-menta `#52DFB0`), rail de navegação compacto, tabelas densas e console de logs em tempo real. Tema alternativo **Cyberpunk Neon HUD** (ciano `#00F0FF` + violeta `#A855F7` + esmeralda `#10B981`, `ui_qt/theme_cyber_hud.qss`) alternável ao vivo em Configurações → Tema da interface, com medidores circulares de telemetria (binários/super/AVB) e matriz visual das partições do `super.img` alimentados por dados reais (`ui_qt/cyber_widgets.py`).
- **Gerenciador de projetos:** criar, abrir, limpar e alternar projetos (`projects/<nome>/input|work|output`).
- **Extração inteligente (auto-detecção):** `.zip`, `.tar`, `.tar.md5`, `.ozip`, `payload.bin`, `super.img` e imagens `.img`.
- **Partições / FS:** detecção e extração/repack para **EROFS**, **EXT4** e **F2FS** (via ferramentas externas).
- **Boot/Kernel:** unpack/repack com `magiskboot`, patch de `fstab` para remover AVB/dm-verity/forceencrypt (com backup).
- **AVB2/vbmeta:** inspeção (`info_image`), geração de `vbmeta.img` com verificação/hashtree desabilitados e assinatura de partições com hash/hashtree footer via `avbtool` (`core/avb.py`), com chaves de teste AOSP em `assets/keys/`.
- **Debloater:** catálogo por categoria (Google/Samsung/Xiaomi-MIUI/Facebook), com backup antes de remover.
- **SELinux/build.prop:** utilitários para leitura/edição segura de `build.prop` e preservação/merge de `fs_config`/`file_contexts`.
- **Build:** repack de partições, repack de `super.img` via `lpmake`, geração de ZIP flashável (updater-script + update-binary shell) e TAR Odin.
- **Perfis de dispositivo:** validação pré-build do tamanho do `super.img` por modelo (`assets/profiles/` + importação de JSON/`lpdump`/`build.prop`).
- **Binários externos:** download automático com checksum SHA-256 por plataforma (`binaries/manifest.json`, botão **Configurações → Gerenciar Binários**).

## 📁 Estrutura

```text
UKA-Kitchen/
├── core/                     # Motor (projetos, extração, partições, boot, AVB, perfis, build, binários)
├── ui_qt/                    # Interface PySide6 (tema, views, diálogo de binários)
├── binaries/                 # Binários externos por plataforma (gitignored) + manifest.json
│   ├── windows/
│   ├── linux_x64/
│   └── android_arm64/
├── assets/
│   ├── icons/                # Ícones uka-kitchen*.png
│   ├── keys/                 # Chaves de teste (APK + AVB rsa2048/rsa4096)
│   └── profiles/             # Perfis de dispositivo embutidos (JSON)
├── projects/                 # Projetos de ROM (ignorado no git)
├── plugins/                  # Extensões
├── locales/                  # Traduções (pt_BR, en_US, es_ES e outras)
├── scripts/                  # fetch_binaries.py, empacotamento .deb, instalador Linux
└── .github/workflows/        # CI/CD (Windows, Linux .deb, Android APK, Release)
```

## 🚀 Como rodar (desenvolvimento)

### Requisitos
- Python 3.11+
- Java (apenas para smali/baksmali/apksigner/signapk) e `openssl` (para o `avbtool` assinar RSA)
- Ferramentas externas conforme a operação — baixe pelo app ou pelo script abaixo.

### Instalação
```bash
python -m venv .venv
source .venv/bin/activate  # Linux/macOS
# .venv\Scripts\activate   # Windows
pip install -r requirements.txt
```

### Executar
```bash
python3 main.py
```

## 🐧 Integração Linux sem .deb (portátil)

Baixe `UKA-Kitchen-linux-x64-portable.tar.gz` da Release e instale sem root:

```bash
mkdir -p ~/uka && tar -xzf UKA-Kitchen-linux-x64-portable.tar.gz -C ~/uka
cd ~/uka
./install_linux.sh UKA-Kitchen            # instala em ~/.local
# opções: --prefix /outro/dir  |  --uninstall
```

O instalador copia o app para `<prefix>/opt/uka-kitchen`, cria o comando
`<prefix>/bin/uka-kitchen`, o atalho no menu e o ícone. Nada de `sudo`/`dpkg`.

Também é publicado um **executável único** (sem instalador):

```bash
chmod +x UKA-Kitchen-linux-x64
./UKA-Kitchen-linux-x64
```

## 🔧 Binários externos

O UKA Kitchen resolve binários nesta ordem:
1. `binaries/<plataforma>/` (empacotado/local, baixado pelo gerenciador)
2. PATH do sistema — incluindo `/usr/sbin`, `/sbin` (onde vivem `mke2fs`, `mkfs.f2fs` etc., mesmo quando a sessão gráfica iniciou com PATH enxuto) e, no Windows, o 7-Zip em `Program Files`

No Linux, ao baixar os faltantes o app também cria symlinks em `binaries/linux_x64/` para as ferramentas já instaladas via pacotes do sistema presentes no Mint/Ubuntu (`7z`, `simg2img`, `mke2fs`, `mkfs.f2fs`, `fsck.erofs`, ...), então elas passam a aparecer como disponíveis sem download extra.

Plataformas: `windows`, `linux_x64`, `android_arm64`

| Categoria | Binários | Finalidade |
|---|---|---|
| Extração | `7z`, `payload-dumper-go` | Extrair `.zip`, `.tar.md5`, `.ozip` e `payload.bin` |
| Sparse/Dinâmico | `simg2img`, `img2simg`, `lpdump`, `lpmake`, `lpunpack`, `lpadd`, `lpflash` | Converter sparse e inspecionar/reempacotar `super.img` |
| Sistemas de arquivos | `mkfs.erofs`, `extract.erofs`, `fsck.erofs`, `make_ext4fs`, `mke2fs`, `e2fsdroid`, `mkfs.f2fs`, `sload.f2fs` | Extrair/reconstruir EROFS, EXT4 e F2FS preservando contextos SELinux |
| Boot/AVB | `magiskboot`, `avbtool` | Unpack/repack de `boot.img`, gerar `vbmeta.img` e assinar partições (AVB2) |
| Assinatura | `zipalign`, `apksigner.jar`, `signapk`, `baksmali.jar`, `smali.jar` | Alinhar/assinar APKs/ZIPs e patchar `services.jar` |

> Nota: o AOSP não possui um `lpclear` standalone — a ferramenta real é o `lpflash` (incluído).

### Download automático

- **No app:** Configurações → **Gerenciar Binários** mostra Instalado/Faltando por ferramenta e baixa os faltantes com barra de progresso (verificando o SHA-256 do manifesto).
- **Pelo terminal/CI:**
  ```bash
  python3 scripts/fetch_binaries.py                    # plataforma atual
  python3 scripts/fetch_binaries.py --platform android_arm64
  python3 scripts/fetch_binaries.py --only avbtool,magiskboot
  python3 scripts/fetch_binaries.py --check            # exit 1 se faltar algo
  ```
- Os workflows de Windows/Linux/Android chamam `fetch_binaries.py` antes de empacotar.

O manifesto `binaries/manifest.json` (formato v2, ver `binaries/manifest.example.json`)
lista URL oficial, arquivo-membro (zip/tar), categoria e `sha256` do arquivo instalado
por ferramenta/plataforma. O gerenciador (`core/binary_manager.py`) também entende o
formato legado `{plataforma: {ferramenta: spec}}` e o schema v1
(`platforms.<plat>.tools[]` + `cross_platform_jars`).

No Linux, `simg2img`/`img2simg`, `mke2fs`, `mkfs.f2fs`/`sload.f2fs` e `fsck.erofs`
também podem vir dos pacotes do sistema (`android-sdk-libsparse-utils`,
`android-sdk-ext4-utils`, `f2fs-tools`, `erofs-utils`, `p7zip-full`) via PATH.

## 🔐 AVB2 / vbmeta

Na aba **Boot** da interface (card “AVB2 / vbmeta”) ou via `core/avb.py`:

- `info_image` — inspeciona metadados AVB de `boot.img`/`vbmeta.img`/partições.
- `make_vbmeta_image` — gera `vbmeta.img` incluindo descritores das imagens
  informadas e com flags de desativação (**bit 0 = verificação, bit 1 = hashtree**;
  as duas juntas = `flags=3`).
- `add_hash_footer` / `add_hashtree_footer` — (re)assina partições repacotadas
  (`system`, `vendor`, `product`, `boot`, ...) no lugar, com as chaves de teste
  `testkey_rsa2048.pem` / `testkey_rsa4096.pem` de `assets/keys/`.

> Faça backup das imagens antes de aplicar footers: o `avbtool` anexa o rodapé AVB ao próprio arquivo.

## 📱 Perfis de dispositivo

Perfis JSON em `assets/profiles/` (genéricos A-only/A/B/Virtual A/B, Samsung Galaxy
Exynos, Xiaomi, Motorola) com codinome, fabricante, ABI, esquema de partições,
tamanho do `super`, partições dinâmicas esperadas e flags (ex.: `tar.md5` Samsung).

Na aba **Build → Super** você seleciona um perfil e a UI valida, antes do build, se a
soma das imagens cabe no limite do perfil (com confirmação se exceder). Novos perfis
podem ser importados na hora a partir de um JSON, de um dump do `lpdump` ou de um
`build.prop` extraído — eles são salvos na pasta de dados do usuário
(`~/.local/share/UKAKitchen/profiles/` em instalação de sistema).

## 🧱 Build / Empacotamento (CI)

Workflows em `.github/workflows/`:
- `build-windows.yml`: PyInstaller no Windows (`UKA-Kitchen`) + artefato ZIP portátil
- `build-linux-deb.yml`: PyInstaller no Linux (`UKA-Kitchen`) + pacote `.deb`, portátil `.tar.gz` e executável único
- `release.yml`: cria Release no GitHub (tag `v*` ou manual, `permissions: contents: write`) e anexa os artefatos
- `build-android-apk.yml`: Android via Qt for Android (`pyside6-android-deploy`), apenas manual; baixa os binários `android_arm64` antes do deploy

Todos incluem `--add-data` para `locales`, `assets`, `plugins` e `binaries`
(separador `;` no Windows, `:` no Linux).

### Gerar release
Crie uma tag e envie:
```bash
git tag v26.4
git push origin v26.4
```

## ⚠️ Notas importantes (ROM)

- Operações de ROM exigem binários compatíveis com a arquitetura/OS (coloque em `binaries/<plataforma>/`, baixe pelo Gerenciar Binários ou use o PATH).
- No Android, manipular `super.img` grandes pode exigir permissões de armazenamento e binários `aarch64`.
- O ZIP flashável gerado inclui um `update-binary` **shell** (TWRP/OrangeFox) que flasheia imagens de `images/` (A/B suportado). Revise sempre o pacote antes de flashar.
- Sempre faça backup antes de remover apps/patchar imagens/assinar partições.

## 🗺️ Roadmap
- [x] Editor base de `build.prop` (leitura/edição segura) + módulo de plugins (`core/plugins.py`)
- [x] Gerenciador de plugins (loader dinâmico em `plugins/`)
- [x] Base para ZIP flashável A/B/dynamic partitions (update-binary shell + detecção de slot)
- [x] Extração/repack EROFS/EXT4/F2FS (wrappers) + inspeção/repack de `super.img` via lpdump/lpmake
- [x] Assinatura de APK/ZIP (apksigner/signapk) + zipalign + patch de assinatura (services.jar, inclui container dex 041 do Android 16)
- [x] Perfis de dispositivo avançados (validação por modelo/partição, importação de perfil)
- [x] Assinatura AVB2 / vbmeta (`core/avb.py` + card na aba Boot)
- [x] Gerenciador de Binários (download automático com checksum + CI)

## Mantenedor

SaneHyuke (@SaneHyuke)

## Licença

GPL-3.0 — veja o arquivo [`LICENSE`](LICENSE) na raiz do repositório.
