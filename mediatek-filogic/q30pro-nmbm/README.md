# JCG Q30 Pro NMBM 25.12 (hanwckf U-Boot)

Source build for JCG Q30 Pro running hanwckf bl-mt798x U-Boot
(`mt7981_jcg_q30-fip-fixed-parts.bin`, NMBM layout, ubi 113152k).

- Source: chasey-dev/immortalwrt-mt798x-rebase, branch 25.12 (pinned commit in workflow)
- DTS patch (`prepare.sh`): add `mediatek,nmbm` + bmt parameters to
  `mt7981b-jcg-q30-pro.dts`, ubi size `0x7000000` -> `0x6e80000` (113152k).
  Kernel already ships `CONFIG_MTD_NAND_MTK_BMT=y`; only DTS enablement was missing.
- Config: `mt7981-ax3000.config` builds only `jcg_q30-pro`, default packages
  plus Nikki (`nikki`, `luci-app-nikki`, `luci-i18n-nikki-zh-cn`, mihomo-meta core).
- Workflow: `.github/workflows/build-q30pro-nmbm-25.12.yml`, manual trigger only.
  Artifact contains the sysupgrade `.itb`, sha256 and manifest.

Flash via hanwckf U-Boot failsafe web UI, do not keep settings.
This NMBM DTS variant is not device-tested upstream; confirm failsafe access
and keep Factory/fip backups before flashing.
