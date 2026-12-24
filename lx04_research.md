# 小爱触屏音箱 LX04 改造调研报告

> 目标：**保留小爱同学原有功能**（唤醒、语音、米家控制、天气、音乐），**在此基础上增加新功能**。
> 你的设备：小米小爱触屏音箱（LX04），Wi‑Fi 4，**固件 2.42.118**（系统提示可升级到 2.42.206，**先不要升级**）。
> 你的电脑：**Mac 笔记本**，Windows 暂时用不了 → 选 Mac 能完成的路线 B（mtkclient）。

## 1. 硬件底子

| 项目 | 参数 |
| --- | --- |
| SoC | 联发科 MT8167（ARMv7，32 位） |
| 系统 | Android 8.1（API 27），小米深度定制，原厂锁死、不能装 APK |
| 内存 | 约 1 GB |
| 屏幕 | 4 英寸触屏 |
| 兄弟机型 | 海外版 Mi Smart Clock（X04G），硬件相同 |

所有改造的前提都一样：**先拿到 ADB（最好是 root）**。拿到以后，这台设备就是一块装着小爱的旧安卓平板。

---

## 2. 视频里那套怎么做的（PhoneBox 电脑副屏）

视频作者“宅趣酷玩”在评论区给的三步：

```mermaid
flowchart LR
    A["1 刷机拿到 root + adb<br/>adb connect IP:5555"] --> B["2 换 WebView<br/>（主要难点）"]
    B --> C["3 装 PhoneBox 客户端<br/>adb 传入 Wi-Fi 配对链接"]
```

1. **刷机拿到 root 和 ADB**：开启网络 ADB 后用 `adb connect <音箱IP>:5555` 连接。
2. **换 WebView（难点）**：PhoneBox 客户端靠 WebView 渲染面板，Android 8.1 自带的 WebView 太旧，渲染不了。作者的做法：
   - 下载官方 **Android System WebView 138**，必须选 **armeabi‑v7a**（32 位），别下 64 位；
   - 把包名从 `com.google.android.webview` 改成 `com.android.webview`（系统框架只认这个 provider 包名），并改 `resources.arsc` 里对应的包名，重新签名；
   - 用 root 替换 `/system` 里的系统 WebView。
3. **装 PhoneBox 客户端**：电脑端开启 Wi‑Fi 配对。音箱没有摄像头扫不了二维码，就用 adb 把配对链接直接发给 App（例如 `adb shell am start -a android.intent.action.VIEW -d "<配对链接>"`），然后在屏幕上点“对”确认校验码。

