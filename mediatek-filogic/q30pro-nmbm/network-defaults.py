"""为 Q30 Pro 生成首启模板，发布前从最终 FIT 核对四份文件。"""

import argparse
from pathlib import Path
import re
import subprocess

LAN = "192.168.99.1"
SSIDS = ("joey", "joey-5G")
LAN_SCRIPT = "bin/config_generate"
WIFI_SCRIPT = "lib/wifi/mtwifi.uc"
DAT = "etc/wireless/mediatek/mt7981.dbdc.b{}.dat"


def replace_once(text, old, new):
    if text.count(old) != 1:
        raise ValueError(f"上游首启模板已变化，无法唯一定位 {old!r}")
    return text.replace(old, new)


def templates():
    lan = Path("package/base-files/files", LAN_SCRIPT).read_text(encoding="utf-8")
    if 'netm=${netmask:-"255.255.255.0"}' not in lan:
        raise ValueError("默认 LAN 掩码已变化，请核对发布说明中的 /24 网段")
    default = 'lan) ipad=${ipaddr:-"192.168.1.1"}'
    lan = replace_once(lan, default, default.replace("192.168.1.1", LAN))

    mtk = Path("package/mtk")
    wifi = (mtk / "applications/mtwifi-cfg-ucode/files" / WIFI_SCRIPT).read_text(encoding="utf-8")
    files = {LAN_SCRIPT: lan}
    for index, ssid in enumerate(SSIDS):
        path = DAT.format(index)
        dat = (mtk / "drivers/wifi-profile/files/mt7981" / Path(path).name).read_text(encoding="utf-8")
        options = {
            "SSID1": ssid, "WPAPSK1": "", "own_ip_addr": LAN,
            "AuthMode": "OPEN", "EncrypType": "NONE", "RekeyMethod": "DISABLE",
            "PMFMFPC": "0", "PMFMFPR": "0", "PMFSHA256": "0",
        }
        for field, value in options.items():
            dat, count = re.subn(rf"^{field}=.*$", f"{field}={value}", dat, flags=re.M)
            if count != 1:
                raise ValueError(f"{path} 中 {field} 数量异常")
        files[path] = dat
    if wifi.count('"encryption": "none"') != 1:
        raise ValueError("上游 mtwifi 首启模板的开放网络默认值已变化")
    for band, ssid in zip(("2.4G", "5G"), SSIDS):
        wifi = replace_once(wifi, f'ssid: "ImmortalWrt-{band}"', f'ssid: "{ssid}"')
    files[WIFI_SCRIPT] = wifi
    return files


def verify(image):
    offset = int(subprocess.check_output(["fdtget", "-t", "u", image, "/images/rootfs-1", "data-position"]))

    def read(path):
        return subprocess.check_output(["unsquashfs", "-cat", "-o", str(offset), image, path])

    expected_files = templates()
    for path, expected in expected_files.items():
        if read(path) != expected.encode() or (Path("files") / path).read_bytes() != expected.encode():
            raise ValueError(f"镜像与本次首启模板不一致，停止发布 {path}")
    print(f"CUSTOM_ROUTER_IP={LAN}")
    print(f"Q30_SSID_2G={SSIDS[0]}")
    print(f"Q30_SSID_5G={SSIDS[1]}")
    print("Q30_WIFI_ENCRYPTION=none")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", metavar="ITB")
    args = parser.parse_args()
    if args.verify:
        verify(args.verify)
        return

    # 公开默认网络不加密，提醒首次登录后立即设置无线密码。
    for path, text in templates().items():
        dest = Path("files") / path
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(text, encoding="utf-8", newline="\n")
        dest.chmod(0o755 if path in (LAN_SCRIPT, WIFI_SCRIPT) else 0o644)


if __name__ == "__main__":
    main()
