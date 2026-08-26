#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""酒精块（模块化壳）: 原版批量重命名 + 工具抽屉

启动时扫描「工具」目录，把每个小工具注册成左侧工具区的一个按钮。
工具 = 一个文件夹（tool.json + tool.py），放进去即可用，无需重新打包。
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
import imghdr  # noqa: F401
import importlib.util
import io  # noqa: F401
import json  # noqa: F401
import logging  # noqa: F401
import lzma  # noqa: F401
import marshal
import math  # noqa: F401
import mimetypes  # noqa: F401
import os
import pathlib
import re  # noqa: F401
import shutil  # noqa: F401
import struct  # noqa: F401
import subprocess  # noqa: F401
import sys
import tempfile  # noqa: F401
import threading  # noqa: F401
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


def _exe_dir():
    if getattr(sys, "frozen", False):
        return pathlib.Path(sys.executable).resolve().parent
    return pathlib.Path(__file__).resolve().parent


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


def _tool_dirs():
    """工具查找顺序：外部目录优先，内置目录兜底。"""
    dirs = []
    external = _exe_dir() / "工具"
    dirs.append(("外部", external))
    bundled = _resource("内置工具")
    if bundled and os.path.isdir(bundled):
        dirs.append(("内置", pathlib.Path(bundled)))
    return dirs


def _scan_tools():
    """返回 [{id, name, desc, entry, source}]，外部工具覆盖同名内置工具。"""
    found = {}
    for source, base in _tool_dirs():
        if not base.is_dir():
            continue
        for folder in sorted(base.iterdir()):
            if not folder.is_dir():
                continue
            manifest = folder / "tool.json"
            if not manifest.is_file():
                continue
            try:
                meta = json.loads(manifest.read_text(encoding="utf-8"))
                name = str(meta.get("name") or folder.name)
                desc = str(meta.get("desc") or "")
                command = str(meta.get("command") or "")
                if command:
                    command_path = folder / command
                    if not command_path.is_file():
                        continue
                    found[name] = {
                        "id": name,
                        "name": name,
                        "desc": desc,
                        "command": str(command_path),
                        "source": source,
                    }
                else:
                    entry = str(meta.get("entry") or "tool.py")
                    entry_path = folder / entry
                    if not entry_path.is_file():
                        continue
                    found[name] = {
                        "id": name,
                        "name": name,
                        "desc": desc,
                        "entry": str(entry_path),
                        "source": source,
                    }
            except (OSError, ValueError):
                continue
    return list(found.values())


def _style_from(ref):
    kw = {}
    for key in (
        "bg", "fg", "activebackground", "activeforeground", "relief",
        "font", "bd", "highlightthickness", "cursor", "padx", "pady",
    ):
        try:
            kw[key] = ref.cget(key)
        except tk.TclError:
            pass
    return kw


def _find_label(root, text):
    for child in root.winfo_children():
        try:
            if str(child.cget("text")) == text:
                return child
        except tk.TclError:
            pass
        result = _find_label(child, text)
        if result is not None:
            return result
    return None


def _find_right_area(root):
    """定位右侧面板（子文件夹配置 + 预览所在的容器）。

    返回 (right_panel, inner_paned, pack_info)：
      right_panel  - 右侧外层 Frame
      inner_paned  - 里面装着两个卡片的 PanedWindow
    """
    label = _find_label(root, "子文件夹配置")
    if label is None:
        return None
    inner = label.master.master   # 卡片 -> Frame
    paned = inner.master          # PanedWindow
    right_panel = paned.master    # 右侧外层 Frame
    try:
        pack_info = paned.pack_info()
    except tk.TclError:
        pack_info = None
    return right_panel, paned, pack_info


class ToolHost:
    """给工具用的宿主对象：可嵌入右侧区域，也可开独立窗口。"""

    def __init__(self, app):
        self.app = app
        self._area = None
        self._right_panel = None
        self._inner_paned = None
        self._pack_info = None

    def embed(self):
        """隐藏右侧两个面板，返回一块可放工具界面的 Frame。"""
        if self._area is not None:
            return self._area
        found = _find_right_area(self.app.root)
        if found is None:
            raise RuntimeError("找不到可替换的右侧面板")
        right_panel, inner_paned, pack_info = found
        self._right_panel = right_panel
        self._inner_paned = inner_paned
        self._pack_info = pack_info
        inner_paned.pack_forget()
        self._area = tk.Frame(right_panel, bg="#FFFFFF")
        self._area.pack(fill="both", expand=True)
        return self._area

    def restore(self):
        """恢复右侧原本的面板。"""
        if self._area is None:
            return
        self._area.destroy()
        self._area = None
        if self._inner_paned is not None:
            if self._pack_info:
                self._inner_paned.pack(**self._pack_info)
            else:
                self._inner_paned.pack(fill="both", expand=True)
            self._inner_paned = None


def _ensure_tools_section(app):
    """在「命名规则」卡片下方新建一个「工具」区域，只创建一次。"""
    existing = getattr(app, "_tools_section", None)
    if existing is not None:
        return existing

    root = app.root
    name_label = _find_label(root, "命名规则")
    if name_label is None:
        return None
    card = name_label.master
    left_panel = card.master

    card_bg = str(card.cget("bg"))
    title_kw = {
        "font": name_label.cget("font"),
        "fg": name_label.cget("fg"),
        "bg": name_label.cget("bg"),
    }

    section = tk.Frame(left_panel, bg=card_bg)
    section.pack(fill="x", side="top")
    title = tk.Label(section, text="工具", **title_kw)
    title.pack(anchor="w", padx=14, pady=(12, 8))
    row = tk.Frame(section, bg=card_bg)
    row.pack(fill="x", padx=10, pady=(0, 12))

    app._tools_section = (section, row)
    app._tool_buttons = set()
    return app._tools_section


