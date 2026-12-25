# Xiaoai-Speaker-LX04

小米小爱触屏音箱（LX04，固件 `2.42.118`，MT8167 / Android 8.1）在 macOS 上的改造记录、脚本与完整教程：保留原厂小爱功能，升级 WebView 138（Magisk 无系统挂载），接入 PhoneBox 无线桌面副屏，禁用 OTA 弹窗。

## 目录说明

- [LX04_技术实现与完整命令手册.md](LX04_技术实现与完整命令手册.md)：面向有技术基础的开发者，完整列出所用开源工具、底层步骤、全部命令行细节与排障/救砖方法（也可直接喂给 AI Agent 辅助执行）
- [lx04_research.md](lx04_research.md)：前期方案调研与同类项目对比
- [scripts/build_patched_boot_b.py](scripts/build_patched_boot_b.py)：离线修补 `boot_b`（Magisk v30.7 + 密钥认证 ADB + 完整性自检）
- [scripts/flash_unlock_and_boot_b.py](scripts/flash_unlock_and_boot_b.py)：单次 BROM 连接完成解锁 `seccfg`、刷写 `boot_b`、读回校验与 `--restore` 原厂回滚
- [app/lx04-dock/](app/lx04-dock/)：极简原生悬浮快捷图标（仅 12 KB）：退回小爱桌面时在角落显示可拖动的 PhoneBox 图标，点一下即重新打开 PhoneBox，进入 PhoneBox 后自动隐藏

> **说明**：`backups/`（约 3.6 GB 整机原厂分区备份）、`tools/`、`work/`、`.venv/` 已在 `.gitignore` 中排除，仅保留在本地，不上传至 Git 仓库。
