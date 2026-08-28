#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""音乐解析工具：QQ音乐 / 酷狗音乐 / 网易云音乐 加密文件解析。

标准工具接口：
  - on_embed(host)  优先调用：占据酒精块右侧区域（替换子文件夹配置 + 预览）
  - on_click(root)  兜底：独立窗口模式
解密引擎放在本工具目录的 引擎/QKKDecrypt 下（GPLv3）。
"""

import os
import pathlib
import sys
import threading
import tkinter as tk
import traceback
import json
from tkinter import filedialog, messagebox, ttk

TOOL_DIR = pathlib.Path(__file__).resolve().parent
ENGINE_DIR = TOOL_DIR / "引擎" / "QKKDecrypt" / "src"

PLATFORM_LABELS = {
    "auto": "自动检测",
    "qq": "QQ音乐",
    "kugou": "酷狗音乐",
    "netease": "网易云音乐",
}
PLATFORM_CHOICES = ("自动检测", "QQ音乐", "酷狗音乐", "网易云音乐")
QQ_SUFFIXES = (".mflac", ".mgg", ".mmp4")
KUGOU_SUFFIXES = (".kgm", ".kgma", ".kgg", ".vpr", ".kgm.flac", ".vpr.flac")
SUPPORTED_HINT = (
    "支持的格式：\n"
    "QQ音乐：.mflac / .mgg / .mmp4\n"
    "酷狗音乐：.kgm / .kgma / .kgg / .vpr\n"
    "网易云音乐：.ncm"
)


def _config_path():
    if getattr(sys, "frozen", False):
        base = pathlib.Path(os.environ.get("APPDATA", str(pathlib.Path.home()))) / "酒精块" / "工具配置"
    else:
        base = TOOL_DIR.parent / "工具配置"
    base.mkdir(parents=True, exist_ok=True)
    return base / "音乐解析.json"


def _load_config():
    try:
        data = json.loads(_config_path().read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def _save_config(data):
    try:
        _config_path().write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    except OSError:
        pass


def _default_input_dir():
    candidate = pathlib.Path.home() / "Music" / "VipSongsDownload"
    return str(candidate) if candidate.exists() else ""


def _default_output_dir():
    if getattr(sys, "frozen", False):
        base = pathlib.Path(sys.executable).resolve().parent
    else:
        base = TOOL_DIR
    return str(base / "音乐解析输出")


def _detect_platforms(inp):
    found = set()
    for dirpath, _, files in os.walk(inp):
        for name in files:
            low = name.lower()
            if any(low.endswith(s) for s in QQ_SUFFIXES):
                found.add("qq")
            if any(low.endswith(s) for s in KUGOU_SUFFIXES):
                found.add("kugou")
            if low.endswith(".ncm"):
                found.add("netease")
            if len(found) == 3:
                return found
    return found


def _platform_settings(platform, fmt):
    base = {
        "transcode_enabled": True,
        "transcode_max_workers": 2,
        "embed_cover_art": False,
        "supplement_album_metadata": False,
    }
    if platform == "qq":
        base["format_rules"] = {"mflac": fmt, "mgg": fmt, "mmp4": fmt}
    elif platform == "kugou":
        base["target_format_kgg"] = fmt
        base["target_format_kgma"] = fmt
    elif platform == "netease":
        base["target_format_ncm"] = fmt
    return base


def _run_platform_batch(platform, inp, outp, fmt, sink):
    # src 包位于 引擎/QKKDecrypt/src，导入时需要把它的父目录加入搜索路径
    engine_root = ENGINE_DIR.parent
    if str(engine_root) not in sys.path:
        sys.path.insert(0, str(engine_root))
    from src.Application.models import BatchRunConfig
    from src.Application.decrypt_service import run_batch
    from src.Infrastructure.platforms.registry import build_platform_adapter

    batch = BatchRunConfig(
        platform_id=platform,
        input_path=pathlib.Path(inp),
        output_dir=pathlib.Path(outp),
        recursive=True,
        collision_policy="suffix",
        settings=_platform_settings(platform, fmt),
        event_sink=sink,
    )
    run_batch(batch, build_platform_adapter(platform))


def _build_ui(parent, close_cb, embedded=False):
    body = ttk.Frame(parent, padding=16)
    body.pack(fill="both", expand=True)

    cfg = _load_config()
    input_var = tk.StringVar(value=cfg.get("input_dir") or _default_input_dir())
    output_var = tk.StringVar(value=cfg.get("output_dir") or _default_output_dir())
    fmt_var = tk.StringVar(value=cfg.get("format") if cfg.get("format") in ("m4a", "mp3", "flac", "wav") else "m4a")
    platform_var = tk.StringVar(
        value=cfg.get("platform") if cfg.get("platform") in PLATFORM_CHOICES else "自动检测"
    )
    status_var = tk.StringVar(value="就绪")
    totals = {"success": 0, "skipped": 0, "failed": 0}

    def browse_input():
        chosen = filedialog.askdirectory(title="选择音乐文件目录", initialdir=input_var.get() or str(pathlib.Path.home()))
        if chosen:
            input_var.set(chosen)

    def browse_output():
        chosen = filedialog.askdirectory(title="选择输出目录", initialdir=output_var.get())
        if chosen:
            output_var.set(chosen)

    ttk.Label(body, text="音乐文件目录（可混合存放各平台加密歌曲）").grid(row=0, column=0, columnspan=3, sticky="w")
    ttk.Entry(body, textvariable=input_var, width=52).grid(row=1, column=0, columnspan=2, sticky="ew", pady=(4, 8))
    ttk.Button(body, text="浏览…", command=browse_input).grid(row=1, column=2, sticky="e", padx=(8, 0), pady=(4, 8))

    ttk.Label(body, text="输出目录（解析后的歌曲）").grid(row=2, column=0, columnspan=3, sticky="w")
    ttk.Entry(body, textvariable=output_var, width=52).grid(row=3, column=0, columnspan=2, sticky="ew", pady=(4, 8))
    ttk.Button(body, text="浏览…", command=browse_output).grid(row=3, column=2, sticky="e", padx=(8, 0), pady=(4, 8))

    ttk.Label(body, text="音乐平台").grid(row=4, column=0, sticky="w")
    ttk.Combobox(body, textvariable=platform_var, values=PLATFORM_CHOICES, state="readonly", width=12).grid(
        row=4, column=1, sticky="w", pady=(4, 8)
    )
    ttk.Label(body, text="输出格式").grid(row=4, column=2, sticky="e")
    ttk.Combobox(body, textvariable=fmt_var, values=("m4a", "mp3", "flac", "wav"), state="readonly", width=8).grid(
        row=4, column=3, sticky="e", pady=(4, 8)
    )

    ttk.Label(
        body,
        text="提示：QQ音乐需保持登录并运行；酷狗/网易云离线解析（.kgg 需酷狗客户端的 KGMusicV3.db）",
    ).grid(row=5, column=0, columnspan=4, sticky="w")
    bar = ttk.Progressbar(body, mode="indeterminate")
    bar.grid(row=6, column=0, columnspan=4, sticky="ew", pady=(10, 4))
    ttk.Label(body, textvariable=status_var).grid(row=7, column=0, columnspan=4, sticky="w")

    buttons = ttk.Frame(body)
    buttons.grid(row=8, column=0, columnspan=4, sticky="e", pady=(12, 0))
    close_btn = ttk.Button(
        buttons,
        text="返回重命名" if embedded else "关闭",
        command=close_cb,
    )
    start_btn = ttk.Button(buttons, text="开始解析", command=lambda: start())
    start_btn.pack(side="right")
    close_btn.pack(side="right", padx=(0, 8))

    def set_running(running):
        start_btn.state(["disabled"] if running else ["!disabled"])
        close_btn.state(["disabled"] if running else ["!disabled"])

    def on_event(name, payload):
        def update():
            if name == "file_started":
                idx = payload.get("index", 0)
                total = payload.get("total", 0)
                name_only = pathlib.Path(str(payload.get("input_path", ""))).name
                status_var.set(f"正在解析 {idx}/{total}：{name_only}")
            elif name == "batch_transcode_started":
                status_var.set("解析完成，正在转码…")
            elif name == "batch_transcode_progress":
                status_var.set(f"转码中：{payload.get('current', payload.get('index', ''))}/{payload.get('total', '')}")
            elif name == "batch_finished":
                status_var.set("处理完成")
        try:
            parent.winfo_toplevel().after(0, update)
        except tk.TclError:
            pass

    def sink(name, payload):
        if name == "batch_finished":
            totals["success"] += payload.get("success_count", 0)
            totals["skipped"] += payload.get("skipped_count", 0)
            totals["failed"] += payload.get("failed_count", 0)
        on_event(name, payload)

    def finish():
        bar.stop()
        set_running(False)
        messagebox.showinfo(
            "音乐解析",
            f"处理完成！\n成功 {totals['success']} 个，跳过 {totals['skipped']} 个，失败 {totals['failed']} 个。\n"
            f"输出目录：{output_var.get()}\n\n"
            "失败的歌曲请确认：\n"
            "· QQ音乐已登录并在后台运行；仍失败时请完全退出（托盘图标→退出）\n"
            "  再重新打开登录后重试\n"
            "· 酷狗 .kgg 需要安装酷狗客户端（提供 KGMusicV3.db）",
            parent=parent,
        )
        status_var.set("完成")

    def fail(err):
        bar.stop()
        set_running(False)
        status_var.set(f"出错：{err}")
        messagebox.showerror("音乐解析", f"出错了：{err}\n\n请确认对应客户端已登录后重试。", parent=parent)

    def start():
        inp = input_var.get().strip().strip('"')
        outp = output_var.get().strip().strip('"')
        fmt = fmt_var.get().strip()
        platform = {
            "自动检测": "auto",
            "QQ音乐": "qq",
            "酷狗音乐": "kugou",
            "网易云音乐": "netease",
        }.get(platform_var.get(), "auto")
        if not inp:
            messagebox.showwarning("音乐解析", "请先选择音乐文件目录。", parent=parent)
            return
        if not os.path.isdir(inp):
            messagebox.showwarning("音乐解析", "目录不存在，请重新选择。", parent=parent)
            return
        if not outp:
            messagebox.showwarning("音乐解析", "请先选择输出目录。", parent=parent)
            return
        platforms = [platform] if platform != "auto" else sorted(_detect_platforms(inp))
        if not platforms:
            messagebox.showwarning("音乐解析", f"目录里没有找到支持的加密音乐文件。\n\n{SUPPORTED_HINT}", parent=parent)
            return
        _save_config({
            "input_dir": inp,
            "output_dir": outp,
            "format": fmt,
            "platform": platform_var.get(),
        })
        os.makedirs(outp, exist_ok=True)
        totals.update(success=0, skipped=0, failed=0)
        set_running(True)
        status_var.set("准备中…（" + "、".join(PLATFORM_LABELS[p] for p in platforms) + "）")
        bar.start(12)

        def worker():
            try:
                for p in platforms:
                    _run_platform_batch(p, inp, outp, fmt, sink)
            except Exception as exc:
                traceback.print_exc()
                parent.winfo_toplevel().after(0, lambda: fail(str(exc)))
            else:
                parent.winfo_toplevel().after(0, finish)

        threading.Thread(target=worker, daemon=True).start()


def on_click(root):
    """独立窗口模式（兼容旧壳程序）。"""
    win = tk.Toplevel(root)
    win.title("音乐解析")
    win.transient(root)
    win.resizable(False, False)
    _build_ui(win, win.destroy, embedded=False)
    win.update_idletasks()
    win.grab_set()


def on_embed(host):
    """嵌入模式：把右侧「子文件夹配置 + 预览」整个换成音乐解析界面。"""
    frame = host.embed()
    _build_ui(frame, host.restore, embedded=True)