def _render_tool_row(row):
    """用 grid 把工具按钮按当前宽度自动换行排列，避免按钮被挤没。"""
    try:
        buttons = [c for c in row.winfo_children() if isinstance(c, tk.Button)]
        if not buttons:
            return
        width = row.winfo_width()
        if width <= 1:
            width = row.winfo_reqwidth()
        grid_row = 0
        col = 0
        used = 0
        for btn in buttons:
            item_width = btn.winfo_reqwidth() + 8
            if col > 0 and used + item_width > width:
                col = 0
                grid_row += 1
                used = 0
            btn.grid(row=grid_row, column=col, padx=4, pady=3, sticky="w")
            col += 1
            used += item_width
    except tk.TclError:
        pass


def _bind_row_resize(row):
    def on_configure(_event):
        if getattr(row, "_relayout_after", None):
            try:
                row.after_cancel(row._relayout_after)
            except Exception:
                pass
        row._relayout_after = row.after(80, lambda: _render_tool_row(row))

    row.bind("<Configure>", on_configure)


def _add_tool_buttons(app):
    _log = os.path.join(os.environ.get("TEMP", "."), "酒精块_增强版.log")
    try:
        section = _ensure_tools_section(app)
        if section is None:
            return
        _, row = section

        # 以「日志…」按钮为样式基准
        tools_row = _find_tools_frame(app.root)
        ref = None
        if tools_row is not None:
            for c in tools_row.winfo_children():
                try:
                    if str(c.cget("text")) == "日志…":
                        ref = c
                        break
                except tk.TclError:
                    pass
        kw = _style_from(ref) if ref is not None else {}
        kw.setdefault("padx", 8)
        kw.setdefault("pady", 3)

        added = app._tool_buttons
        for tool in _scan_tools():
            if tool["id"] in added:
                continue
            added.add(tool["id"])
            btn = tk.Button(
                row, text=tool["name"],
                command=lambda t=tool: _launch_tool(app, t),
                **kw,
            )

        if "工具管理…" not in added:
            added.add("工具管理…")
            mgr = tk.Button(row, text="工具管理…", command=lambda: _open_tool_manager(app), **kw)
        _bind_row_resize(row)
        _render_tool_row(row)
    except Exception:
        try:
            with open(_log, "a", encoding="utf-8") as f:
                f.write("tool buttons error: " + traceback.format_exc())
        except Exception:
            pass


def _launch_tool(app, tool):
    try:
        if tool.get("command"):
            exe = tool["command"]
            if not os.path.isfile(exe):
                raise RuntimeError(f"找不到程序：{exe}")
            subprocess.Popen([exe], cwd=os.path.dirname(exe))
            return
        spec = importlib.util.spec_from_file_location(f"alcohol_tool_{tool['id']}", tool["entry"])
        if spec is None or spec.loader is None:
            raise RuntimeError("无法加载工具模块")
        module = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = module
        spec.loader.exec_module(module)
        on_embed = getattr(module, "on_embed", None)
        if on_embed is not None:
            on_embed(ToolHost(app))
            return
        on_click = getattr(module, "on_click", None)
        if on_click is None:
            raise RuntimeError("工具缺少 on_click(root) 入口函数")
        on_click(app.root)
    except Exception as exc:
        traceback.print_exc()
        try:
            log = open(os.path.join(os.environ.get("TEMP", "."), "酒精块_工具错误.log"), "a", encoding="utf-8")
            log.write(f"[{tool['name']}]\n{traceback.format_exc()}\n")
            log.close()
        except Exception:
            pass
        messagebox.showerror(
            "工具错误",
            f"工具「{tool['name']}」启动失败：\n{exc}\n\n详情见日志：酒精块_工具错误.log",
        )


def _open_tool_manager(app):
    win = tk.Toplevel(app.root)
    win.title("工具管理")
    win.transient(app.root)
    win.resizable(False, False)

    body = ttk.Frame(win, padding=14)
    body.pack(fill="both", expand=True)
    ttk.Label(body, text="已安装工具（放一个文件夹到「工具」目录即可新增）").grid(row=0, column=0, sticky="w")

    tree = ttk.Treeview(body, columns=("desc", "source"), show="tree", height=8)
    tree.heading("#0", text="工具")
    tree.heading("desc", text="说明")
    tree.heading("source", text="来源")
    tree.column("desc", width=300)
    tree.column("source", width=60)
    tree.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(6, 8))

    for tool in _scan_tools():
        tree.insert("", "end", text=tool["name"], values=(tool["desc"], tool["source"]))

    def open_folder():
        folder = _exe_dir() / "工具"
        folder.mkdir(parents=True, exist_ok=True)
        try:
            os.startfile(str(folder))  # type: ignore[attr-defined]
        except AttributeError:
            subprocess.Popen(["explorer", str(folder)])

    def refresh():
        section = getattr(app, "_tools_section", None)
        if section is not None:
            for child in section[1].wininfo_children():
                child.destroy()
            app._tool_buttons = set()
        _add_tool_buttons(app)
        if section is not None:
            _render_tool_row(section[1])
        for item in tree.get_children():
            tree.delete(item)
        for tool in _scan_tools():
            tree.insert("", "end", text=tool["name"], values=(tool["desc"], tool["source"]))

    ttk.Button(body, text="打开工具文件夹", command=open_folder).grid(row=2, column=0, sticky="w")
    ttk.Button(body, text="刷新", command=refresh).grid(row=2, column=1, sticky="e", padx=(8, 0))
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
                root.after(400, lambda: _add_tool_buttons(self))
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
