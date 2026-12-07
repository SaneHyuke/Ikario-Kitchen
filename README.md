# Ikario Kitchen

[![Build Windows](https://github.com/SaneHyuke/Ikario-Kitchen/actions/workflows/build-windows.yml/badge.svg)](https://github.com/SaneHyuke/Ikario-Kitchen/actions/workflows/build-windows.yml)
[![Build Linux (.deb)](https://github.com/SaneHyuke/Ikario-Kitchen/actions/workflows/build-linux-deb.yml/badge.svg)](https://github.com/SaneHyuke/Ikario-Kitchen/actions/workflows/build-linux-deb.yml)
[![Build Android (APK)](https://github.com/SaneHyuke/Ikario-Kitchen/actions/workflows/build-android-apk.yml/badge.svg)](https://github.com/SaneHyuke/Ikario-Kitchen/actions/workflows/build-android-apk.yml)
[![Release](https://github.com/SaneHyuke/Ikario-Kitchen/actions/workflows/release.yml/badge.svg)](https://github.com/SaneHyuke/Ikario-Kitchen/actions/workflows/release.yml)

**Ikario Kitchen** é uma ROM Kitchen moderna e multiplataforma, inspirada no fluxo do CRB Kitchen 4.x, com foco em uma interface limpa (Dark Mode), modularidade e automação de build.

> Stack principal: **Python 3.11+ + Flet** (UI e motor no mesmo codebase), com binários externos separados por plataforma.

## ✨ Recursos (base do projeto)

- **Multiplataforma (alvo):** Windows (`.exe`/portátil), Linux (`.deb`) e Android (`.apk`).
- **UI moderna (estilo CRB 4.x):** tema dark (`#121212` / `#1E1E1E`), destaque `#00A8E8`, navegação lateral, cards e painel de logs em tempo real.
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
├── ui/                   # Interface Flet (app + componentes)
├── binaries/             # Binários externos por plataforma
│   ├── windows/
│   ├── linux_x64/
│   └── android_arm64/
├── projects/             # Projetos de ROM (ignorado no git, exceto .gitkeep)
├── plugins/              # Extensões futuras
├── locales/              # Traduções (pt_BR, en_US, es_ES)
├── scripts/              # Scripts de empacotamento (ex: build_deb.sh)
├── assets/               # Ícones/recursos
└── .github/workflows/    # CI/CD (Windows, Linux .deb, Android APK, Release)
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
python main.py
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
- `build-windows.yml`: build Windows (Flet) + artefato ZIP
- `build-linux-deb.yml`: build Linux (Flet) + pacote `.deb`
- `build-android-apk.yml`: build Android APK (Flet)
- `release.yml`: cria Release no GitHub (tag `v*` ou manual) e anexa os artefatos

### Gerar release
Crie uma tag e envie:
```bash
git tag v0.1.0
git push origin v0.1.0
```

## ⚠️ Notas importantes (Android/ROM)

- Operações de ROM exigem binários compatíveis com a arquitetura/OS.
- No Android, manipular `super.img` grandes pode exigir permissões de armazenamento e binários `aarch64` estáticos.
- O ZIP flashável gerado inclui um `update-binary` **placeholder**; para uso real em dispositivo, substitua por um updater compatível (ex.: Magisk/edify updater apropriado ao seu cenário).
- Sempre faça backup antes de remover apps/patchar imagens.

## 🗺️ Roadmap
- [ ] Editor visual avançado de `build.prop` com validação
- [ ] Gerenciador de plugins
- [ ] Perfis de dispositivo para flashable ZIP (A/B, slots, dynamic partitions)
- [ ] Extração/empacotamento EROFS/EXT4/F2FS mais completo por plataforma
- [ ] Assinatura de APK/ZIP e metadados de build

## Licença
Defina a licença do projeto (ex.: MIT/Apache-2.0) antes da primeira release pública.
