#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""酒精块（增强版）: 原版全部功能 + QQ音乐解密

原理：把原版主程序字节码原样加载执行，仅在界面上追加一个
“QQ音乐解密”按钮，点击后弹出内置解密对话框。
解密引擎来自 QKKDecrypt（GPLv3，仅本地处理合法下载的音乐文件）。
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
        btn = tk.Button(frame, text="QQ音乐解密", command=lambda: _open_qq_decrypt(app), **kw)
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
    return str(base / "QQ音乐解密输出")


def _run_qq_batch(inp, outp, fmt, sink):
    """Run the QKKDecrypt QQ batch in-process. Returns summary dict."""
    qkk_dir = os.path.join(_resource(""), "qkk")
    if qkk_dir not in sys.path:
        sys.path.insert(0, qkk_dir)
    from src.Application.models import BatchRunConfig
    from src.Application.decrypt_service import run_batch
    from src.Infrastructure.platforms.registry import build_platform_adapter

    settings = {
        "format_rules": {"mflac": fmt, "mgg": fmt, "mmp4": fmt},
        "transcode_enabled": True,
        "transcode_max_workers": 2,
        "embed_cover_art": False,
        "supplement_album_metadata": False,
    }
    batch = BatchRunConfig(
        platform_id="qq",
        input_path=pathlib.Path(inp),
        output_dir=pathlib.Path(outp),
        recursive=True,
        collision_policy="suffix",
        settings=settings,
        event_sink=sink,
    )
    adapter = build_platform_adapter("qq")
    run_batch(batch, adapter)


def _open_qq_decrypt(app):
    root = app.root
    win = tk.Toplevel(root)
    win.title("QQ音乐解密")
    win.transient(root)
    win.resizable(False, False)

    body = ttk.Frame(win, padding=16)
    body.pack(fill="both", expand=True)

    input_var = tk.StringVar(value=_default_input_dir())
    output_var = tk.StringVar(value=_default_output_dir())
    fmt_var = tk.StringVar(value="m4a")
    status_var = tk.StringVar(value="就绪")
    summary = {}

    def browse_input():
        chosen = filedialog.askdirectory(title="选择加密歌曲目录", initialdir=input_var.get() or str(Path.home()))
        if chosen:
            input_var.set(chosen)

    def browse_output():
        chosen = filedialog.askdirectory(title="选择输出目录", initialdir=output_var.get())
        if chosen:
            output_var.set(chosen)

    ttk.Label(body, text="加密歌曲目录（QQ音乐下载的 .mgg/.mflac/.mmp4）").grid(row=0, column=0, columnspan=3, sticky="w")
    ttk.Entry(body, textvariable=input_var, width=48).grid(row=1, column=0, columnspan=2, sticky="ew", pady=(4, 8))
    ttk.Button(body, text="浏览…", command=browse_input).grid(row=1, column=2, sticky="e", padx=(8, 0), pady=(4, 8))

    ttk.Label(body, text="输出目录（解密后的歌曲）").grid(row=2, column=0, columnspan=3, sticky="w")
    ttk.Entry(body, textvariable=output_var, width=48).grid(row=3, column=0, columnspan=2, sticky="ew", pady=(4, 8))
    ttk.Button(body, text="浏览…", command=browse_output).grid(row=3, column=2, sticky="e", padx=(8, 0), pady=(4, 8))

    ttk.Label(body, text="输出格式").grid(row=4, column=0, sticky="w")
    ttk.Combobox(body, textvariable=fmt_var, values=("m4a", "mp3", "flac", "wav"), state="readonly", width=12).grid(
        row=4, column=1, sticky="w", pady=(4, 8)
    )

    ttk.Label(body, text="提示：需要保持 QQ音乐 登录并在后台运行（用于获取解密密钥）").grid(
        row=5, column=0, columnspan=3, sticky="w"
    )
    bar = ttk.Progressbar(body, mode="indeterminate")
    bar.grid(row=6, column=0, columnspan=3, sticky="ew", pady=(10, 4))
    ttk.Label(body, textvariable=status_var).grid(row=7, column=0, columnspan=3, sticky="w")

    buttons = ttk.Frame(body)
    buttons.grid(row=8, column=0, columnspan=3, sticky="e", pady=(12, 0))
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
            summary.update(payload)
        on_event(name, payload)

    def finish():
        bar.stop()
        set_running(False)
        ok = summary.get("success_count", 0)
        skipped = summary.get("skipped_count", 0)
        failed = summary.get("failed_count", 0)
        messagebox.showinfo(
            "QQ音乐解密",
            f"处理完成！\n成功 {ok} 个，跳过 {skipped} 个，失败 {failed} 个。\n输出目录：{output_var.get()}",
            parent=win,
        )
        status_var.set("完成")

    def fail(err):
        bar.stop()
        set_running(False)
        messagebox.showerror(
            "QQ音乐解密",
            f"出错了：{err}\n\n请确认 QQ音乐 已登录并保持运行后重试。",
            parent=win,
        )
        status_var.set("出错")

    def start():
        inp = input_var.get().strip().strip('"')
        outp = output_var.get().strip().strip('"')
        fmt = fmt_var.get().strip()
        if not inp:
            messagebox.showwarning("QQ音乐解密", "请先选择加密歌曲目录。", parent=win)
            return
        if not os.path.isdir(inp):
            messagebox.showwarning("QQ音乐解密", "加密歌曲目录不存在，请重新选择。", parent=win)
            return
        if not outp:
            messagebox.showwarning("QQ音乐解密", "请先选择输出目录。", parent=win)
            return
        os.makedirs(outp, exist_ok=True)
        set_running(True)
        status_var.set("准备中…")
        bar.start(12)

        def worker():
            try:
                _run_qq_batch(inp, outp, fmt, sink)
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
