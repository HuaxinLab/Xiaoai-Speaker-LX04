# 小米小爱触屏音箱（LX04）macOS 刷机与 PhoneBox 无线桌面副屏完整教程

> **实机验证环境**：中国版小爱触屏音箱 LX04（MT8167 / ARMv7 / Android 8.1 / 原厂固件 `2.42.118`）+ Apple Silicon Mac（macOS 15）。
> **核心特点**：
> - **全程 macOS 完成**，不需要 Windows，不需要网盘闭源“官改包”，所有工具均来自 GitHub 开源项目；
> - **100% 保留原厂小爱同学**（语音唤醒、天气、闹钟、米家控制全部保留，不清除用户数据）；
> - **不破坏 `/system` 分区**：通过 Magisk 系统外挂载升级 **Chromium WebView 138**，且使用 LineageOS 官方预编译的 `com.android.webview`，**不需要反编译改包名重签名**；
> - **全自动无线体验**：开机自动启动 PhoneBox 无线连接电脑副屏、禁用系统升级弹窗、开启带密钥认证的无线 ADB；
> - **可完整还原**：刷写前先做全 27 分区备份，写入带读回校验和自动回滚。

> ⚠️ **风险提示**：刷机涉及底层分区写入，存在变砖风险。请务必严格按顺序操作，**第 2 步整机备份未完成前，不要执行任何写入命令**。另外，备份文件夹中的 `nvram.bin`、`proinfo.bin`、`persist.bin` 包含设备唯一标识与凭证，**分享教程时切勿上传自己的分区备份**。

---

## 目录

