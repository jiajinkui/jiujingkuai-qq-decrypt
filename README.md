# 酒精块 · 模块化工具

酒精块是一个「批量重命名 + 工具抽屉」桌面应用：主程序负责启动和注册按钮，
每个小工具是一个独立文件夹，**放进去即可用，无需重新打包**。

## 已内置工具

### 音乐解析

- 解密主流音乐平台 PC 客户端下载的加密音频：
  - **QQ音乐**：`.mgg` / `.mflac` / `.mmp4`（QMCv2 / musicex 格式）
  - **酷狗音乐**：`.kgm` / `.kgma` / `.kgg` / `.vpr`
  - **网易云音乐**：`.ncm`
- 支持「自动检测」：各平台加密文件放同一目录，自动识别并批量处理
- 输出 `m4a` / `mp3` / `flac` / `wav`（默认 m4a 320kbps）
- 在酒精块左侧工具区点击 **「音乐解析」**，选择目录、平台、格式即可

各平台解密方式：

- **QQ音乐**：读取文件尾部 `musicex` 标记解析歌曲 ID；密钥优先用文件内嵌
  `ekey` 或本地缓存，否则从运行中且已登录的 QQ音乐进程读取登录态，向官方
  接口换取 `ekey`，再做 QMCv2 本地解密
- **酷狗音乐**：文件级离线解密（`.kgg` 需要酷狗客户端的 `KGMusicV3.db`）
- **网易云音乐**：文件级离线解密（`.ncm`）

> 仅用于处理你本人合法下载、有权限使用的本地音乐文件。

## 目录结构

```
jiujingkuai-qq-decrypt/
├── 壳/
│   └── 酒精块_enhanced.pyw    # 壳程序：加载原版 + 扫描工具 + 注册按钮
├── 工具/
│   └── 音乐解析/               # 音乐解析工具（自带解密引擎）
│       ├── tool.json
│       ├── tool.py
│       └── 引擎/QKKDecrypt/   # 解密引擎源码（第三方，GPLv3）
├── 工具模板/                   # 新工具模板（复制即可）
├── 模块化开发.md               # 如何加一个小工具
├── 构建.md                     # 如何打包成独立 exe
├── LICENSE                    # GPLv3
└── README.md
```

## 快速开始

### 加一个新工具

1. 复制 `工具模板/` 为 `工具/你的工具/`
2. 修改 `tool.json` 的名称和 `tool.py` 的内容
3. 打开酒精块点「工具管理… → 刷新」（或重启），按钮即出现

详见 [模块化开发.md](模块化开发.md)。

### 打包成独立 exe

```powershell
pyinstaller --noconfirm --onefile --windowed --name 酒精块 `
  --icon 酒精块.ico `
  --hidden-import ncmdump `
  --hidden-import mutagen `
  --hidden-import PIL `
  --hidden-import Crypto `
  --hidden-import rich `
  --add-data "酒精块.pyc;." `
  --add-data "rename_tool.pyc;." `
  --add-data "工具\音乐解析;内置工具\音乐解析" `
  壳\酒精块_enhanced.pyw
```

详见 [构建.md](构建.md)。

## 运行前提

- Windows 10/11
- QQ音乐解密需要 QQ音乐客户端保持**登录状态**并在后台运行（换取密钥）
- 酷狗 `.kgg` 需要安装酷狗客户端（提供 `KGMusicV3.db`）
- 网易云 `.ncm` 离线解密，无需客户端
- ffmpeg（转码用，放在 exe 旁 `assets\` 目录）

## 许可证

本项目整体按 **GPLv3** 发布（因内置 QKKDecrypt 引擎为 GPLv3）。
