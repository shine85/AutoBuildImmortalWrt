#!/bin/bash
# Prepare chasey-dev immortalwrt-mt798x-rebase (25.12) for JCG Q30 Pro
# running hanwckf bl-mt798x U-Boot (NMBM layout, ubi 113152k).
# Run inside the cloned source tree root.
set -euo pipefail

DTS="target/linux/mediatek/dts/mt7981b-jcg-q30-pro.dts"

# 1. Enable NMBM in Q30 Pro DTS and align ubi size to 113152k (0x6e80000).
#    Kernel already has CONFIG_MTD_NAND_MTK_BMT=y; only DTS enablement is missing.
if ! grep -q "mediatek,nmbm" "$DTS"; then
  python3 - "$DTS" <<'PYEOF'
import sys
path = sys.argv[1]
src = open(path).read()
old = "\t\tspi-tx-bus-width = <4>;\n\t\tspi-rx-bus-width = <4>;\n"
new = old + "\n\t\tmediatek,nmbm;\n\t\tmediatek,bmt-max-ratio = <1>;\n\t\tmediatek,bmt-max-reserved-blocks = <64>;\n"
assert old in src, "spi_nand anchor not found"
src = src.replace(old, new, 1)
assert "reg = <0x0580000 0x7000000>;" in src, "ubi reg not found"
src = src.replace("reg = <0x0580000 0x7000000>;", "reg = <0x0580000 0x6e80000>;", 1)
open(path, "w").write(src)
print("DTS patched: mediatek,nmbm + ubi 0x6e80000")
PYEOF
else
  echo "DTS already patched, skipping"
fi
grep -A2 "mediatek,nmbm" "$DTS"
grep -B1 -A1 'label = "ubi"' "$DTS"

# 2. Add Nikki + PassWall2 feeds (fei's 23.05 default proxy plugins).
for feed in \
  "src-git nikki https://github.com/nikkinikki-org/OpenWrt-nikki.git;main" \
  "src-git passwall_packages https://github.com/xiaorouji/openwrt-passwall-packages.git;main" \
  "src-git passwall2 https://github.com/xiaorouji/openwrt-passwall2.git;main"; do
  name=$(echo "$feed" | awk '{print $2}')
  grep -q "^src-git $name " feeds.conf.default || echo "$feed" >> feeds.conf.default
done
cat feeds.conf.default

# 3. KuCat theme + config (fei's 23.05 default theme, sirpdboy, master = latest LuCI).
[ -d package/luci-theme-kucat ] || git clone --depth=1 https://github.com/sirpdboy/luci-theme-kucat.git package/luci-theme-kucat
[ -d package/luci-app-kucat-config ] || git clone --depth=1 https://github.com/sirpdboy/luci-app-kucat-config.git package/luci-app-kucat-config