1. [准备工作与工具清单](#1-准备工作与工具清单)
2. [步骤一：配置 Mac 刷机环境（mtkclient + macOS 补丁）](#2-步骤一配置-mac-刷机环境mtkclient--macos-补丁)
3. [步骤二：进入 BROM 模式并备份全部 27 个分区](#3-步骤二进入-brom-模式并备份全部-27-个分区)
4. [步骤三：确认当前启动槽（A/B）并离线修补 boot 镜像](#4-步骤三确认当前启动槽ab并离线修补-boot-镜像)
5. [步骤四：解锁 Bootloader 并刷入修补后的 boot](#5-步骤四解锁-bootloader-并刷入修补后的-boot)
6. [步骤五：验证 Root ADB 并补齐 Magisk 运行环境](#6-步骤五验证-root-adb-并补齐-magisk-运行环境)
7. [步骤六：无系统修改升级 WebView 138（免反编译）](#7-步骤六无系统修改升级-webview-138免反编译)
8. [步骤七：安装 PhoneBox、开机自启、禁用 OTA 弹窗与无线配对](#8-步骤七安装-phonebox开机自启禁用-ota-弹窗与无线配对)
9. [实机踩坑与排障手册](#9-实机踩坑与排障手册)
10. [恢复原厂与救砖方法](#10-恢复原厂与救砖方法)

---

## 1. 准备工作与工具清单

### 硬件准备
- **小米小爱触屏音箱 LX04**：在音箱屏幕「设置 → 关于」确认固件版本（实测为 `2.42.118`；如提示升级 `2.42.206` 请**不要升级**）。
- **一根支持数据传输的 Micro-USB 数据线**（⚠️ 音箱原装电源线只能供电不能传数据，不能用来刷机）。
- **Apple Silicon Mac**（Intel Mac 路径需将 `/opt/homebrew` 替换为 `/usr/local`，并选用 `x86_64` 版 `magiskboot`）。
- 至少 **5 GB** 可用磁盘空间（存放整机备份与工具）。

### 本教程用到的开源项目与官方资源
| 工具 / 资源 | 来源 | 用途 |
| --- | --- | --- |
| `mtkclient` | https://github.com/bkerler/mtkclient （固定提交 `7cb40e7`） | MTK BROM/DA 分区备份、解锁与刷写 |
| `xiaoai-deepseek-lx04` | https://github.com/Goldloli/xiaoai-deepseek-lx04 | 提供 macOS 版 `mtkclient` USB 补丁及启动修补参考 |
| `Magisk v30.7` | https://github.com/topjohnwu/Magisk/releases/tag/v30.7 | 提供 root、模块挂载与 `boot_patch.sh` |
| `magiskboot` (macOS) | https://github.com/LeaflightStudio/magiskboot_build/releases | 在 Mac 上离线解包/重打包 `boot.img` |
| LineageOS WebView 138 | https://github.com/LineageOS/android_external_chromium-webview_prebuilt_arm | 32 位（`armeabi-v7a`）原生 `com.android.webview` 138.0.7204.63 |
| `PhoneBox` | https://github.com/ersinkoc/phonebox/releases | 桌面副屏客户端 APK + Mac/Win/Linux 服务端（⚠️ 仅从 GitHub Releases 下载） |

### 安装基础依赖（如尚未安装）
```bash
# 安装 Homebrew（如未安装可参考 https://brew.sh）
brew install libusb python@3.11 android-platform-tools gh

# 登录 GitHub CLI（可选，用于下载 Release 资产避免 API 限流）
gh auth login
```

---

## 2. 步骤一：配置 Mac 刷机环境（mtkclient + macOS 补丁）

创建一个工作目录（下文以 `~/lx04-mod` 为例）：

```bash
mkdir -p ~/lx04-mod/tools ~/lx04-mod/backups ~/lx04-mod/work ~/lx04-mod/scripts
cd ~/lx04-mod

# 1. 创建独立 Python 虚拟环境
python3.11 -m venv .venv

# 2. 克隆 mtkclient 并切到已验证的提交
git clone https://github.com/bkerler/mtkclient.git tools/mtkclient
git clone https://github.com/Goldloli/xiaoai-deepseek-lx04.git tools/xiaoai-deepseek-lx04

cd tools/mtkclient
git checkout 7cb40e727727dfe3faa065eefb29b16ed29bbdf1

# 3. 应用 macOS USB 兼容补丁（修复 libusb 路径与 CDC 控制接口 0 占用问题）
git apply ../xiaoai-deepseek-lx04/docs/mtkclient-macos.patch

# 4. 安装 CLI 依赖（注意：不要安装 mfusepy，否则未装 macFUSE 时会报 OSError）
cd ~/lx04-mod
.venv/bin/pip install pyusb pycryptodome pycryptodomex colorama pyserial dissect.extfs

# 5. 验证 mtk.py 可以正常运行
cd tools/mtkclient
../../.venv/bin/python3 mtk.py --help | head -20
```

> 预期输出：`MTK Flash/Exploit Client V2.1.4` 帮助信息（顶部显示 `fuse library not installed` 属于正常提示）。

---

## 3. 步骤二：进入 BROM 模式并备份全部 27 个分区

### 3.1 只读测试：读取分区表（确认线材与连接）

> **关键技巧**：MTK 设备的 BROM 模式只等待 1–2 秒握手，如果电脑端没在等，音箱会直接正常开机。因此**必须先运行电脑端命令，再按住按键插线**。

1. 在 Mac 终端运行：
   ```bash
   cd ~/lx04-mod/tools/mtkclient
   ../../.venv/bin/python3 mtk.py --noreconnect printgpt
   ```
   终端会停在 `Waiting for PreLoader VCOM, please reconnect mobile/iot device to brom mode`。

2. 操作音箱：
   - 先**拔掉电源/数据线**，让音箱彻底断电；
   - **按住音箱顶部「音量 +」键不松手**，把 Micro-USB 数据线连上 Mac；
   - 保持按住 **3–5 秒**，屏幕保持黑屏即可松手。

3. 预期输出：终端会识别到 `CPU: MT8167/MT8516/MT8362()`，自动加载 DA，并打印出全部 **27 个 GPT 分区**（包含 `proinfo`、`nvram`、`seccfg`、`boot_a`、`boot_b`、`para`、`system_a`、`system_b`、`userdata` 等）。

### 3.2 一次性备份全部 27 个分区（必须执行！）

每次运行新 `mtk.py` 命令都需要重新进入一次 BROM 模式。用 `rl` 命令可以一次性备完所有分区（约 3.5 GB，耗时约 15–20 分钟，速度约 3.8 MB/s）：

```bash
mkdir -p ~/lx04-mod/backups/stock/partitions
cd ~/lx04-mod/tools/mtkclient
../../.venv/bin/python3 mtk.py --noreconnect rl ../../backups/stock/partitions
```

看到等待提示后，**拔掉音箱数据线 → 按住「音量 +」不松手 → 重新插上（3–5 秒黑屏后松手）**。

等待出现 `DaHandler - All Dumped partitions success.` 后，生成 SHA-256 校验清单：

```bash
cd ~/lx04-mod/backups/stock/partitions
shasum -a 256 *.bin > ../SHA256SUMS.txt
ls -lh
```

确认目录内共有 27 个分区 `.bin` 文件 + `gpt.bin` + `gpt_backup.bin`（且 `gpt.bin` 与 `gpt_backup.bin` 哈希一致），总大小约 `3.5–3.6 GB`。此时可以先拔掉数据线。

---

## 4. 步骤三：确认当前启动槽（A/B）并离线修补 boot 镜像

LX04 采用 Android A/B 双槽架构，**必须先确认当前活动槽是 A 还是 B**，只修补活动槽，留另一槽作为原厂回退。

### 4.1 查看当前活动槽

```bash
cd ~/lx04-mod
.venv/bin/python3 -c "
import struct
para = open('backups/stock/partitions/para.bin', 'rb').read()
meta = para[0x800:0x820]
print('magic:', hex(struct.unpack_from('<I', meta, 0)[0]))
for i, slot in enumerate(('a', 'b')):
    v = meta[5+i]
    print(f'slot_{slot}: priority={v&7}, retry={(v>>3)&7}, successful={bool(v&64)}, normal={bool(v&128)}')
"
```

输出示例：
```text
magic: 0x19191100
slot_a: priority=6, retry=3, successful=True, normal=True
slot_b: priority=7, retry=3, successful=True, normal=True
```
`priority` 更大的就是当前活动槽（本例为 **B 槽**；如果你的机器是 A 槽优先，后续脚本中将 `boot_b` / `0x5DC0000` / `system_b` 改为 `boot_a` / `0x4DC0000` / `system_a` 即可）。

### 4.2 生成本机 ADB 密钥对

```bash
# 如 ~/.android/adbkey.pub 已存在可跳过 keygen
mkdir -p ~/.android
[ -f ~/.android/adbkey ] || adb keygen ~/.android/adbkey
cp ~/.android/adbkey.pub ~/lx04-mod/work/adbkey.pub
chmod 600 ~/lx04-mod/work/adbkey.pub
```

### 4.3 下载 Magisk v30.7 与 macOS 版 magiskboot

```bash
mkdir -p ~/lx04-mod/tools/magisk/host
cd ~/lx04-mod/tools/magisk

# 1. 下载官方 Magisk v30.7 APK 并校验 SHA-256
curl -fSL -o Magisk-v30.7.apk https://github.com/topjohnwu/Magisk/releases/download/v30.7/Magisk-v30.7.apk
shasum -a 256 Magisk-v30.7.apk
# 期望值：e0d32d2123532860f97123d927b1bb86c4e08e6fd8a48bfc6b5bee0afae9ebd5

# 2. 下载 macOS ARM64 独立版 magiskboot（Intel Mac 请选 x86_64 版）
gh release download last-ci -R LeaflightStudio/magiskboot_build \
  -p "*macos-14-arm64-standalone.zip" -D . --clobber

# 3. 解压主机端所需组件到 tools/magisk/host
unzip -o -j *macos-14-arm64-standalone.zip -d host
unzip -o -j Magisk-v30.7.apk \
  lib/armeabi-v7a/libmagiskinit.so \
  lib/armeabi-v7a/libmagisk.so \
  lib/armeabi-v7a/libinit-ld.so \
  assets/stub.apk assets/boot_patch.sh assets/util_functions.sh \
  -d host
mv host/libmagiskinit.so host/magiskinit
mv host/libmagisk.so host/magisk
mv host/libinit-ld.so host/init-ld
chmod +x host/magiskboot
```

### 4.4 离线修补 `boot_b.bin`（集成 Magisk + 密钥认证 ADB）

这一步的原理（参考 `xiaoai-deepseek-lx04` V6 方案）：
- 保持 `KEEPVERITY=true`、`KEEPFORCEENCRYPT=true`、`LEGACYSAR=true`，**不破坏 dm-verity 和数据加密，不清空用户数据**；
- 从 `system_b.bin` 读取原厂 `/adb_keys`，追加你 Mac 的 `adbkey.pub`，通过 Magisk 域一次性服务 bind-mount 到 `/adb_keys`（保持 `ro.adb.secure=1` 密钥认证开启）；
- 开机后自动启用 USB ADB，并通过 `bcdDevice=0x0601` 标记挂载成功。

本仓库已提供完整脚本 [scripts/build_patched_boot_b.py](scripts/build_patched_boot_b.py)（如果从零搭建，可将脚本中 `BACKUPS` 路径指向你的 `backups/stock/partitions`）。运行：

```bash
cd ~/lx04-mod
.venv/bin/python3 scripts/build_patched_boot_b.py
```

看到 `SUCCESS: { ..., "size": 16777216, "checks_passed": true }` 即表示离线修补与解包自检全部通过，产物为 `work/boot_b-magisk-adb.img`。

---

## 5. 步骤四：解锁 Bootloader 并刷入修补后的 boot

使用本仓库的 [scripts/flash_unlock_and_boot_b.py](scripts/flash_unlock_and_boot_b.py) 在**一次 BROM 连接**里完成：
1. 校验在线 `boot_a`、`boot_b`、`seccfg` 与本地备份一致；
2. 用芯片硬件密码外设计算 `seccfg` 解锁状态（`1 → 3`）并做反向加密一致性验证；
3. 写入 `seccfg`（仅前 512 字节）并读回校验；
4. 写入 `boot_b`（16 MiB）并读回校验；
5. 若任意写入或校验失败，自动回滚写回原厂 `boot_b` 和 `seccfg`；
6. 自动请求正常重启开机。

执行命令：

```bash
cd ~/lx04-mod
.venv/bin/python3 scripts/flash_unlock_and_boot_b.py
```

出现 `Waiting for LX04 in BROM mode` 后，**音箱断电 → 按住「音量 +」不松手 → 插上数据线（3–5 秒黑屏后松手）**。

约 10–15 秒后输出：
```text
SUCCESS: seccfg unlocked & patched boot_b written and readback-verified! Booting device...
```

> 如果音箱刷完没有自动亮屏开机，直接**拔掉数据线再重新插上（这次不要按任何按键）**即可正常开机。开机时可能闪过 `Orange State` 提示，属于解锁后的正常现象。

---

## 6. 步骤五：验证 Root ADB 并补齐 Magisk 运行环境

等待音箱完全开机进入时钟界面（约 40–60 秒），**保持数据线连接**，在 Mac 终端验证：

```bash
adb kill-server && adb start-server
adb devices -l
adb shell 'id; su -c id; getprop ro.mi.sw_ver; dumpsys webviewupdate | head -12'
```

预期结果：
- `adb devices -l` 显示 `<序列号> device ... model:LX04`；
- `id` 和 `su -c id` 均为 `uid=0(root)`；
- `Current WebView package` 为原厂的 `(com.android.webview, 61.0.3163.98)`。

此时可以喊一声「小爱同学」确认原厂语音和米家控制完全正常。

### 补齐 `/data/adb/magisk` 运行组件（⚠️ 关键步骤！）

刷入修补后的 `boot` 后，`/data/adb/magisk` 目录默认是空的，**如果不补齐组件，Magisk 模块（如后面的 WebView 138）不会被挂载**（日志会报 `Magisk environment incomplete, abort`）。

```bash
mkdir -p ~/lx04-mod/tools/magisk/device
cd ~/lx04-mod/tools/magisk

unzip -o -j Magisk-v30.7.apk \
  lib/armeabi-v7a/libbusybox.so \
  lib/armeabi-v7a/libmagisk.so \
  lib/armeabi-v7a/libmagiskboot.so \
  lib/armeabi-v7a/libmagiskinit.so \
  lib/armeabi-v7a/libmagiskpolicy.so \
  lib/armeabi-v7a/libinit-ld.so \
  assets/util_functions.sh assets/boot_patch.sh assets/addon.d.sh assets/stub.apk \
  -d device

cd device
for f in lib*.so; do mv "$f" "${f#lib}"; done
for f in *.so; do mv "$f" "${f%.so}"; done

adb push . /data/adb/magisk/
adb shell '
  chown -R 0:0 /data/adb/magisk
  chmod 0755 /data/adb/magisk /data/adb/magisk/busybox /data/adb/magisk/magisk \
             /data/adb/magisk/magiskboot /data/adb/magisk/magiskinit \
             /data/adb/magisk/magiskpolicy /data/adb/magisk/init-ld /data/adb/magisk/*.sh
  chmod 0644 /data/adb/magisk/stub.apk
'
```

---

## 7. 步骤六：无系统修改升级 WebView 138（免反编译）

### 为什么选 138 版？
- PhoneBox 面板缩放至少需要 WebView 105+，原厂 61 版无法正常渲染；
- **Chromium 138 是最后一个支持 Android 8.1（API 27）的版本**（139 起最低要求 Android 10）；
- LX04 原厂 `framework-res.apk` 的 `config_webview_packages.xml` 允许 `com.android.webview` 且**不校验签名**；
- **LineageOS 官方预编译仓库**（`android_external_chromium-webview_prebuilt_arm`）的 32 位 `webview.apk` 原生包名就是 `com.android.webview`，直接拿来用即可，**省去了反编译改包名、改 `resources.arsc` 和重签名的麻烦**！

### 7.1 下载 LineageOS WebView 138.0.7204.63（ARM 32 位）

```bash
mkdir -p ~/lx04-mod/tools/webview
cd ~/lx04-mod/tools/webview

# 通过 LineageOS 官方 Git LFS 接口获取下载链接（提交 b2639126d0，版本 138.0.7204.63）
URL=$(curl -sS -X POST \
  -H "Accept: application/vnd.git-lfs+json" \
  -H "Content-Type: application/vnd.git-lfs+json" \
  -d '{"operation":"download","transfers":["basic"],"objects":[{"oid":"b7268786318f404bdad53eaaec889619ff30100b935541a9e393e32efed3cf11","size":90257078}]}' \
  https://review.lineageos.org/LineageOS/android_external_chromium-webview_prebuilt_arm.git/info/lfs/objects/batch \
  | ~/lx04-mod/.venv/bin/python3 -c "import sys, json; print(json.load(sys.stdin)['objects'][0]['actions']['download']['href'])")

curl -fSL -o lineage-webview-138.apk "$URL"
shasum -a 256 lineage-webview-138.apk
# 期望值：b7268786318f404bdad53eaaec889619ff30100b935541a9e393e32efed3cf11
```

### 7.2 安装为 Magisk 模块并重启验证

```bash
adb shell 'mkdir -p /data/adb/modules/lx04-webview/system/app/webview'
adb push ~/lx04-mod/tools/webview/lineage-webview-138.apk \
  /data/adb/modules/lx04-webview/system/app/webview/webview.apk

adb shell '
cat <<EOF > /data/adb/modules/lx04-webview/module.prop
id=lx04-webview
name=LX04 System WebView 138
version=138.0.7204.63
versionCode=720406300
author=local
description=Systemless LineageOS Chromium WebView 138 (armeabi-v7a) for LX04
EOF
chown -R 0:0 /data/adb/modules/lx04-webview
chmod 0755 /data/adb/modules/lx04-webview \
           /data/adb/modules/lx04-webview/system \
           /data/adb/modules/lx04-webview/system/app \
           /data/adb/modules/lx04-webview/system/app/webview
chmod 0644 /data/adb/modules/lx04-webview/module.prop \
           /data/adb/modules/lx04-webview/system/app/webview/webview.apk
chcon -R u:object_r:system_file:s0 /data/adb/modules/lx04-webview/system
rm -rf /data/dalvik-cache/arm/system@app@webview* /data/system/package_cache/*
'

adb reboot
```

等待 50 秒重启完成后验证：

```bash
adb shell 'dumpsys webviewupdate | head -15'
```

看到以下输出即升级成功：
```text
Current WebView package (name, version): (com.android.webview, 138.0.7204.63)
```

---

## 8. 步骤七：安装 PhoneBox、开机自启、禁用 OTA 弹窗与无线配对

### 8.1 安装音箱端 APK 与 Mac 端应用

```bash
mkdir -p ~/lx04-mod/tools/phonebox
cd ~/lx04-mod/tools/phonebox

# 从官方 GitHub Releases 下载最新版（以 v0.13.0 为例，请务必核对 SHA256SUMS）
gh release download v0.13.0 -R ersinkoc/phonebox \
  -p "PhoneBox-0.13.0.apk" \
  -p "PhoneBox-0.13.0-osx-arm64.dmg" \
  -p "SHA256SUMS-0.13.0.txt" \
  -D . --clobber

shasum -a 256 PhoneBox-0.13.0.apk PhoneBox-0.13.0-osx-arm64.dmg
grep -E "PhoneBox-0.13.0\.(apk|osx-arm64\.dmg)|PhoneBox-0.13.0-osx-arm64\.dmg" SHA256SUMS-0.13.0.txt

# 1. 安装客户端到音箱
adb install -r PhoneBox-0.13.0.apk

# 2. 安装 Mac 服务端到 /Applications 并启动
hdiutil attach PhoneBox-0.13.0-osx-arm64.dmg -nobrowse -mountpoint /tmp/phonebox_dmg
rm -rf /Applications/PhoneBox.app
cp -R /tmp/phonebox_dmg/PhoneBox.app /Applications/PhoneBox.app
hdiutil detach /tmp/phonebox_dmg
xattr -dr com.apple.quarantine /Applications/PhoneBox.app
open /Applications/PhoneBox.app
```

### 8.2 USB 首次信任并自动同步 Wi-Fi 凭据（无需扫码！）

1. 音箱上首次启动 PhoneBox 时如弹出权限确认，点「允许 / 继续」；
2. 在 Mac 浏览器打开 http://127.0.0.1:8765/（或点击菜单栏 PhoneBox 图标）；
3. 在 **Settings › General › Phone connection** 中，给识别到的 LX04 点 **Trust（信任）**，音箱屏幕会立刻点亮显示副屏；
4. 开启无线连接：进入 **Settings › General › Wi-Fi & Tailscale**，打开 **Let the phone connect without the USB cable** → 点 **Save** → 点顶部 **Restart to apply**；
5. 因为音箱正连着 USB，PhoneBox 会自动把 Mac 的局域网 IP、端口（`8766`）和配对 Token 写入音箱（可检查 `/data/data/net.oxog.phonebox.deskpanel/shared_prefs/pairing.xml` 确认已生成）。

### 8.3 禁用 2.42.206 系统升级弹窗 + 配置开机自启与无线 ADB

```bash
# 1. 禁用小米 OTA 升级组件（可随时用 pm enable 恢复）
adb shell 'pm disable com.xiaomi.mico.romupdate'

# 2. 写入开机自启脚本（开机自动拉起 PhoneBox + 开启带密钥认证的 5555 无线 ADB）
adb shell 'cat << "EOF" > /data/adb/service.d/lx04-startup.sh
#!/system/bin/sh
i=0
while [ "$i" -lt 90 ]; do
    [ "$(getprop sys.boot_completed)" = "1" ] && break
    sleep 1
    i=$((i + 1))
done
sleep 8

# 开启无线 ADB（仍受 ro.adb.secure=1 密钥认证保护，仅本机可连）
# 若更希望保留 USB ADB 随时即插即用，可注释掉下面三行
setprop service.adb.tcp.port 5555
stop adbd
start adbd

# 启动悬浮 PhoneBox 图标 & 自动启动 PhoneBox 副屏
am start-foreground-service -n com.huaxinlab.lx04dock/.OverlayService >/dev/null 2>&1
am start -n net.oxog.phonebox.deskpanel/.MainActivity >/dev/null 2>&1
EOF
chmod 0755 /data/adb/service.d/lx04-startup.sh
chown 0:0 /data/adb/service.d/lx04-startup.sh'
```

### 8.4 （推荐）安装桌面悬浮快捷图标，划掉 PhoneBox 后一键重新打开

因为小爱原生桌面没有第三方 App 列表，不小心划掉 PhoneBox 后无法直接点开。本仓库自带极简悬浮图标工具 [app/lx04-dock/](app/lx04-dock/)（仅 12 KB，原生无依赖）：打开 PhoneBox 时自动隐藏，退回小爱桌面/时钟时自动在角落显示可拖动的 PhoneBox 图标，点一下即可重新打开。

```bash
# 编译 APK（需要本机已安装 JDK 与 Android SDK）
bash app/lx04-dock/build.sh

# 安装并授予悬浮窗与前后台检测权限
adb install -r work/lx04-dock.apk
adb shell '
  appops set com.huaxinlab.lx04dock SYSTEM_ALERT_WINDOW allow
  appops set com.huaxinlab.lx04dock GET_USAGE_STATS allow
  am start-foreground-service -n com.huaxinlab.lx04dock/.OverlayService
'
```

### 8.5 Mac 防火墙放行并改回原装电源

1. 打开 Mac **系统设置 → 网络 → 防火墙 → 选项**，将 `/Applications/PhoneBox.app` 设为 **「允许传入连接」**，然后重启一次 `PhoneBox.app`；
2. 拔掉 USB 数据线，把音箱插回原来的电源适配器；
3. 等待约 50 秒开机完成，音箱会自动打开 PhoneBox 并通过 Wi-Fi 连上 Mac；
4. 以后随时在 http://127.0.0.1:8765/ 拖拽自定义小组件、模板和多页面，也可以在 Mac 上直接通过 `adb connect <音箱IP>:5555` 无线维护音箱。

---

## 9. 实机踩坑与排障手册

以下是实机操作中真实遇到并验证解决的问题，分享或自查时非常实用：

| 现象 | 原因 | 解决方法 |
| --- | --- | --- |
| 按住「音量 +」插线，音箱直接亮屏开机了 | ① 线材只能充电不能传数据；② 没有先启动 `mtk.py` 等待握手（BROM 只停留 1–2 秒） | 先用 `system_profiler SPUSBDataType` 确认能看到 `LX04`；**先在 Mac 运行 `mtk.py` 等待，再断电按住「音量 +」插线** |
| 运行 `mtk.py` 报错 `OSError: Unable to find libfuse` | 虚拟环境装了 `mfusepy` 但系统没装 macFUSE | 执行 `.venv/bin/pip uninstall -y mfusepy`，`mtkclient` 会自动跳过 FUSE |
| `adb devices` 显示 `unauthorized` | 本机 `adb` 守护进程是在生成 `~/.android/adbkey` 之前启动的 | 执行 `adb kill-server && adb start-server` |
| 放了 WebView 138 的 Magisk 模块，重启后还是 61 版 | `/data/adb/magisk` 目录为空，日志报 `Magisk environment incomplete, abort` | 按第 6 步从官方 `Magisk-v30.7.apk` 提取 ARMv7 运行组件补齐到 `/data/adb/magisk/` 并重启 |
| PhoneBox 插回原装电源后显示「电脑未连接」 | ① 开机后停在小爱桌面没启动 PhoneBox；② Mac 防火墙拦截了自签名的 `PhoneBox.app` 入站 `8766` 端口 | 加上 `lx04-startup.sh` 开机自启；在 Mac 防火墙允许 `PhoneBox.app` 传入连接并重启应用；可用手机浏览器访问 `https://<Mac局域网IP>:8766/` 验证（弹证书提示即说明端口畅通） |
| 手机能连 Mac 的 `8766`，但同局域网的音箱 `ping` 不通、连不上 | **小米全屋路由（如 BE3600Pro）开启了 Wi-Fi 7 `MLO 设置`**，导致同一子路由下 5G（Mac）与 2.4G（音箱）终端之间二层转发丢包 | 在米家 App → 路由器 → **Wi-Fi 高级设置** 中关闭 **「MLO 设置」**（无需取消双频合一，Wi-Fi 6 速率不受影响）；若使用 WPA2/WPA3 混合加密也可改为强加密（WPA2）测试 |
| 开启 `service.adb.tcp.port 5555` 后 USB ADB 不识别 | Android 8.1 的 `adbd` 切到 TCP 5555 后会停用 USB 通道 | 无线模式直接用 `adb connect <音箱IP>:5555`；若偏好 USB 模式，删掉 `lx04-startup.sh` 里设置 `5555` 的三行即可 |

---

## 10. 恢复原厂与救砖方法

- **仅停用 WebView 138 或开机脚本**（有 ADB 时）：
  ```bash
  adb shell 'rm -rf /data/adb/modules/lx04-webview /data/adb/service.d/lx04-startup.sh'
  adb shell 'pm enable com.xiaomi.mico.romupdate'
  adb reboot
  ```
- **彻底还原原厂 `boot_b` 和 `seccfg`（包括无法开机时的救砖）**：
  ```bash
  cd ~/lx04-mod
  .venv/bin/python3 scripts/flash_unlock_and_boot_b.py --restore
  ```
  按住「音量 +」插上数据线进入 BROM，脚本会自动把备份的 `boot_b.bin` 和 `seccfg.bin` 写回并校验，音箱立刻恢复到刷机前的原厂锁定状态。
