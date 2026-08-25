# 酒精块 · QQ音乐解密插件

给「酒精块」批量重命名工具增加 **QQ音乐解密** 功能的插件源码与插入说明。

## 功能

- 解密主流音乐平台 PC 客户端下载的加密音频：
  - **QQ音乐**：`.mgg` / `.mflac` / `.mmp4`（QMCv2 / musicex 格式）
  - **酷狗音乐**：`.kgm` / `.kgma` / `.kgg` / `.vpr`
  - **网易云音乐**：`.ncm`
- 支持「自动检测」：把各平台的加密文件放在同一个目录，自动识别并批量处理
- 解密后可输出 `m4a` / `mp3` / `flac` / `wav`（默认 m4a 320kbps）
- 在酒精块左侧工具区新增一个 **「QQ音乐解密」** 按钮，点击弹出对话框：
  - 选择音乐文件目录（默认 `C:\Users\<用户名>\Music\VipSongsDownload`）
  - 选择输出目录
  - 选择平台（自动检测 / QQ / 酷狗 / 网易云）
  - 选择输出格式
  - 显示处理进度与结果统计

## 工作原理

各平台解密方式：

- **QQ音乐**：读取文件尾部 `musicex` 标记解析歌曲 ID；密钥优先用文件内嵌 `ekey` 或本地缓存，
  否则从运行中且已登录的 QQ音乐进程读取登录态，向官方接口换取 `ekey`，再做 QMCv2 本地解密
- **酷狗音乐**：文件级离线解密（`.kgg` 需要酷狗客户端的 `KGMusicV3.db`）
- **网易云音乐**：文件级离线解密（`.ncm`）

统一用 ffmpeg 转码为所选格式。

> 仅用于解密你本人合法下载、有权限使用的本地音乐文件。

## 目录结构

```
jiujingkuai-qq-decrypt/
├── 插件/
│   └── 酒精块_enhanced.pyw    # 插件完整代码：加按钮 + 解密对话框 + 调用引擎
├── 引擎/
│   └── QKKDecrypt/            # 解密引擎（第三方，GPLv3）
│       ├── src/               # 引擎源码（QQ/酷狗/网易云解密实现）
│       ├── LICENSE
│       ├── README.md
│       └── THIRD_PARTY_LICENSES.md
├── 插入方式.md                 # 如何把插件加进酒精块（代码级说明）
├── 构建.md                     # 如何打包成独立 exe
├── LICENSE                    # GPLv3
└── README.md
```

## 快速开始

### 1. 在酒精块里加入按钮（代码方式）

把 `插件/酒精块_enhanced.pyw` 中 `_open_qq_decrypt()`、`_add_qq_button()`、`_run_qq_batch()` 三部分
移植到酒精块主程序源码中即可。详见 [插入方式.md](插入方式.md)。

### 2. 打包成独立 exe

```powershell
pyinstaller --noconfirm --onefile --windowed --name 酒精块 `
  --icon 酒精块.ico `
  --add-data "引擎\QKKDecrypt\src;qkk\src" `
  --add-data "酒精块.pyc;." `
  --add-data "rename_tool.pyc;." `
  插件\酒精块_enhanced.pyw
```

打包后把 ffmpeg 放在 exe 旁边的 `assets\` 目录（文件名以 `ffmpeg` 开头即可），
例如 `D:\酒精块\assets\ffmpeg-win-x86_64-v7.1.exe`。

更详细的说明见 [构建.md](构建.md)。

## 运行前提

- Windows 10/11
- QQ音乐解密需要 QQ音乐客户端保持**登录状态**并在后台运行（换取密钥）
- 酷狗 `.kgg` 需要安装酷狗客户端（提供 `KGMusicV3.db`）
- 网易云 `.ncm` 离线解密，无需客户端
- ffmpeg（转码用，放在 exe 旁 `assets\` 目录）

## 许可证

本项目整体按 **GPLv3** 发布（因内置 QKKDecrypt 引擎为 GPLv3）。
