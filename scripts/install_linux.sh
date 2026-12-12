#!/usr/bin/env bash
# Instalador portátil do UKA Kitchen para Linux (sem .deb e sem root).
#
# Uso:
#   ./install-linux.sh [APP_DIR] [--prefix DIR] [--uninstall]
#
# - APP_DIR: pasta com o executável UKA-Kitchen (padrão: ./UKA-Kitchen)
# - --prefix: destino (padrão: ~/.local)
# - --uninstall: remove a instalação
set -euo pipefail

PREFIX="${HOME}/.local"
APP_SRC=""
DO_UNINSTALL=0

usage() {
  sed -n '2,9p' "$0" | sed 's/^# \{0,1\}//'
}

while [ "$#" -gt 0 ]; do
  case "$1" in
    --prefix) PREFIX="$2"; shift 2 ;;
    --uninstall) DO_UNINSTALL=1; shift ;;
    -h|--help) usage; exit 0 ;;
    *) APP_SRC="$1"; shift ;;
  esac
done

APP_DEST="${PREFIX}/opt/uka-kitchen"
BIN_PATH="${PREFIX}/bin/uka-kitchen"
DESKTOP_DIR="${PREFIX}/share/applications"
DESKTOP_FILE="${DESKTOP_DIR}/uka-kitchen.desktop"
ICON_DIR="${PREFIX}/share/icons/hicolor/256x256/apps"
ICON_FILE="${ICON_DIR}/uka-kitchen.png"

if [ "$DO_UNINSTALL" = 1 ]; then
  rm -rf "$APP_DEST" "$BIN_PATH" "$DESKTOP_FILE" "$ICON_FILE" "$DESKTOP_DIR/mimeinfo.cache"
  command -v update-desktop-database >/dev/null 2>&1 && [ -d "$DESKTOP_DIR" ] && update-desktop-database "$DESKTOP_DIR" 2>/dev/null || true
  # Remove apenas diretórios vazios pertencentes à instalação.
  rmdir "$ICON_DIR" "$DESKTOP_DIR" "$(dirname "$BIN_PATH")" "$(dirname "$APP_DEST")" 2>/dev/null || true
  echo "UKA Kitchen removido de ${PREFIX}."
  exit 0
fi

if [ -z "$APP_SRC" ]; then
  for candidate in ./UKA-Kitchen ./dist/UKA-Kitchen ./UKAKitchen ./dist/UKAKitchen; do
    if [ -d "$candidate" ]; then APP_SRC="$candidate"; break; fi
  done
fi

if [ -z "$APP_SRC" ] || [ ! -d "$APP_SRC" ]; then
  echo "ERRO: pasta do app não encontrada. Passe o caminho: ./install-linux.sh /caminho/UKA-Kitchen" >&2
  exit 1
fi
# Executável principal dentro da pasta do app (UKA-Kitchen ou legado UKAKitchen).
APP_BIN=""
for exe_name in UKA-Kitchen UKAKitchen; do
  if [ -x "$APP_SRC/$exe_name" ]; then APP_BIN="$exe_name"; break; fi
done
if [ -z "$APP_BIN" ]; then
  APP_BIN="$(find "$APP_SRC" -maxdepth 1 -type f -executable ! -name "*.so" | head -n 1 | xargs -r basename)"
fi
if [ -z "$APP_BIN" ] || [ ! -x "$APP_SRC/$APP_BIN" ]; then
  echo "ERRO: $APP_SRC/UKA-Kitchen não é executável." >&2
  exit 1
fi

echo "Instalando em ${PREFIX} (sem root)..."
rm -rf "$APP_DEST"
mkdir -p "$APP_DEST"
cp -r "$APP_SRC"/. "$APP_DEST"/
chmod +x "$APP_DEST/$APP_BIN"

mkdir -p "$(dirname "$BIN_PATH")"
cat > "$BIN_PATH" <<EOF
#!/usr/bin/env bash
exec "${APP_DEST}/${APP_BIN}" "\$@"
EOF
chmod 755 "$BIN_PATH"

mkdir -p "$DESKTOP_DIR" "$ICON_DIR"
cat > "$DESKTOP_FILE" <<EOF
[Desktop Entry]
Name=UKA Kitchen
Comment=Android ROM kitchen
Exec=${BIN_PATH}
Icon=uka-kitchen
Terminal=false
Type=Application
Categories=Utility;Development;
StartupWMClass=UKA-Kitchen
EOF

if [ -f "assets/icons/uka-kitchen.png" ]; then
  cp "assets/icons/uka-kitchen.png" "$ICON_FILE"
fi

command -v update-desktop-database >/dev/null 2>&1 && update-desktop-database "$DESKTOP_DIR" 2>/dev/null || true

echo
echo "Instalado com sucesso:"
echo "  app:     ${APP_DEST}"
echo "  comando: ${BIN_PATH}"
echo "  menu:    ${DESKTOP_FILE}"
echo
case ":${PATH}:" in
  *":${PREFIX}/bin:"*) echo "Rode: uka-kitchen" ;;
  *) echo "Adicione ${PREFIX}/bin ao PATH ou rode: ${BIN_PATH}" ;;
esac
