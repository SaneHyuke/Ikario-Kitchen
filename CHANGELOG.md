# Changelog

Todas as mudanças notáveis do UKA Kitchen. Formato inspirado em
[Keep a Changelog](https://keepachangelog.com/pt-BR/1.1.0/).

## [Não lançado]

## [26.1] — 2026-12-12

### Adicionado
- **Zoom da interface (80%–200%) e fonte configurável** (`ui_qt/ui_scale.py`):
  escala em tempo real das métricas do QSS ativo (Material e Cyber), fonte
  global do app por família/tamanho base (8–20pt), atalhos `Ctrl++`/`Ctrl+=`,
  `Ctrl+-` e `Ctrl+0`, slider + seletor de fonte em Configurações →
  Aparência e Acessibilidade, indicador rápido `🔍 %` na barra superior e
  persistência via `QSettings`. Gauges da matriz/AVB e alturas de linha das
  tabelas acompanham a escala; HiDPI habilitado via
  `QT_ENABLE_HIGHDPI_SCALING=1`.
- **Tema Cyberpunk Neon HUD** (`ui_qt/theme_cyber_hud.qss`, ciano `#00F0FF` +
  violeta `#A855F7` + esmeralda `#10B981`) como pele alternativa ao Material 3
  Mint, alternável ao vivo em Configurações (persistido via `QSettings`) e
  cobrindo os mesmos seletores da UI atual. Novos widgets
  `ui_qt/cyber_widgets.py`: `CircularHudGauge` (binários no Dashboard, AVB2 na
  aba Boot) e `SuperMatrixVisualizer` (matriz proporcional do `super.img` na
  aba Super, alimentada pelo `lpdump` real via `set_data()`).
- **Gerenciador de Binários** (Configurações → Gerenciar Binários): status
  Instalado/Faltando por ferramenta, download dos faltantes com progresso e
  verificação SHA-256. Manifesto v2 em `binaries/manifest.json` (com
  compatibilidade aos formatos legado e schema v1) cobrindo 7z,
  payload-dumper-go, simg2img/img2simg, lpdump/lpmake/lpunpack/lpadd/lpflash,
  mkfs.erofs/extract.erofs/fsck.erofs, make_ext4fs/mke2fs/e2fsdroid,
  mkfs.f2fs/sload.f2fs, magiskboot, avbtool, zipalign, apksigner, signapk e
  smali/baksmali para Windows/Linux x64/Android ARM64.
  `scripts/fetch_binaries.py` ganhou `--platform`, `--only`, `--force` e
  `--check`; o workflow Android baixa os binários `android_arm64` antes do deploy.
- **AVB2/vbmeta** (`core/avb.py` + card na aba Boot): `info_image`,
  `make_vbmeta_image` com flags de desativação de verificação/hashtree
  (bit 0 + bit 1), `add_hash_footer`/`add_hashtree_footer` para partições
  repacotadas e chaves de teste AOSP `testkey_rsa2048.pem`/`testkey_rsa4096.pem`
  em `assets/keys/`.
- **Perfis de dispositivo** (`core/device_profiles.py` + `assets/profiles/`):
  perfis embutidos (genéricos A-only/A/B/Virtual A/B, Samsung Galaxy Exynos,
  Xiaomi, Motorola), importação de JSON/`lpdump`/`build.prop` e validação
  pré-build do limite do `super.img` na aba Build → Super.
- **Licença GPL-3.0** (`LICENSE` + `license` no `pyproject.toml`).

- Integração Linux **sem `.deb`**: `scripts/install_linux.sh` instala em
  `~/.local` (sem root) e o workflow publica
  `UKA-Kitchen-linux-x64-portable.tar.gz` com o app + instalador, e um
  **executável único** `UKA-Kitchen-linux-x64` (PyInstaller `--onefile`).
- Provisionamento automático de binários por plataforma
  (`scripts/fetch_binaries.py` + `binaries/manifest.json`): lpunpack, lpmake,
  lpdump, magiskboot, payload-dumper-go, zipalign, apksigner e smali/baksmali.
  O `BinaryManager` aceita URLs diretas ou membros de arquivos zip/tar.

- **Debloater real da base One UI**: `core/axml.py` lê o
  `AndroidManifest.xml` (AXML) sem dependências externas, o "Escanear" varre a
  árvore extraída e agrupa por pacote real (categoria, tamanho e caminhos),
  com busca, backup relativo e restauração.
- **Repack EROFS**: detecta o layout do `extract.erofs`
  (`config/<partição>_fs_config`, `_file_contexts`, `_fs_options`) e recupera
  automaticamente o `--mount-point`. Os configs são mesclados com a árvore
  atual, então arquivos adicionados/removidos no port não quebram o
  `mkfs.erofs`.
- `mkfs.erofs` Android (com `--fs-config-file`/`--file-contexts`) é baixado
  pelo manifesto; smali/baksmali 3.0.10 com suporte a **dex 041** (Android 16+).

### Mudado
- Identidade visual unificada como **UKA-Kitchen** (nome do repositório,
  ícones `uka-kitchen*.png`, `pyproject.toml`, scripts `.deb`, instalador
  portátil e workflows). Artefatos padronizados como `UKA-Kitchen-*` e
  `--add-data plugins` incluído nos builds Windows/Linux.

### Corrigido
- **“24 binários faltando” ao abrir o app**: as ferramentas sem URL no Linux
  (`fsck.erofs`, `signapk`) agora têm fonte — `fsck.erofs` estático do
  erofs-utils (v1.8.10 genérico; a v1.9.x exige AVX2) e o shim `signapk`
  também instalado pelo diálogo Gerenciar Binários. O `BinaryManager` passou
  a procurar também em `/usr/sbin`/`/sbin` (PATH de sessão gráfica costuma
  excluí-los) e a criar symlinks em `binaries/linux_x64/` para ferramentas
  já instaladas via pacotes do sistema. `sha256` vazio/`null` é tratado
  como opcional e não bloqueia o download (entradas do build-tools seguem
  sem hash fixado).
- URLs mortas do manifesto antigo: `signapk.jar` (repositório removido; no
  Windows o fluxo principal é o `apksigner.jar`) e `baksmali` 3.0.12
  (passa a usar o jar do Google Maven).
- Repack EXT4/F2FS agora resolve `make_ext4fs`/`mke2fs`/`mkfs.f2fs`/
  `sload.f2fs` pelo `BinaryManager` (binários baixados ou PATH), não apenas
  via `shutil.which`.
- **Patch de assinatura do `services.jar`**: agora edita o dex direto e
  entende o container dex 041 do Android 16. O baksmali só lia a primeira
  entrada do container e o smali 3.0.10 não regravava o container, então o
  patch podia reportar sucesso sem alterar os métodos reais. O patcher corrige
  `compareSignatures(...)I`, `compareSignatureArrays`, `comparePackageSignatures`
  e `verifySignatures`, reescreve o JAR no lugar (backup `.bak`) e informa a
  quantidade real de métodos alterados. Os `services.odex`/`.vdex`/`.art`
  antigos ao lado do JAR são renomeados para `.bak`, senão a ART continuaria
  carregando o código compilado sem o patch.
- O `.deb`/ZIP agora empacotam `locales/`, `assets/` e `binaries/` (antes a
  interface instalada aparecia com chaves cruas e sem ferramentas).
- `.deb` Linux do CI exigia `GLIBC_2.38` (build no Ubuntu 24.04) e não abria em
  sistemas com glibc mais antiga (ex.: Linux Mint 21.3, glibc 2.35). O job Linux
  agora compila em `ubuntu-22.04`.

## [v0.1.9] — 2026-12-08

### Mudado
- **UI migrada de Flet para PySide6 (Qt)** no desktop. `main.py` agora inicia
  `ui_qt.app`; a interface Flet anterior permanece em `ui/` como referência
  (`main_flet.py`).
- Nova UI Qt em `ui_qt/` com tema **Material 3 Expressive** alinhado ao MIO
  Kitchen: paleta verde-menta (`#52DFB0`), superfícies tonais
  (`#0F1512`/`#171D19`/`#262B27`), cantos expressivos e fontes Google Sans/Roboto.
- Navegação lateral com grupos: **Início · Projeto · Modificar · Construir ·
  Scripts · Configurações** (estilo MIO Kitchen), com sub-abas por grupo.
- Header compacto: seletor de projeto, `+ Novo Projeto`, idioma em menu,
  badge de logs e toggle do inspector.
- Console de logs recolhível com filtro ALL/INFO/WARN/ERROR, auto-scroll,
  limpar e exportar.
- `requirements.txt`/`pyproject.toml`: dependência principal passa a ser
  `PySide6`; script de entrada `uka-kitchen = "ui_qt.app:main"`.

### Adicionado
- Empacotamento Qt: `scripts/build_deb_qt.sh` gera um `.deb` a partir da saída
  do PyInstaller (`dist/UKAKitchen`), com desktop entry e ícones.
- Workflows Windows/Linux atualizados para **PyInstaller** (sem Flutter/Flet).
- `CHANGELOG.md`.

### Corrigido
- **Tela cinza/em branco:** o `section_header(... expand=True)` dentro da coluna
  rolável do dashboard gerava um layout de 100.000 px e cobria a área de
  conteúdo com um bloco sólido. O `expand` vertical indevido foi removido.
- Barra de progresso do dashboard espremida (agora com `expand` no eixo certo).
- `.deb` instalado em `/opt` sem permissão de escrita: o app agora usa
  `~/.local/share/UKAKitchen` para `projects/`, `binaries/` e `plugins/`.
- Detecção de EROFS com magic number em ordem de bytes invertida e extração via
  `fsck.erofs` quando `extract.erofs` não está disponível.
- Diálogo de novo projeto: `NameError: dialog is not defined` nos callbacks
  Criar/Cancelar.

### Removido / Legado
- Android (`.apk`) passa a ser legado: o workflow Android foi mantido apenas
  para execução manual e a Release é desktop-only (Windows + Linux `.deb`).
- `NavigationRail` do Flet foi abandonado (quebrava no Flet 1.1.4 desktop);
  a barra lateral Qt substitui a navegação por abas.

## [v0.1.8]

### Mudado
- Tema HUD/Cyber Dark no Flet, navegação horizontal em abas, console de logs
  responsivo (painel no desktop e gaveta modal no mobile).

## [v0.1.7]

### Adicionado
- Botão **+ Novo Projeto** sempre visível no header e **Project Inspector**
  lateral (criar/excluir projeto, switches de extração, selecionar/extrair ROM).
- Dashboard estilo *workspace summary* do CRB: cards de resumo, Device e Kernel.

## [v0.1.6]

### Mudado
- Reestruturação modular da UI Flet: `ui/theme.py`, `ui/state.py`,
  `ui/components/` e `ui/views/` (dashboard, extrator, partições, boot, tweaks,
  patching, build, configurações).

## [v0.1.5]

### Corrigido
- Permissão de escrita em instalação de sistema (`/opt`): dados do usuário
  passam para `~/.local/share/UKAKitchen`.

## [v0.1.4]

### Adicionado
- Pacote `.deb` *source* (`Architecture: all`) para compatibilidade com CPUs
  antigas, além do pacote gerado pelo Flet.

## [v0.1.3] e [v0.1.2]

### Corrigido
- Builds do GitHub Actions: `flet build --yes` (sem prompt interativo) e setup
  do Android SDK sem o pacote obsoleto `tools`.

## [v0.1.1]

### Adicionado
- Módulos avançados: Samsung CSC/OMC, patching/assinatura (APK/ZIP,
  `services.jar`), gerenciador de `super.img` e ponte Android
  (root/Shizuku/armazenamento).
- Workflows endurecidos (permissões de release, artefatos tolerantes a falha).

## [v0.1.0]

### Adicionado
- Estrutura inicial do projeto: motor em Python, UI Flet, binários por
  plataforma, CI/CD para Windows/Linux/Android e Release por tag.
