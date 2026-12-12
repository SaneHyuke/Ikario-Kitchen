#!/usr/bin/env bash
set -euo pipefail

VERSION="${1:-26}"
ARCH="all"
PKG_NAME="uka-kitchen"
DIST_DIR="dist"
STAGE="build/deb-src/${PKG_NAME}_${VERSION}_${ARCH}"

rm -rf "$STAGE"
mkdir -p "$STAGE/DEBIAN" "$STAGE/opt/uka-kitchen" "$STAGE/usr/share/applications" "$STAGE/usr/share/icons/hicolor/256x256/apps" "$STAGE/usr/bin" "$DIST_DIR"

# Copy source app
for d in core ui locales assets plugins binaries scripts; do
  if [ -d "$d" ]; then cp -r "$d" "$STAGE/opt/uka-kitchen/"; fi
done
cp main.py requirements.txt pyproject.toml README.md "$STAGE/opt/uka-kitchen/" 2>/dev/null || true

cat > "$STAGE/DEBIAN/control" <<EOF
Package: ${PKG_NAME}
Version: ${VERSION}
Section: utils
Priority: optional
Architecture: ${ARCH}
Maintainer: SaneHyuke <sanehyuke@users.noreply.github.com>
Depends: python3 (>= 3.10), python3-venv, python3-pip
Description: UKA Kitchen - Android ROM kitchen (source package)
 A modern ROM kitchen inspired by CRB Kitchen, built with Python/Flet.
 This package runs from source (compatible with older CPUs).
EOF

cat > "$STAGE/DEBIAN/postinst" <<'EOF'
#!/usr/bin/env bash
set -e
if command -v python3 >/dev/null 2>&1; then
  python3 -m pip install --break-system-packages -r /opt/uka-kitchen/requirements.txt >/dev/null 2>&1 || \
  python3 -m pip install -r /opt/uka-kitchen/requirements.txt >/dev/null 2>&1 || true
fi
exit 0
EOF
chmod 755 "$STAGE/DEBIAN/postinst"

cat > "$STAGE/usr/share/applications/uka-kitchen.desktop" <<EOF
[Desktop Entry]
Name=UKA Kitchen
Comment=Android ROM kitchen
Exec=/usr/bin/uka-kitchen
Icon=uka-kitchen
Terminal=false
Type=Application
Categories=Utility;Development;
StartupWMClass=uka_kitchen
EOF

cat > "$STAGE/usr/bin/uka-kitchen" <<'EOF'
#!/usr/bin/env bash
cd /opt/uka-kitchen
exec python3 main.py "$@"
EOF
chmod 755 "$STAGE/usr/bin/uka-kitchen"

if [ -f "assets/icons/uka-kitchen.png" ]; then
  cp assets/icons/uka-kitchen.png "$STAGE/usr/share/icons/hicolor/256x256/apps/uka-kitchen.png"
  mkdir -p "$STAGE/usr/share/pixmaps"
  cp assets/icons/uka-kitchen.png "$STAGE/usr/share/pixmaps/uka-kitchen.png"
fi

dpkg-deb --build "$STAGE" "$DIST_DIR/${PKG_NAME}_${VERSION}_${ARCH}.deb"
echo "Built $DIST_DIR/${PKG_NAME}_${VERSION}_${ARCH}.deb"
