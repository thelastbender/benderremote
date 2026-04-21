#!/bin/bash
# BenderRemote - Script de atualização
set -e

INSTALL_DIR="$HOME/benderremote"

echo "=== BenderRemote Updater ==="
echo ""

if [ -f "$INSTALL_DIR/version.py" ]; then
    CURRENT=$(grep VERSION "$INSTALL_DIR/version.py" | cut -d'"' -f2)
    echo "📌 Versão atual: v$CURRENT"
fi

# Check if it's a git repo
if [ -d "$INSTALL_DIR/.git" ]; then
    echo "📦 Buscando atualizações do GitHub..."
    cd "$INSTALL_DIR"
    git fetch origin
    NEW=$(git log HEAD..origin/main --oneline 2>/dev/null | wc -l)
    if [ "$NEW" = "0" ]; then
        echo "✅ Já está na versão mais recente!"
        exit 0
    fi
    echo "🆕 $NEW atualização(ões) disponível(is)"
    read -p "Atualizar? [s/N] " CONFIRM
    if [[ ! "$CONFIRM" =~ ^[sS]$ ]]; then
        echo "Cancelado."
        exit 0
    fi
    git pull origin main
else
    # Fallback: manual .tar.gz in Downloads
    PACKAGE=$(ls -t "$HOME/Downloads"/benderremote_v*.tar.gz 2>/dev/null | head -1)
    if [ -z "$PACKAGE" ]; then
        echo "❌ Nenhum pacote encontrado em ~/Downloads"
        echo "   Clone o repositório com:"
        echo "   git clone https://github.com/thelastbender/benderremote ~/benderremote"
        exit 1
    fi
    echo "📦 Pacote: $(basename $PACKAGE)"
    NEW_VERSION=$(tar -xzOf "$PACKAGE" benderremote/version.py 2>/dev/null | grep VERSION | cut -d'"' -f2)
    echo "🆕 Nova versão: v$NEW_VERSION"
    read -p "Atualizar? [s/N] " CONFIRM
    if [[ ! "$CONFIRM" =~ ^[sS]$ ]]; then
        echo "Cancelado."; exit 0
    fi
    TMP=$(mktemp -d)
    tar -xzf "$PACKAGE" -C "$TMP"
    rsync -a --exclude='.git' "$TMP/benderremote/" "$INSTALL_DIR/"
    rm -rf "$TMP"
fi

NEW_VER=$(grep VERSION "$INSTALL_DIR/version.py" | cut -d'"' -f2)
echo ""
echo "✅ BenderRemote atualizado para v$NEW_VER!"
