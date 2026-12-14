# -*- coding: utf-8 -*-
"""一键打包当前插件为 zips/okap-manage-<version>.zip。

用法：
    python main.py

如果 Windows「受控文件夹访问」拦截了 Python 写桌面，会改用临时目录 +
PowerShell 压缩；仍失败时会打印临时路径，手动复制即可。
"""

import json
import os
import shutil
import subprocess
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def package_files():
    manifest = ROOT / "manifest.json"
    files = [manifest] + [
        p for p in sorted(ROOT.glob("*.py"))
        if p.name not in {"main.py"} and not p.name.startswith("_")
    ]
    return files


def write_zip(files, out):
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as zf:
        for path in files:
            zf.write(path, path.name)


def write_zip_via_powershell(files, out):
    paths = ",".join("'" + p.as_posix().replace("'", "''") + "'" for p in files)
    script = (
        "Compress-Archive -Path @({}) -DestinationPath '{}' -Force"
        .format(paths, out.as_posix())
    )
    result = subprocess.run(
        ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", script],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
    )
    if result.returncode != 0:
        raise RuntimeError(result.stderr or result.stdout)


def main():
    manifest = json.loads((ROOT / "manifest.json").read_text(encoding="utf-8"))
    version = str(manifest.get("version") or "0.0.0")
    out_dir = ROOT / "zips"
    out_dir.mkdir(exist_ok=True)
    out = out_dir / f"okap-manage-{version}.zip"
    files = package_files()
    try:
        write_zip(files, out)
    except PermissionError:
        print("Python 写入被拦截（受控文件夹访问），改用 PowerShell 打包…")
        write_zip_via_powershell(files, out)
    print(f"版本: {version}")
    print(f"文件: {', '.join(p.name for p in files)}")
    print(f"输出: {out} ({out.stat().st_size} bytes)")
    return out


if __name__ == "__main__":
    main()