**PhoneBox 本身**（[ersinkoc/phonebox](https://github.com/ersinkoc/phonebox)，MIT 开源）：
- 电脑端 Agent 支持 Windows、macOS、Linux。安装：`curl -fsSL https://raw.githubusercontent.com/ersinkoc/phonebox/main/setup.sh | bash`
- 在 `http://127.0.0.1:8765` 拖拽排版，有 120 多个组件：CPU/GPU/内存监控、媒体控制、快捷键宏（类似 Stream Deck）、Home Assistant、天气日历，还能显示 **Claude Code / Codex / Antigravity 的额度**，并在副屏上处理权限确认。
- Android 5 以上就能跑。⚠️ README 提醒：**只从 GitHub Releases 下载**，有山寨站点分发的版本被植入了挖矿程序。

> [!NOTE]
> PhoneBox 只是一个普通 App，装上不影响小爱，两者能共存。但 PhoneBox 全屏时会占用屏幕，小爱仍能语音唤醒。

### PhoneBox 常见问题（已核对官方 README / GUIDE）

| 问题 | 答案 |
| --- | --- |
| 只支持 Windows 吗？ | **不是。** 电脑端 Agent 有 Windows（x64/ARM64）、**macOS（Apple Silicon / Intel，菜单栏 PhoneBox.app）** 和 Linux 三个版本。Mac 上 CPU、内存、磁盘、网络、进程、媒体控制、音量都能用；GPU 数据取决于 macOS 开放多少。 |
| 能“连哪台电脑就显示哪台”吗？ | **可以。** 一台设备能和多台电脑配对，在面板里切换当前连接的电脑（官方原话：*switch one phone between paired computers*）。Windows 和 Mac 可以同时配对。 |
| 电脑必须开机吗？ | 监控、宏按键、AI 额度这类数据都来自电脑上的 Agent，**电脑关机或休眠时这些数据就没有了**。面板布局也由 Agent 下发。 |
| 电脑关机时屏幕显示什么？ | 默认情况下面板保持常亮，停在最后一次收到的数据（汇率等部分组件会保留离线前的数据），同时显示断开状态。也可以设置 **Display › Power standby = “Agent 不响应就休眠”**：电脑一走，屏幕就熄灭；电脑回来，屏幕自动亮起。macOS 上还可以选“跟随电脑锁屏”。退出 PhoneBox 就回到小爱自己的时钟/桌面。 |

> [!TIP]
> 想要电脑关机时也有有用的画面：给 PhoneBox 设置 Power standby 让它熄屏，或者退回小爱原生桌面（时钟、天气）。等以后搭好 Home Assistant（可以装在 NAS 或树莓派这类常开设备上），再把面板换成 HA，就能 7×24 显示。

---

## 3. 第一步“刷机拿 root/ADB”的三条路线

| 路线 | 小爱功能 | 难度 | 电脑 | 透明度 | 适合 |
| --- | --- | --- | --- | --- | --- |
| **A. 国内“官改开发版”（SP5/SP5.5 整合包）** | ✅ 保留 | ⭐ 低 | Windows（SP Flash Tool） | ❌ 网盘闭源包，来源不明 | 想最快上手 |
| **B. 原厂固件 + mtkclient 备份 + Magisk 修补 boot** | ✅ 保留（固件没换） | ⭐⭐⭐ 中高 | **macOS 可用** / Linux | ✅ 全开源工具 | 想稳妥、可回退 |
| C. 刷成海外版 X04G / GSI | ❌ 小爱没了 | ⭐⭐⭐ | 任意 | ✅ | ❌ 不符合你的需求 |

### 路线 A：官改开发版（最省事）
1. 下载 LX04 官改 SP5.5 整合包（内含 MTK 驱动、`FlashTool.exe` 和镜像），解压到纯英文路径。
2. 运行 `Mediatek-Drivers-Install.bat` 装驱动；以管理员身份运行 `FlashTool.exe`，模式选 **“固件升级”（Firmware Upgrade）**，点“下载”。
3. 音箱断电，**按住音量+** 插上 USB 数据线，进度条开始走后松手，等到“Download OK”。
4. 开机后用小爱音箱 App 重新配网，小爱照常可用。
5. 从“英语绘本”等入口进入设置 → 关于 → 连点版本号 → 开发者选项 → USB 调试。之后可以 `adb install`，或者用 MTP 拷贝 APK 安装。
6. 需要 root：把包里的 `boot.img` 用 Magisk 修补后刷回。

### 路线 B：原厂 + Magisk（推荐 Mac 用户）
参考 [AyraHikari/xiaomi-x04g-lx04](https://github.com/AyraHikari/xiaomi-x04g-lx04) 和 [Goldloli/xiaoai-deepseek-lx04](https://github.com/Goldloli/xiaoai-deepseek-lx04) 的技术报告：
```sh
# 0. 安装 mtkclient（bkerler/mtkclient），macOS 需 brew install libusb
# 1. 整机备份（必须先做！）断电，按住音量+插线进入 BROM
python3 mtk.py rl mico_backup          # 备份全部分区
# 2. 解锁 bootloader
python3 mtk.py da seccfg unlock
# 3. 用 Magisk 修补备份出来的 boot.img，写回
python3 mtk.py w boot magisk_patched.img
python3 mtk.py reset
```
- XiaoSeek 作者的做法更保守：**不解锁 seccfg、保留 verity**，只在 ramdisk 中注入自己的 ADB 公钥，写入 B 槽。他还提供了 macOS 版 mtkclient 补丁，但脚本里写死了原机的散列，不能照搬。
- 解锁 BL 后开机会显示 Orange State 提示，属于正常现象。

> [!CAUTION]
> 无论走哪条路线，**刷写前都要用 mtkclient 做一次完整备份**（`rl` 全分区）。变砖后，这份备份是唯一的救命手段。RPMB 不在备份范围内。

---

## 4. 同类“新增功能”项目对比（都保留小爱）

| 项目 | 新增能力 | 需刷机？ | 运行位置 | 评价 |
| --- | --- | --- | --- | --- |
| **[PhoneBox](https://github.com/ersinkoc/phonebox)** | 电脑副屏、硬件监控、宏按键、AI 编程额度 | 需 ADB + 换 WebView | 音箱 App + 电脑 Agent | 视频同款，颜值高；电脑开着才有意义 |
| **[XiaoSeek LX04](https://github.com/Goldloli/xiaoai-deepseek-lx04)** | 小爱答不上来的问题转给 **DeepSeek**（含联网搜索），天气/米家/音乐仍走原生 | 需 root ADB | **音箱本机**（Go 程序），不需要 NAS | LX04 专用，原生体验最好；目前只在一台 2.42.118 上验证过 |
| [xiaogpt](https://github.com/yihong0618/xiaogpt) / [MiGPT](https://github.com/idootop/mi-gpt) | 接入 ChatGPT、DeepSeek、豆包等 | ❌ 不用刷机 | 电脑/NAS 常驻，走小米云 API | 零风险；LX04 要开 `use_command`、不支持流式；有账号风控 |
| [xiaomusic](https://github.com/hanxi/xiaomusic) | 本地/NAS 音乐点播，不受版权限制 | ❌ 不用刷机 | NAS/Docker | 适合听歌党；触屏版部分指令有兼容问题 |
| Fully Kiosk / 浏览器 + **Home Assistant 面板** | 常亮智能家居中控屏 | 需 ADB | 音箱 App | 经典玩法；同样受旧 WebView 限制，新版 HA 前端也需要换 WebView |

---

## 5. 推荐方案（按你的情况定制）

**Mac + 固件 2.42.118 → 路线 B：原厂固件 + mtkclient 备份 + root ADB → 换 WebView → PhoneBox（现在）+ XiaoSeek（可选）→ HA 面板（以后）**

> [!IMPORTANT]
> **不要升级到 2.42.206。** XiaoSeek 正好是在 **2.42.118** 上验证的，而且新固件可能修补 BROM/启动相关的漏洞，或者改动日志和音频接口。请在小爱音箱 App 里关闭自动升级。

```mermaid
flowchart TD
    S["mtkclient 整机备份"] --> R["拿到 root ADB<br/>（小爱保留）"]
    R --> W["替换 WebView 138 armeabi-v7a<br/>（一次搞定，所有网页类应用受益）"]
    W --> P["PhoneBox：电脑副屏"]
    W --> H["Fully Kiosk：HA 中控面板"]
    R --> X["XiaoSeek：小爱接 DeepSeek"]
```

理由：
1. **不换小米固件**，所以小爱、米家、OTA 账号体系都不受影响，出问题可以用备份回退。
2. 换一次 WebView，PhoneBox、HA 面板、浏览器都能用。
3. 想先零风险试试 AI：在电脑或 NAS 上跑 **xiaogpt / MiGPT**，不碰音箱。

### 注意
- 关掉小爱音箱 App 里的**自动 OTA 升级**，升级可能覆盖 boot 或修补漏洞。
- 内存只有 1 GB，别同时常驻太多 App；PhoneBox 和 HA 面板选一个常驻就好。
- 官改整合包来自网盘，**无法审计**，存在植入后门的可能，使用前自己权衡。

## 6. 下一步执行计划（Mac）

| 阶段 | 内容 | 需要 |
| --- | --- | --- |
| 0 | 关闭自动升级；准备 USB 数据线（确认能传数据） | — |
| 1 | Mac 上装 `libusb`、Python、mtkclient（加上 XiaoSeek 的 macOS 补丁），按住音量+插线进入 BROM | Homebrew |
| 2 | **整机备份**并校验 SHA‑256 / GPT | 约 4 GB 磁盘空间 |
| 3 | 用 Magisk 修补 boot，加入自己的 ADB 公钥，写入 → 拿到 root ADB；开启 `adb tcpip 5555` | Magisk APK |
| 4 | 制作并替换 WebView 138（armeabi‑v7a，改包名为 `com.android.webview`） | apktool、签名工具 |
| 5 | Mac 上装 PhoneBox Agent，在音箱上装客户端，用 adb 传入配对链接 | — |
| 6 | （可选）部署 XiaoSeek：小爱接入 DeepSeek | DeepSeek API Key、小米账号 |
| 7 | （以后）搭好 HA 后加装 HA 面板 | HA 服务器 |

> [!WARNING]
> 阶段 1–3 涉及底层写入，存在变砖风险。每次写入前，都确认备份文件完整、可读。
