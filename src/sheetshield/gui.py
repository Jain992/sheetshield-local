"""Small local desktop interface. No web server or networking."""
from __future__ import annotations
import json
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from .core import scan, sanitize, ShieldError

def main() -> None:
    root = tk.Tk()
    root.title("CellCurtain Local | PRIVATE REVIEW ONLY")
    root.geometry("780x600")
    root.minsize(640, 500)
    frame = ttk.Frame(root, padding=22)
    frame.pack(fill="both", expand=True)
    ttk.Label(frame, text="CellCurtain Local", font=("TkDefaultFont", 22, "bold")).pack(anchor="w")
    ttk.Label(frame, text="Experimental local data-minimization. Every output requires private review.").pack(anchor="w", pady=(4, 14))
    selected = tk.StringVar()
    row = ttk.Frame(frame)
    row.pack(fill="x")
    ttk.Entry(row, textvariable=selected, state="readonly").pack(side="left", expand=True, fill="x", padx=(0, 8))
    def pick():
        value = filedialog.askopenfilename(filetypes=[("Spreadsheets", "*.xlsx *.csv")])
        if value:
            selected.set(value)
            output.delete("1.0", tk.END)
    ttk.Button(row, text="Choose file", command=pick).pack(side="right")
    ttk.Label(frame, text="Extra column headers to mask (comma-separated):").pack(anchor="w", pady=(14,4))
    extra = ttk.Entry(frame)
    extra.pack(fill="x")
    output = tk.Text(frame, height=15, wrap="word")
    def show(action):
        path = selected.get()
        if not path:
            messagebox.showinfo("Choose a file", "Select a CSV or XLSX file first.")
            return
        cols = [c.strip() for c in extra.get().split(",") if c.strip()]
        try:
            if action == "scan":
                report = scan(path, extra_columns=cols)
            else:
                source = Path(path)
                target = filedialog.asksaveasfilename(initialdir=str(source.parent), initialfile="CellCurtain-private-review" + source.suffix,
                                                     defaultextension=source.suffix, filetypes=[("Spreadsheet", "*" + source.suffix)])
                if not target:
                    return
                report = sanitize(path, target, extra_columns=cols)
            output.delete("1.0", tk.END)
            output.insert(tk.END, json.dumps(report, indent=2))
            if action != "scan":
                messagebox.showinfo("Copy created", "The original is unchanged. PRIVATE REVIEW ONLY: sensitive data may remain. Inspect every output locally before any authorized sharing.")
        except (ShieldError, OSError):
            messagebox.showerror("File refused", "Check the input format and limits. Choose a new writable output path.")
    controls = ttk.Frame(frame)
    controls.pack(fill="x", pady=14)
    ttk.Button(controls, text="1. Scan file", command=lambda: show("scan")).pack(side="left", padx=(0, 10))
    ttk.Button(controls, text="2. Create masked copy", command=lambda: show("mask")).pack(side="left")
    ttk.Label(frame, text="Counts only • no upload • no anonymity guarantee • manual review required", foreground="#215c45").pack(anchor="w")
    output.pack(fill="both", expand=True, pady=(5, 0))
    output.insert("1.0", "Choose a spreadsheet and scan it. This tool cannot identify every sensitive value. It is not a compliance guarantee or professional advice.")
    root.mainloop()

if __name__ == "__main__":
    main()
