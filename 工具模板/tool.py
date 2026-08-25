#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""新工具模板：复制本文件夹，改名字和内容即可。"""

import tkinter as tk
from tkinter import ttk


def on_click(root):
    win = tk.Toplevel(root)
    win.title("新工具")
    win.transient(root)
    win.resizable(False, False)

    body = ttk.Frame(win, padding=16)
    body.pack(fill="both", expand=True)
    ttk.Label(body, text="在这里放你的工具界面").pack(padx=60, pady=40)
    ttk.Button(body, text="关闭", command=win.destroy).pack()

    win.update_idletasks()
    win.grab_set()
