#!/usr/bin/env bash
set -euo pipefail

VERSION="${1:-26}"
ARCH="amd64"
PKG_NAME="ikario-kitchen"
DIST_DIR="dist"
STAGE="build/deb/${PKG_NAME}_${VERSION}_${ARCH}"

# Detect flet build output directory
BUILD_DIR=""
for cand in "build/linux" "build/flet/linux" "build/linux-x64" "build"; do
  if [ -d "$cand" ]; then
    # pick the one that contains files
    if [ "$(ls -A "$cand" 2>/dev/null)" ]; then
      BUILD_DIR="$cand"
      break
    fi
  fi
done

rm -rf "$STAGE"
mkdir -p "$STAGE/DEBIAN" "$STAGE/opt/ikario-kitchen" "$STAGE/usr/share/applications" "$STAGE/usr/share/icons/hicolor/256x256/apps" "$STAGE/usr/bin" "$DIST_DIR"

if [ -n "$BUILD_DIR" ] && [ -d "$BUILD_DIR" ]; then
  echo "Using build dir: $BUILD_DIR"
  cp -r "$BUILD_DIR"/* "$STAGE/opt/ikario-kitchen/"
else
  echo "WARNING: No flet linux build output found. Packaging source fallback."
  # Source fallback (requires python3 + deps on target)
  for d in core ui locales assets plugins binaries scripts; do
    if [ -d "$d" ]; then cp -r "$d" "$STAGE/opt/ikario-kitchen/"; fi
  done
  cp main.py requirements.txt pyproject.toml README.md "$STAGE/opt/ikario-kitchen/" 2>/dev/null || true
fi

# Ensure resources are present
for d in binaries locales assets plugins; do
  if [ -d "$d" ]; then
    mkdir -p "$STAGE/opt/ikario-kitchen/$d"
    cp -r "$d"/* "$STAGE/opt/ikario-kitchen/$d/" 2>/dev/null || true
  fi
done

# Detect executable
EXEC=""
for name in IkarioKitchen ikario_kitchen ikario-kitchen main; do
  if [ -f "$STAGE/opt/ikario-kitchen/$name" ]; then
    EXEC="$name"
    break
  fi
done
if [ -z "$EXEC" ]; then
  EXEC=$(find "$STAGE/opt/ikario-kitchen" -maxdepth 1 -type f -executable ! -name "*.so" | head -n 1 | xargs -r basename || true)
fi

cat > "$STAGE/DEBIAN/control" <<EOF
Package: ${PKG_NAME}
Version: ${VERSION}
Section: utils
Priority: optional
Architecture: ${ARCH}
Maintainer: SaneHyuke <sanehyuke@users.noreply.github.com>
Depends: libgtk-3-0, libgstreamer1.0-0, libgstreamer-plugins-base1.0-0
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
StartupWMClass=ikario_kitchen
EOF

if [ -n "$EXEC" ]; then
  chmod +x "$STAGE/opt/ikario-kitchen/$EXEC" || true
  cat > "$STAGE/usr/bin/ikario-kitchen" <<EOF
#!/usr/bin/env bash
cd /opt/ikario-kitchen
exec /opt/ikario-kitchen/${EXEC} "\$@"
EOF
else
  # Source fallback launcher
  cat > "$STAGE/usr/bin/ikario-kitchen" <<'EOF'
#!/usr/bin/env bash
cd /opt/ikario-kitchen
exec python3 main.py "$@"
EOF
fi
chmod 755 "$STAGE/usr/bin/ikario-kitchen"

if [ -f "assets/icons/ikario-kitchen.png" ]; then
  cp assets/icons/ikario-kitchen.png "$STAGE/usr/share/icons/hicolor/256x256/apps/ikario-kitchen.png"
  mkdir -p "$STAGE/usr/share/pixmaps"
  cp assets/icons/ikario-kitchen.png "$STAGE/usr/share/pixmaps/ikario-kitchen.png"
fi
# Install extra icon sizes if present
for s in 128 64 48 32; do
  if [ -f "assets/icons/ikario-kitchen-${s}.png" ]; then
    mkdir -p "$STAGE/usr/share/icons/hicolor/${s}x${s}/apps"
    cp "assets/icons/ikario-kitchen-${s}.png" "$STAGE/usr/share/icons/hicolor/${s}x${s}/apps/ikario-kitchen.png"
  fi
done

dpkg-deb --build "$STAGE" "$DIST_DIR/${PKG_NAME}_${VERSION}_${ARCH}.deb"
echo "Built $DIST_DIR/${PKG_NAME}_${VERSION}_${ARCH}.deb"
