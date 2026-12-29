"""为 Q30 Pro 生成首启模板，发布前从最终 FIT 核对四份文件。"""

import argparse
import os
from pathlib import Path
import re
import secrets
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


def templates(key):
    lan = Path("package/base-files/files", LAN_SCRIPT).read_text(encoding="utf-8")
    if 'netm=${netmask:-"255.255.255.0"}' not in lan:
        raise ValueError("默认 LAN 掩码已变化，请核对发布说明中的 /24 网段")
    default = 'lan) ipad=${ipaddr:-"192.168.1.1"}'
    lan = replace_once(lan, default, default.replace("192.168.1.1", LAN))

    mtk = Path("package/mtk")
    wifi = (mtk / "applications/mtwifi-cfg-ucode/files" / WIFI_SCRIPT).read_text(encoding="utf-8")
    wifi = replace_once(wifi, '"encryption": "none"',
                        '"encryption": "sae-mixed",\n        "key": "' + key + '"')
    files = {LAN_SCRIPT: lan}
    for index, band in enumerate(("2.4G", "5G")):
        ssid = SSIDS[index]
        wifi = replace_once(wifi, f'ssid: "ImmortalWrt-{band}"', f'ssid: "{ssid}"')
        path = DAT.format(index)
        dat = (mtk / "drivers/wifi-profile/files/mt7981" / Path(path).name).read_text(encoding="utf-8")
        options = {
            "SSID1": ssid, "WPAPSK1": key, "own_ip_addr": LAN,
            "AuthMode": "WPA2PSKWPA3PSK", "EncrypType": "AES", "RekeyMethod": "TIME",
            "PMFMFPC": "1", "PMFMFPR": "0", "PMFSHA256": "0",
        }
        for field, value in options.items():
            dat, count = re.subn(rf"^{field}=.*$", f"{field}={value}", dat, flags=re.M)
            if count != 1:
                raise ValueError(f"{path} 中 {field} 数量异常")
        files[path] = dat
    files[WIFI_SCRIPT] = wifi
    return files


def verify(image, prefix):
    offset = int(subprocess.check_output(["fdtget", "-t", "u", image, "/images/rootfs-1", "data-position"]))

    def read(path):
        return subprocess.check_output(["unsquashfs", "-cat", "-o", str(offset), image, path])

    # 仅读取本次构建格式的公开初始密码，禁止把其他镜像中的密钥写到发布页。
    keys = re.findall(rf"^WPAPSK1=({prefix}[0-9a-f]{{10}})$", read(DAT.format(0)).decode(), re.M)
    if len(keys) != 1:
        raise ValueError("镜像缺少本次构建的公开初始密码")
    key = keys[0]
    for path, expected in templates(key).items():
        if read(path) != expected.encode() or (Path("files") / path).read_bytes() != expected.encode():
            raise ValueError(f"镜像与本次首启模板不一致，停止发布 {path}")
    print(f"CUSTOM_ROUTER_IP={LAN}")
    print(f"Q30_SSID_2G={SSIDS[0]}")
    print(f"Q30_SSID_5G={SSIDS[1]}")
    print(f"Q30_WIFI_KEY={key}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", metavar="ITB")
    args = parser.parse_args()
    number = os.environ.get("GITHUB_RUN_NUMBER", "0")
    if not re.fullmatch(r"[0-9]{1,12}", number):
        raise ValueError("无效的编译编号")
    prefix = f"Q30-{number}-"
    if args.verify:
        verify(args.verify, prefix)
        return

    # 每次构建独立生成，重跑同一编号也更换密码。仅影响本机型的文件覆盖层。
    for path, text in templates(prefix + secrets.token_hex(5)).items():
        dest = Path("files") / path
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(text, encoding="utf-8", newline="\n")
        dest.chmod(0o755 if path in (LAN_SCRIPT, WIFI_SCRIPT) else 0o644)


if __name__ == "__main__":
    main()
