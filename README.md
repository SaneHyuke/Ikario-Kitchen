# UKA Kitchen

[![Build Windows](https://github.com/SaneHyuke/Ikario-Kitchen/actions/workflows/build-windows.yml/badge.svg)](https://github.com/SaneHyuke/Ikario-Kitchen/actions/workflows/build-windows.yml)
[![Build Linux (.deb)](https://github.com/SaneHyuke/Ikario-Kitchen/actions/workflows/build-linux-deb.yml/badge.svg)](https://github.com/SaneHyuke/Ikario-Kitchen/actions/workflows/build-linux-deb.yml)
[![Release](https://github.com/SaneHyuke/Ikario-Kitchen/actions/workflows/release.yml/badge.svg)](https://github.com/SaneHyuke/Ikario-Kitchen/actions/workflows/release.yml)

**UKA Kitchen** é uma ROM Kitchen moderna para desktop, inspirada nos fluxos do CRB Kitchen 4.x e do MIO Kitchen, com foco em uma interface limpa (Material 3 Expressive), modularidade e automação de build.

> Stack principal: **Python 3.11+ + PySide6 (Qt)** no desktop (Windows/Linux). O motor é Python puro e os binários externos ficam separados por plataforma.

## ✨ Recursos (base do projeto)

- **Desktop:** Windows (`.exe`/portátil) e Linux (`.deb`).
- **Android:** APK via Qt for Android (`pyside6-android-deploy`).
- **UI moderna:** Material 3 Expressive dark (verde-menta `#52DFB0`), rail de navegação compacto, tabelas densas e console de logs em tempo real.
- **UI legada:** a interface Flet anterior permanece em `ui/` como referência.
- **Gerenciador de projetos:** criar, abrir, limpar e alternar projetos (`projects/<nome>/input|work|output`).
- **Extração inteligente (auto-detecção):** `.zip`, `.tar`, `.tar.md5`, `.ozip` (hook), `payload.bin`, `super.img` e imagens `.img`.
- **Partições / FS:** detecção e extração/repack para **EROFS**, **EXT4** e **F2FS** (via ferramentas externas).
- **Boot/Kernel:** unpack/repack com `magiskboot`, patch de `fstab` para remover AVB/dm-verity/forceencrypt (com backup).
- **Debloater:** catálogo por categoria (Google/Samsung/Xiaomi-MIUI/Facebook), com backup antes de remover.
- **SELinux/build.prop:** utilitários para leitura/edição segura de `build.prop` e preservação/merge de `fs_config`/`file_contexts`.
- **Build:** repack de partições, repack de `super.img` via `lpmake`, geração de ZIP flashável (updater-script dinâmico) e TAR.
- **Binários por plataforma:** `binaries/windows/`, `binaries/linux_x64/`, `binaries/android_arm64/`.

## 📁 Estrutura

```text
Ikario-Kitchen/
├── core/                 # Motor (projetos, extração, partições, boot, build, binários)
├── ui_qt/                # Interface atual em PySide6 (tema, views, componentes)
├── ui/                   # Interface Flet legada (referência)
├── binaries/             # Binários externos por plataforma
│   ├── windows/
│   ├── linux_x64/
│   └── android_arm64/
├── projects/             # Projetos de ROM (ignorado no git, exceto .gitkeep)
├── plugins/              # Extensões futuras
├── locales/              # Traduções (pt_BR, en_US, es_ES)
├── scripts/              # Scripts de empacotamento (ex: build_deb_qt.sh)
├── assets/               # Ícones/recursos
└── .github/workflows/    # CI/CD (Windows, Linux .deb, Release)
```

## 🚀 Como rodar (desenvolvimento)

### Requisitos
- Python 3.11+
- Ferramentas externas conforme a operação (ex.: `magiskboot`, `lpunpack/lpmake`, `mkfs.erofs/extract.erofs`, `7z`, `payload-dumper-go`)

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

Baixe `Ikario-Kitchen-linux-x64-portable.tar.gz` da Release e instale sem root:

```bash
mkdir -p ~/ikario && tar -xzf Ikario-Kitchen-linux-x64-portable.tar.gz -C ~/ikario
cd ~/ikario
./install_linux.sh IkarioKitchen            # instala em ~/.local
# opções: --prefix /outro/dir  |  --uninstall
```

O instalador copia o app para `<prefix>/opt/ikario-kitchen`, cria o comando
`<prefix>/bin/ikario-kitchen`, o atalho no menu e o ícone. Nada de `sudo`/`dpkg`.

Também é publicado um **executável único** (sem instalador):

```bash
chmod +x Ikario-Kitchen-linux-x64
./Ikario-Kitchen-linux-x64
```

## 🔧 Binários externos

O Ikario Kitchen resolve binários nesta ordem:
1. `binaries/<plataforma>/` (empacotado/local)
2. PATH do sistema

Plataformas:
- `windows`
- `linux_x64`
- `android_arm64`

Veja `binaries/manifest.example.json` para um formato de manifesto de download.

## 🧱 Build / Empacotamento (CI)

Workflows em `.github/workflows/`:
- `build-windows.yml`: PyInstaller no Windows + artefato ZIP portátil
- `build-linux-deb.yml`: PyInstaller no Linux + pacote `.deb`
- `release.yml`: cria Release no GitHub (tag `v*` ou manual) e anexa os artefatos
- `build-android-apk.yml`: Android via Qt for Android (PySide6 + `pyside6-android-deploy`), apenas manual

### Gerar release
Crie uma tag e envie:
```bash
git tag v26.4
git push origin v26.4
```

## ⚠️ Notas importantes (ROM)

- Operações de ROM exigem binários compatíveis com a arquitetura/OS (coloque em `binaries/<plataforma>/` ou no PATH).
- No Android, manipular `super.img` grandes pode exigir permissões de armazenamento e binários `aarch64` estáticos.
- O ZIP flashável gerado inclui um `update-binary` **shell** (TWRP/OrangeFox) que flasheia imagens de `images/` (A/B suportado). Revise sempre o pacote antes de flashar.
- Sempre faça backup antes de remover apps/patchar imagens.

## 🗺️ Roadmap
- [x] Editor base de `build.prop` (leitura/edição segura) + módulo de plugins (`core/plugins.py`)
- [x] Gerenciador de plugins (loader dinâmico em `plugins/`)
- [x] Base para ZIP flashável A/B/dynamic partitions (update-binary shell + detecção de slot)
- [x] Extração/repack EROFS/EXT4/F2FS (wrappers) + inspeção/repack de `super.img` via lpdump/lpmake
- [x] Assinatura de APK/ZIP (apksigner/signapk) + zipalign + patch de assinatura (services.jar, inclui container dex 041 do Android 16)
- [ ] Perfis de dispositivo avançados (validação por modelo/partição)
- [ ] Assinatura AVB2 / vbmeta e metadados completos de build

## Mantenedor

SaneHyuke (@SaneHyuke)

## Licença
Defina a licença do projeto (ex.: MIT/Apache-2.0) antes da primeira release pública.
