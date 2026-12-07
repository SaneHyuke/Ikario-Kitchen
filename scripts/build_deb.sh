#!/usr/bin/env bash
set -euo pipefail

VERSION="${1:-0.1.0}"
ARCH="amd64"
PKG_NAME="ikario-kitchen"
BUILD_DIR="build/linux"
DIST_DIR="dist"
STAGE="build/deb/${PKG_NAME}_${VERSION}_${ARCH}"

rm -rf "$STAGE"
mkdir -p "$STAGE/DEBIAN" "$STAGE/opt/ikario-kitchen" "$STAGE/usr/share/applications" "$STAGE/usr/share/icons/hicolor/256x256/apps" "$STAGE/usr/bin" "$DIST_DIR"

# Copy built app (flet build linux output)
if [ -d "$BUILD_DIR" ]; then
  cp -r "$BUILD_DIR"/* "$STAGE/opt/ikario-kitchen/"
fi

# Copy binaries/resources if present
for d in binaries locales assets plugins; do
  if [ -d "$d" ]; then
    mkdir -p "$STAGE/opt/ikario-kitchen/$d"
    cp -r "$d"/* "$STAGE/opt/ikario-kitchen/$d/" || true
  fi
done

cat > "$STAGE/DEBIAN/control" <<EOF
Package: ${PKG_NAME}
Version: ${VERSION}
Section: utils
Priority: optional
Architecture: ${ARCH}
Maintainer: Ikario Kitchen <noreply@example.com>
Description: Ikario Kitchen - Android ROM kitchen (multiplatform)
 A modern ROM kitchen inspired by CRB Kitchen, built with Python/Flet.
EOF

cat > "$STAGE/usr/share/applications/ikario-kitchen.desktop" <<EOF
[Desktop Entry]
Name=Ikario Kitchen
Comment=Android ROM kitchen
Exec=/usr/bin/ikario-kitchen
Icon=ikario-kitchen
Terminal=false
Type=Application
Categories=Utility;Development;
EOF

cat > "$STAGE/usr/bin/ikario-kitchen" <<'EOF'
#!/usr/bin/env bash
exec /opt/ikario-kitchen/ikario_kitchen "$@"
EOF
chmod 755 "$STAGE/usr/bin/ikario-kitchen"

# Placeholder icon (text) - replace with real PNG in assets/icons.
if [ -f "assets/icons/ikario-kitchen.png" ]; then
  cp assets/icons/ikario-kitchen.png "$STAGE/usr/share/icons/hicolor/256x256/apps/ikario-kitchen.png"
fi

dpkg-deb --build "$STAGE" "$DIST_DIR/${PKG_NAME}_${VERSION}_${ARCH}.deb"
echo "Built $DIST_DIR/${PKG_NAME}_${VERSION}_${ARCH}.deb"
