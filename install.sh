#!/bin/bash
# BenderRemote - Instalador completo
set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
INSTALL_DIR="$HOME/benderremote"

echo ""
echo "╔══════════════════════════════════════╗"
echo "║        BenderRemote Installer        ║"
echo "║   Gerenciador SSH e RDP para Linux   ║"
echo "╚══════════════════════════════════════╝"
echo ""

# 1. Dependências
echo "📦 Instalando dependências..."
sudo apt install -y \
    python3-gi python3-gi-cairo \
    gir1.2-gtk-3.0 gir1.2-vte-2.91 \
    gir1.2-rsvg-2.0 librsvg2-bin \
    python3-paramiko freerdp3-x11 2>/dev/null | \
    grep -E "^(Setting up|already)" || true
echo "✅ Dependências OK"

# 2. Copiar arquivos
echo ""
echo "📂 Instalando em $INSTALL_DIR..."
if [ "$SCRIPT_DIR" != "$INSTALL_DIR" ]; then
    mkdir -p "$INSTALL_DIR"
    cp -r "$SCRIPT_DIR"/* "$INSTALL_DIR/"
fi
chmod +x "$INSTALL_DIR/main.py"
chmod +x "$INSTALL_DIR/update.sh"
echo "✅ Arquivos copiados"

# 3. Instalar ícone
echo ""
echo "🎨 Instalando ícone..."
for SIZE in 48 128 256; do
    mkdir -p "$HOME/.local/share/icons/hicolor/${SIZE}x${SIZE}/apps"
    cp "$INSTALL_DIR/assets/icon_${SIZE}.png" \
       "$HOME/.local/share/icons/hicolor/${SIZE}x${SIZE}/apps/benderremote.png"
done
gtk-update-icon-cache "$HOME/.local/share/icons/hicolor/" 2>/dev/null || true
echo "✅ Ícone instalado"

# 4. Launcher no terminal
echo ""
echo "🚀 Criando launcher..."
cat > "$INSTALL_DIR/benderremote" << EOF
#!/bin/bash
cd "$INSTALL_DIR"
exec python3 "$INSTALL_DIR/main.py" "\$@"
EOF
chmod +x "$INSTALL_DIR/benderremote"
[ -d "$HOME/bin" ] && ln -sf "$INSTALL_DIR/benderremote" "$HOME/bin/benderremote" || true

# 5. Arquivo .desktop
echo ""
echo "🖥️  Criando atalhos..."
DESKTOP_FILE="[Desktop Entry]
Version=1.0
Type=Application
Name=BenderRemote
GenericName=Gerenciador de Conexões Remotas
Comment=Gerenciador de conexões SSH e RDP para Linux
Exec=python3 $INSTALL_DIR/main.py
Icon=benderremote
Terminal=false
StartupNotify=true
StartupWMClass=BenderRemote
Categories=Network;RemoteAccess;System;
Keywords=ssh;rdp;remote;terminal;"

# Menu de aplicativos
mkdir -p "$HOME/.local/share/applications"
echo "$DESKTOP_FILE" > "$HOME/.local/share/applications/benderremote.desktop"
chmod +x "$HOME/.local/share/applications/benderremote.desktop"
update-desktop-database "$HOME/.local/share/applications/" 2>/dev/null || true

# Área de trabalho
XDG_DESKTOP="$(xdg-user-dir DESKTOP 2>/dev/null || echo $HOME/Desktop)"
if [ -d "$XDG_DESKTOP" ]; then
    echo "$DESKTOP_FILE" > "$XDG_DESKTOP/BenderRemote.desktop"
    chmod +x "$XDG_DESKTOP/BenderRemote.desktop"
    gio set "$XDG_DESKTOP/BenderRemote.desktop" metadata::trusted true 2>/dev/null || true
    echo "✅ Atalho na área de trabalho criado"
fi

echo ""
echo "╔═══════════════════════════════════════╗"
echo "║      ✅  Instalação concluída!        ║"
echo "╠═══════════════════════════════════════╣"
echo "║  Como abrir:                          ║"
echo "║  • Ícone na área de trabalho          ║"
echo "║  • Menu Apps → BenderRemote           ║"
echo "║  • Terminal: benderremote             ║"
echo "╚═══════════════════════════════════════╝"
echo ""
