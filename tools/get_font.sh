#!/usr/bin/env bash
# Downloads Monocraft (SIL Open Font License, github.com/IdreesInc/Monocraft), the free Minecraft-style pixel font used for the captions.
set -e
cd "$(dirname "$0")/.."
mkdir -p assets/fonts
if [ -f assets/fonts/minecraft.ttf ] || [ -f assets/fonts/Monocraft.ttf ]; then echo "font already here"; exit 0; fi
tmp=$(mktemp -d)
git clone --depth 1 https://github.com/IdreesInc/Monocraft.git "$tmp/m" >/dev/null 2>&1
cp "$tmp/m/dist/Monocraft-ttf/Monocraft.ttf" assets/fonts/Monocraft.ttf
cp "$tmp/m/LICENSE" assets/fonts/Monocraft-OFL.txt
rm -rf "$tmp"
echo "font ready: assets/fonts/Monocraft.ttf"
