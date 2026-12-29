#!/bin/bash
# Runner 侧：按 AutoUpdate 文件名规则准备固件，并生成 zzz_api
set -euo pipefail

prepare() {
  local target_dir="${TARGET_DIR:?缺少 TARGET_DIR}"
  local profile="${PROFILE:?缺少 PROFILE}"
  local ts="${AUTOUPDATE_TS:?缺少 AUTOUPDATE_TS}"
  local edition="${LUCI_EDITION:?缺少 LUCI_EDITION}"
  local board="${TARGET_BOARD:?缺少 TARGET_BOARD}"
  local dist="${GITHUB_WORKSPACE}/autoupdate-dist"
  rm -rf "$dist"
  mkdir -p "$dist"

  local src
  src="$(find "$target_dir" -type f \( -name '*sysupgrade.bin' -o -name '*sysupgrade.itb' \) ! -name '*factory*' | head -n 1)"
  if [ -z "$src" ]; then
    echo "❌ 未找到 sysupgrade.bin/.itb: $target_dir"
    find "$target_dir" -type f | head -n 50
    exit 1
  fi

  local hash
  hash="$(md5sum "$src" | cut -c1-3)$(sha256sum "$src" | cut -c1-3)"
  local suffix=".${src##*.}"

  local name="${edition}-Immortalwrt-${profile}-${ts}-sysupgrade-${hash}${suffix}"
  cp -f "$src" "$dist/$name"
  echo "UPDATE_TAG=Update-${board}-${profile}" >> "$GITHUB_ENV"
  echo "AUTOUPDATE_FILE=$name" >> "$GITHUB_ENV"
  echo "✅ AutoUpdate 固件: $name"
  ls -lh "$dist"
}

index_api() {
  local repo="${GITHUB_REPOSITORY:?缺少 GITHUB_REPOSITORY}"
  local tag="${UPDATE_TAG:?缺少 UPDATE_TAG}"
  local dist="${GITHUB_WORKSPACE}/autoupdate-dist"
  local verified_file="${1:-}"
  mkdir -p "$dist"
  curl -fsSL -H "Authorization: Bearer ${GITHUB_TOKEN}" -H "Accept: application/vnd.github+json" \
    "https://api.github.com/repos/${repo}/releases/tags/${tag}" > "$dist/zzz_api"
  if [[ -n "$verified_file" ]]; then
    python3 - "$dist/zzz_api" "$verified_file" <<'PY'
import json, sys
path, expected = sys.argv[1:]
with open(path, encoding="utf-8") as stream:
    data = json.load(stream)
matches = [asset for asset in data.get("assets", [])
           if asset.get("name") == expected and asset.get("state") == "uploaded"]
if len(matches) != 1:
    raise SystemExit(f"Release API 中未找到且仅未上传完成的新固件: {expected}")
data["assets"] = [asset for asset in data["assets"]
                  if (not asset.get("name", "").endswith(".itb") or asset["name"] == expected)
                  and asset.get("name") != "zzz_api"]
with open(path, "w", encoding="utf-8") as stream:
    json.dump(data, stream, ensure_ascii=False, separators=(",", ":"))
PY
  elif ! grep -q '"assets"' "$dist/zzz_api"; then
    echo "❌ 获取 Release JSON 失败"
    cat "$dist/zzz_api"
    exit 1
  fi
  gh release upload "$tag" "$dist/zzz_api" --clobber
  if [[ -n "$verified_file" ]]; then
    local verify_dir="$dist/verify-index"
    mkdir -p "$verify_dir"
    gh release download "$tag" --pattern zzz_api --dir "$verify_dir"
    python3 - "$verify_dir/zzz_api" "$verified_file" <<'PY'
import json, sys
with open(sys.argv[1], encoding="utf-8") as stream:
    data = json.load(stream)
assets = data.get("assets", [])
firmware = [asset for asset in assets if asset.get("name", "").endswith(".itb")]
if len(firmware) != 1 or firmware[0].get("name") != sys.argv[2] or firmware[0].get("state") != "uploaded":
    raise SystemExit(f"已发布的 zzz_api 未唯一列出新固件: {sys.argv[2]}")
PY
    rm -rf "$verify_dir"
    echo "✅ 已发布并核验 zzz_api -> $tag，仅将 $verified_file 列为可用固件"
  else
    echo "✅ 已上传 zzz_api -> $tag"
  fi
}

case "${1:-}" in
  prepare) prepare ;;
  index) index_api ;;
  index-q30) index_api "${AUTOUPDATE_FILE:?缺少 AUTOUPDATE_FILE}" ;;
  *) echo "用法: $0 prepare|index|index-q30"; exit 1 ;;
esac
