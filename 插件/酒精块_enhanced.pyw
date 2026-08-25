#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""酒精块（增强版）: 原版全部功能 + 全平台音乐解密

原理：把原版主程序字节码原样加载执行，仅在界面上追加一个
“音乐解析”按钮，点击后弹出多平台解密对话框。
解密引擎来自 QKKDecrypt（GPLv3，仅本地处理合法下载的音乐文件）。
支持平台：
  - QQ音乐   .mflac / .mgg / .mmp4
  - 酷狗音乐 .kgm / .kgma / .kgg / .vpr
  - 网易云   .ncm
"""

import calendar as _calendar  # noqa: F401  确保打包时包含
import __future__  # noqa: F401
import base64  # noqa: F401
import concurrent.futures  # noqa: F401
import copy  # noqa: F401
import ctypes  # noqa: F401
import ctypes.wintypes  # noqa: F401
import dataclasses  # noqa: F401
import datetime  # noqa: F401
import functools  # noqa: F401
import hashlib  # noqa: F401
import json  # noqa: F401
import logging  # noqa: F401
import lzma  # noqa: F401
import marshal
import math  # noqa: F401
import os
import pathlib
import re  # noqa: F401
import shutil  # noqa: F401
import struct  # noqa: F401
import subprocess  # noqa: F401
import sys
import tempfile  # noqa: F401
import threading
import time  # noqa: F401
import tkinter as tk  # noqa: F401
import traceback
import types
import typing  # noqa: F401
import urllib.error  # noqa: F401
import urllib.request  # noqa: F401
from pathlib import Path
from tkinter import filedialog, messagebox, ttk  # noqa: F401

if sys.stdout is None:
    sys.stdout = open(os.devnull, "w", encoding="utf-8")
if sys.stderr is None:
    sys.stderr = open(os.devnull, "w", encoding="utf-8")


def _resource(name):
    base = getattr(sys, "_MEIPASS", None)
    if base:
        return os.path.join(base, name)
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), name)


def _load_pyc(name):
    data = open(_resource(name), "rb").read()
    return marshal.loads(data[16:])


def _find_tools_frame(root):
    target = []

    def walk(w):
        if target:
            return
        texts = []
        for c in w.winfo_children():
            try:
                texts.append(str(c.cget("text")))
            except tk.TclError:
                texts.append("")
        if "日志…" in texts and "格式…" in texts and "管理组合…" in texts:
            target.append(w)
            return
        for c in w.winfo_children():
            walk(c)

    walk(root)
    return target[0] if target else None


def _add_qq_button(app):
    root = app.root
    _log = os.path.join(os.environ.get("TEMP", "."), "酒精块_增强版.log")
    try:
        frame = _find_tools_frame(root)
        if frame is None:
            return
        ref = None
        for c in frame.winfo_children():
            try:
                if str(c.cget("text")) == "日志…":
                    ref = c
                    break
            except tk.TclError:
                pass
        if ref is None:
            return
        kw = {}
        for key in (
            "bg", "fg", "activebackground", "activeforeground", "relief",
            "font", "bd", "highlightthickness", "cursor", "padx", "pady",
        ):
            try:
                kw[key] = ref.cget(key)
            except tk.TclError:
                pass
        btn = tk.Button(frame, text="音乐解析", command=lambda: _open_music_parser(app), **kw)
        try:
            info = ref.pack_info()
            btn.pack(**info)
        except tk.TclError:
            info = ref.grid_info()
            btn.grid(**info)
    except Exception:
        try:
            with open(_log, "a", encoding="utf-8") as f:
                f.write("QQ button error: " + traceback.format_exc())
        except Exception:
            pass


def _default_input_dir():
    candidate = pathlib.Path.home() / "Music" / "VipSongsDownload"
    return str(candidate) if candidate.exists() else ""


def _default_output_dir():
    if getattr(sys, "frozen", False):
        base = pathlib.Path(sys.executable).resolve().parent
    else:
        base = pathlib.Path(__file__).resolve().parent
    return str(base / "音乐解析输出")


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
    """Run one platform batch in-process using the bundled QKKDecrypt engine."""
    qkk_dir = os.path.join(_resource(""), "qkk")
    if qkk_dir not in sys.path:
        sys.path.insert(0, qkk_dir)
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
    adapter = build_platform_adapter(platform)
    run_batch(batch, adapter)


def _open_music_parser(app):
    root = app.root
    win = tk.Toplevel(root)
    win.title("音乐解析")
    win.transient(root)
    win.resizable(False, False)

    body = ttk.Frame(win, padding=16)
    body.pack(fill="both", expand=True)

    input_var = tk.StringVar(value=_default_input_dir())
    output_var = tk.StringVar(value=_default_output_dir())
    fmt_var = tk.StringVar(value="m4a")
    platform_var = tk.StringVar(value="自动检测")
    status_var = tk.StringVar(value="就绪")
    totals = {"success": 0, "skipped": 0, "failed": 0}

    def browse_input():
        chosen = filedialog.askdirectory(title="选择音乐文件目录", initialdir=input_var.get() or str(Path.home()))
        if chosen:
            input_var.set(chosen)

    def browse_output():
        chosen = filedialog.askdirectory(title="选择输出目录", initialdir=output_var.get())
        if chosen:
            output_var.set(chosen)

    ttk.Label(body, text="音乐文件目录（可混合存放各平台加密歌曲）").grid(row=0, column=0, columnspan=3, sticky="w")
    ttk.Entry(body, textvariable=input_var, width=48).grid(row=1, column=0, columnspan=2, sticky="ew", pady=(4, 8))
    ttk.Button(body, text="浏览…", command=browse_input).grid(row=1, column=2, sticky="e", padx=(8, 0), pady=(4, 8))

    ttk.Label(body, text="输出目录（解密后的歌曲）").grid(row=2, column=0, columnspan=3, sticky="w")
    ttk.Entry(body, textvariable=output_var, width=48).grid(row=3, column=0, columnspan=2, sticky="ew", pady=(4, 8))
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
    close_btn = ttk.Button(buttons, text="关闭", command=win.destroy)
    start_btn = ttk.Button(buttons, text="开始解密", command=lambda: start())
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
                status_var.set(f"正在解密 {idx}/{total}：{name_only}")
            elif name == "batch_transcode_started":
                status_var.set("解密完成，正在转码…")
            elif name == "batch_transcode_progress":
                status_var.set(f"转码中：{payload.get('current', payload.get('index', ''))}/{payload.get('total', '')}")
            elif name == "batch_finished":
                status_var.set("处理完成")
        try:
            root.after(0, update)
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
            "· QQ音乐已登录并在后台运行\n"
            "· 酷狗 .kgg 需要安装酷狗客户端（提供 KGMusicV3.db）",
            parent=win,
        )
        status_var.set("完成")

    def fail(err):
        bar.stop()
        set_running(False)
        messagebox.showerror(
            "音乐解析",
            f"出错了：{err}\n\n请确认对应客户端已登录后重试。",
            parent=win,
        )
        status_var.set("出错")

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
            messagebox.showwarning("音乐解析", "请先选择音乐文件目录。", parent=win)
            return
        if not os.path.isdir(inp):
            messagebox.showwarning("音乐解析", "目录不存在，请重新选择。", parent=win)
            return
        if not outp:
            messagebox.showwarning("音乐解析", "请先选择输出目录。", parent=win)
            return
        platforms = [platform] if platform != "auto" else sorted(_detect_platforms(inp))
        if not platforms:
            messagebox.showwarning("音乐解析", f"目录里没有找到支持的加密音乐文件。\n\n{SUPPORTED_HINT}", parent=win)
            return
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
                root.after(0, lambda: fail(str(exc)))
            else:
                root.after(0, finish)

        threading.Thread(target=worker, daemon=True).start()

    win.update_idletasks()
    win.grab_set()


def main():
    try:
        rt_mod = types.ModuleType("rename_tool")
        rt_mod.__file__ = "rename_tool.py"
        exec(_load_pyc("rename_tool.pyc"), rt_mod.__dict__)
        sys.modules["rename_tool"] = rt_mod

        mod = types.ModuleType("酒精块")
        mod.__file__ = "酒精块.py"
        exec(_load_pyc("酒精块.pyc"), mod.__dict__)

        orig_init = mod.App.__init__

        def patched_init(self, root):
            orig_init(self, root)
            try:
                root.after(400, lambda: _add_qq_button(self))
            except Exception:
                pass

        mod.App.__init__ = patched_init
        mod.main()
    except Exception:
        try:
            log = open(os.path.join(os.path.dirname(sys.executable), "酒精块错误.log"), "w", encoding="utf-8")
            log.write(traceback.format_exc())
            log.close()
        except Exception:
            pass
        raise


if __name__ == "__main__":
    main()
