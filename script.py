import tkinter as tk
from tkinter import ttk, filedialog, messagebox, scrolledtext
import json, os, threading, time, random, queue
import pandas as pd
import smtplib
from email.mime.text import MIMEText

ACCOUNTS_FILE = "accounts.json"
SMTP_SERVER = "smtp.gmail.com"
SMTP_PORT = 587


# ------------------------- Utils -------------------------
def load_accounts_from_disk():
    if os.path.exists(ACCOUNTS_FILE):
        try:
            with open(ACCOUNTS_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                if isinstance(data, list):
                    # normalize
                    return [
                        {"email": a.get("email", "").strip(), "password": a.get("password", "").strip()}
                        for a in data if a.get("email") and a.get("password")
                    ]
        except Exception as e:
            messagebox.showwarning("Warning", f"Could not read {ACCOUNTS_FILE}:\n{e}")
    return []


def save_accounts_to_disk(accounts):
    try:
        with open(ACCOUNTS_FILE, "w", encoding="utf-8") as f:
            json.dump(accounts, f, indent=2)
    except Exception as e:
        messagebox.showwarning("Warning", f"Could not save {ACCOUNTS_FILE}:\n{e}")


def send_email_with_account(from_email, app_password, to_email, subject, body_html):
    msg = MIMEText(body_html, "html")
    msg["From"] = from_email
    msg["To"] = to_email
    msg["Subject"] = subject

    with smtplib.SMTP(SMTP_SERVER, SMTP_PORT) as server:
        server.starttls()
        server.login(from_email, app_password)
        server.sendmail(from_email, to_email, msg.as_string())


# ------------------------- Window 1: Accounts -------------------------
class AccountWindow(tk.Toplevel):
    def __init__(self, master, on_continue):
        super().__init__(master)
        self.title("Step 1: Select Accounts")
        self.geometry("540x420")
        self.minsize(520, 380)
        self.on_continue = on_continue

        self.accounts = load_accounts_from_disk()

        # Layout
        container = ttk.Frame(self, padding=10)
        container.pack(fill="both", expand=True)

        title = ttk.Label(container, text="Email Accounts (Gmail App Passwords)", font=("Segoe UI", 12, "bold"))
        title.pack(anchor="w")

        # Add account panel
        add_frame = ttk.LabelFrame(container, text="Add Account")
        add_frame.pack(fill="x", pady=8)
        ttk.Label(add_frame, text="Email:").grid(row=0, column=0, padx=6, pady=6, sticky="e")
        ttk.Label(add_frame, text="App Password:").grid(row=1, column=0, padx=6, pady=6, sticky="e")

        self.email_entry = ttk.Entry(add_frame, width=34)
        self.pass_entry = ttk.Entry(add_frame, width=34, show="*")
        self.email_entry.grid(row=0, column=1, padx=6, pady=6, sticky="w")
        self.pass_entry.grid(row=1, column=1, padx=6, pady=6, sticky="w")

        ttk.Button(add_frame, text="Add", command=self.add_account).grid(row=0, column=2, rowspan=2, padx=8, pady=6, sticky="ns")

        # List of accounts (multi-select)
        list_frame = ttk.LabelFrame(container, text="Saved Accounts (select one or more)")
        list_frame.pack(fill="both", expand=True, pady=8)

        self.listbox = tk.Listbox(list_frame, selectmode="extended", height=8)
        self.listbox.pack(fill="both", expand=True, padx=6, pady=6)
        self.refresh_listbox()

        # Remove + Continue
        btns = ttk.Frame(container)
        btns.pack(fill="x", pady=6)
        ttk.Button(btns, text="Remove Selected", command=self.remove_selected).pack(side="left")
        ttk.Button(btns, text="Continue →", command=self.continue_next).pack(side="right")

        self.bind("<Return>", lambda e: self.continue_next())

    def refresh_listbox(self):
        self.listbox.delete(0, tk.END)
        for acc in self.accounts:
            self.listbox.insert(tk.END, acc["email"])

    def add_account(self):
        email = self.email_entry.get().strip()
        pw = self.pass_entry.get().strip()
        if not email or not pw:
            messagebox.showerror("Error", "Both email and app password are required.")
            return
        self.accounts.append({"email": email, "password": pw})
        save_accounts_to_disk(self.accounts)
        self.refresh_listbox()
        self.email_entry.delete(0, tk.END)
        self.pass_entry.delete(0, tk.END)

    def remove_selected(self):
        sel = list(self.listbox.curselection())
        if not sel:
            messagebox.showinfo("Info", "Select at least one account to remove.")
            return
        for i in reversed(sel):
            del self.accounts[i]
        save_accounts_to_disk(self.accounts)
        self.refresh_listbox()

    def continue_next(self):

        sel = list(self.listbox.curselection())
        if not sel:
            messagebox.showerror("Error", "Please select at least one account.")
            return
        chosen = [self.accounts[i] for i in sel]
        # pass to next step
        self.on_continue(chosen)
        try:
            # self.master is the App() Tk instance
            self.master.withdraw()
        except Exception:
            pass
        self.destroy()


# ------------------------- Window 3: Log -------------------------
class LogWindow(tk.Toplevel):
    def __init__(self, master, total_count):
        super().__init__(master)
        self.title("Sending…")
        self.geometry("560x320")
        self.minsize(520, 300)

        wrap = ttk.Frame(self, padding=8)
        wrap.pack(fill="both", expand=True)

        ttk.Label(wrap, text="Activity Log", font=("Segoe UI", 11, "bold")).pack(anchor="w")

        self.text = scrolledtext.ScrolledText(wrap, height=10)
        self.text.pack(fill="both", expand=True, pady=6)

        self.progress = ttk.Progressbar(wrap, mode="determinate", maximum=max(1, total_count))
        self.progress.pack(fill="x")

        self.count_label = ttk.Label(wrap, text=f"0 / {total_count} sent")
        self.count_label.pack(anchor="e", pady=(4, 0))

        self.protocol("WM_DELETE_WINDOW", self.on_close_attempt)
        self.closed_by_user = False

    def on_close_attempt(self):
        # Prevent accidental close during sending
        if messagebox.askyesno("Stop?", "Emails are being sent. Do you want to stop now?"):
            self.closed_by_user = True  # sender thread will check this flag
        # do not destroy here; sender thread will close when safe

    def log(self, line):
        self.text.insert(tk.END, line + "\n")
        self.text.see(tk.END)
        self.update_idletasks()

    def set_progress(self, value, total):
        self.progress["value"] = value
        self.count_label.config(text=f"{value} / {total} sent")
        self.update_idletasks()


# ------------------------- Window 2: Sender -------------------------
class SenderWindow(tk.Toplevel):
    def __init__(self, master, selected_accounts):
        super().__init__(master)
        self.title("Step 2: Email Sender")
        self.geometry("1000x760")
        self.minsize(900, 680)

        self.selected_accounts = selected_accounts
        self.df = None
        self.file_path = None

        # scrollable main area
        outer = ttk.Frame(self)
        outer.pack(fill="both", expand=True)

        canvas = tk.Canvas(outer)
        vsb = ttk.Scrollbar(outer, orient="vertical", command=canvas.yview)
        self.scroll_frame = ttk.Frame(canvas)

        self.scroll_frame.bind(
            "<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all"))
        )
        canvas.create_window((0, 0), window=self.scroll_frame, anchor="nw")
        canvas.configure(yscrollcommand=vsb.set)

        canvas.pack(side="left", fill="both", expand=True)
        vsb.pack(side="right", fill="y")

        # --- Top: file + ranges ---
        header = ttk.Label(self.scroll_frame, text="Configure Sending", font=("Segoe UI", 12, "bold"))
        header.grid(row=0, column=0, columnspan=6, sticky="w", padx=10, pady=(10, 6))

        ttk.Button(self.scroll_frame, text="📂 Select Excel (.xlsx)", command=self.select_file).grid(row=1, column=0, padx=10, pady=6, sticky="w")
        self.file_lbl = ttk.Label(self.scroll_frame, text="No file selected")
        self.file_lbl.grid(row=1, column=1, columnspan=5, padx=6, sticky="w")

        # Row range
        ttk.Label(self.scroll_frame, text="Rows from:").grid(row=2, column=0, padx=10, pady=4, sticky="w")
        self.start_row = ttk.Entry(self.scroll_frame, width=8)
        self.start_row.insert(0, "1")
        self.start_row.grid(row=2, column=1, pady=4, sticky="w")

        ttk.Label(self.scroll_frame, text="to:").grid(row=2, column=2, padx=6, pady=4, sticky="e")
        self.end_row = ttk.Entry(self.scroll_frame, width=8)
        self.end_row.insert(0, "50")
        self.end_row.grid(row=2, column=3, pady=4, sticky="w")

        # Sleep range
        ttk.Label(self.scroll_frame, text="Sleep (sec) between emails:").grid(row=3, column=0, padx=10, pady=4, sticky="w")
        self.sleep_min = ttk.Entry(self.scroll_frame, width=8); self.sleep_min.insert(0, "10")
        self.sleep_max = ttk.Entry(self.scroll_frame, width=8); self.sleep_max.insert(0, "30")
        self.sleep_min.grid(row=3, column=1, pady=4, sticky="w")
        ttk.Label(self.scroll_frame, text="to").grid(row=3, column=2, sticky="e")
        self.sleep_max.grid(row=3, column=3, pady=4, sticky="w")

        # --- Column selectors ---
        col_frame = ttk.LabelFrame(self.scroll_frame, text="Columns")
        col_frame.grid(row=4, column=0, columnspan=6, sticky="ew", padx=10, pady=10)
        for i in range(6):
            col_frame.grid_columnconfigure(i, weight=1)

        ttk.Label(col_frame, text="Email column:").grid(row=0, column=0, padx=6, pady=6, sticky="w")
        self.email_combo = ttk.Combobox(col_frame, state="readonly")
        self.email_combo.grid(row=0, column=1, padx=6, pady=6, sticky="ew")

        ttk.Label(col_frame, text="Mark-Done column:").grid(row=1, column=0, padx=6, pady=6, sticky="w")
        self.done_combo = ttk.Combobox(col_frame, state="readonly")
        self.done_combo.grid(row=1, column=1, padx=6, pady=6, sticky="ew")

        # Subject mode
        self.subject_mode = tk.StringVar(value="column")
        ttk.Label(col_frame, text="Subject:").grid(row=0, column=2, padx=6, pady=6, sticky="w")
        ttk.Radiobutton(col_frame, text="From column", value="column", variable=self.subject_mode).grid(row=0, column=3, padx=6, pady=6, sticky="w")
        self.subject_combo = ttk.Combobox(col_frame, state="readonly")
        self.subject_combo.grid(row=0, column=4, padx=6, pady=6, sticky="ew")
        ttk.Radiobutton(col_frame, text="Fixed", value="fixed", variable=self.subject_mode).grid(row=1, column=3, padx=6, pady=6, sticky="w")
        self.fixed_subject = ttk.Entry(col_frame)
        self.fixed_subject.grid(row=1, column=4, padx=6, pady=6, sticky="ew")

        # --- Placeholders box ---
        ph_frame = ttk.LabelFrame(self.scroll_frame, text="Placeholders — click to insert into body")
        ph_frame.grid(row=5, column=0, columnspan=6, sticky="ew", padx=10, pady=6)
        ph_frame.grid_columnconfigure(0, weight=1)
        self.ph_list = tk.Listbox(ph_frame, height=5)
        self.ph_list.grid(row=0, column=0, sticky="ew", padx=6, pady=6)
        self.ph_list.bind("<Double-Button-1>", self.insert_placeholder)

        # --- Body editor ---
        ttk.Label(self.scroll_frame, text="Email Body (HTML allowed)").grid(row=6, column=0, columnspan=6, padx=10, pady=(8, 2), sticky="w")
        self.body_text = scrolledtext.ScrolledText(self.scroll_frame, height=16, wrap="word")
        self.body_text.grid(row=7, column=0, columnspan=6, sticky="nsew", padx=10, pady=6)
        self.scroll_frame.grid_rowconfigure(7, weight=1)
        self.scroll_frame.grid_columnconfigure(5, weight=1)

        # Default body
        self.body_text.insert("1.0", """<!DOCTYPE html>
<html>
  <body style="font-family: Arial, sans-serif; line-height:1.6; color:#333;">
    <h3>Hello {{name}},</h3>
    <p>I’ve been following {{company}} and I think our {{offer}} could help.</p>
    <p><a href="https://example.com" style="background:#2563eb;color:#fff;padding:10px 14px;text-decoration:none;border-radius:6px;">Learn more</a></p>
    <p>Best regards,<br/>Your Name</p>
  </body>
</html>""")

        # Start button
        start_btn = ttk.Button(self.scroll_frame, text="🚀 Start Sending", command=self.on_start)
        start_btn.grid(row=8, column=0, columnspan=6, pady=10)

    # --- behaviors ---
    def select_file(self):
        try:
            path = filedialog.askopenfilename(filetypes=[("Excel files", "*.xlsx")])
            if not path:
                return
            self.df = pd.read_excel(path)  # requires openpyxl installed
            self.file_path = path
        except ImportError as ie:
            messagebox.showerror("Missing dependency",
                                 "Reading .xlsx requires 'openpyxl'.\nInstall with:\n\npip install openpyxl")
            return
        except Exception as e:
            messagebox.showerror("Error", f"Could not read Excel:\n{e}")
            return

        self.file_lbl.config(text=os.path.basename(path))

        cols = list(map(str, self.df.columns))
        for cb in (self.email_combo, self.subject_combo, self.done_combo):
            cb["values"] = cols
            cb.set("")

        # populate placeholders box
        self.ph_list.delete(0, tk.END)
        for c in cols:
            self.ph_list.insert(tk.END, "{{" + c + "}}")

        # set default rows range
        self.start_row.delete(0, tk.END); self.start_row.insert(0, "1")
        self.end_row.delete(0, tk.END); self.end_row.insert(0, str(len(self.df)))

    def insert_placeholder(self, _evt=None):
        sel = self.ph_list.curselection()
        if not sel:
            return
        ph = self.ph_list.get(sel[0])
        self.body_text.insert(tk.INSERT, ph)
        # copy to clipboard too
        try:
            self.clipboard_clear()
            self.clipboard_append(ph)
        except Exception:
            pass

    def on_start(self):
        if self.df is None or self.df.empty:
            messagebox.showerror("Error", "Please select an Excel file.")
            return

        # validate required fields
        email_col = self.email_combo.get().strip()
        if not email_col or email_col not in self.df.columns:
            messagebox.showerror("Error", "Select a valid Email column.")
            return

        if self.subject_mode.get() == "column":
            subject_col = self.subject_combo.get().strip()
            if not subject_col or subject_col not in self.df.columns:
                messagebox.showerror("Error", "Select a valid Subject column or switch to Fixed.")
                return
            fixed_subject = None
        else:
            fixed_subject = self.fixed_subject.get().strip()
            if not fixed_subject:
                messagebox.showerror("Error", "Enter a fixed subject.")
                return
            subject_col = None

        done_col = self.done_combo.get().strip()
        if done_col and done_col not in self.df.columns:
            messagebox.showerror("Error", "Select a valid Mark-Done column or leave empty.")
            return

        try:
            start_idx = max(0, int(self.start_row.get()) - 1)
            end_idx = min(int(self.end_row.get()), len(self.df))
            if end_idx <= start_idx:
                raise ValueError
        except Exception:
            messagebox.showerror("Error", "Invalid row range.")
            return

        try:
            smin = int(self.sleep_min.get()); smax = int(self.sleep_max.get())
            if smin < 0 or smax < 0 or smax < smin:
                raise ValueError
        except Exception:
            messagebox.showerror("Error", "Invalid sleep range.")
            return

        body_template = self.body_text.get("1.0", tk.END)

        # Open log window
        total_rows = end_idx - start_idx
        log_win = LogWindow(self, total_rows)

        # Start worker thread
        args = dict(
            df=self.df.copy(),
            file_path=self.file_path,
            selected_accounts=self.selected_accounts,
            email_col=email_col,
            subject_col=subject_col,
            fixed_subject=fixed_subject,
            done_col=done_col,
            start_idx=start_idx,
            end_idx=end_idx,
            smin=smin,
            smax=smax,
            body_template=body_template,
            log_win=log_win
        )
        threading.Thread(target=self.worker_send, kwargs=args, daemon=True).start()

    # background sender
    def worker_send(self, **kw):
        df = kw["df"]
        file_path = kw["file_path"]
        accounts = kw["selected_accounts"]
        email_col = kw["email_col"]
        subject_col = kw["subject_col"]
        fixed_subject = kw["fixed_subject"]
        done_col = kw["done_col"]
        start_idx = kw["start_idx"]
        end_idx = kw["end_idx"]
        smin = kw["smin"]
        smax = kw["smax"]
        template = kw["body_template"]
        log_win: LogWindow = kw["log_win"]

        sent = 0
        total = end_idx - start_idx
        acc_i = 0

        for idx in range(start_idx, end_idx):
            if log_win.closed_by_user:
                log_win.log("🛑 Stopped by user.")
                break

            row = df.iloc[idx]

            # skip already done
            if done_col:
                val = str(row.get(done_col, "")).strip().lower()
                if val == "done":
                    log_win.log(f"⏭️ Row {idx+1}: already done, skipping.")
                    continue

            to_email = str(row.get(email_col, "")).strip()
            if not to_email or "@" not in to_email:
                log_win.log(f"⚠️ Row {idx+1}: invalid/missing email, skipping.")
                continue

            # subject
            if subject_col:
                subject = str(row.get(subject_col, "")).strip() or "(no subject)"
            else:
                subject = fixed_subject

            # personalize body
            body = template
            for col in df.columns:
                ph = "{{" + str(col) + "}}"
                val = row.get(col, "")
                if pd.isna(val):
                    val = ""
                body = body.replace(ph, str(val))

            # pick account (round-robin)
            acc = accounts[acc_i % len(accounts)]
            acc_i += 1

            # send
            try:
                send_email_with_account(acc["email"], acc["password"], to_email, subject, body)
                sent += 1
                log_win.log(f"✅ Row {idx+1}: sent to {to_email}  (from {acc['email']})  subject='{subject}'")
                if done_col:
                    df.at[idx, done_col] = "done"
            except Exception as e:
                log_win.log(f"❌ Row {idx+1}: failed to {to_email} — {e}")

            # update progress
            log_win.set_progress(sent, total)

            # sleep
            delay = random.randint(smin, smax)
            log_win.log(f"⏳ Sleeping {delay}s…")
            for _ in range(delay):
                if log_win.closed_by_user:
                    break
                time.sleep(1)
            if log_win.closed_by_user:
                log_win.log("🛑 Stopped by user.")
                break

        # save back to same file (safe: create side-by-side updated copy)
        try:
            base, ext = os.path.splitext(file_path or "data.xlsx")
            out_path = f"{base}{ext}"
            df.to_excel(out_path, index=False)
            log_win.log(f"💾 Saved updates to: {out_path}")
        except Exception as e:
            log_win.log(f"⚠️ Could not save Excel: {e}")

        log_win.log("🎉 Finished.")
        # allow closing now
        log_win.protocol("WM_DELETE_WINDOW", log_win.destroy)


# ------------------------- App Bootstrap -------------------------
class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Cold Email Sender — Wizard")
        self.geometry("360x160")
        self.resizable(False, False)

        ttk.Label(self, text="Welcome", font=("Segoe UI", 13, "bold")).pack(pady=(16, 6))
        ttk.Label(self, text="Start by choosing the accounts to use.").pack()

        ttk.Button(self, text="Open Accounts", command=self.open_accounts).pack(pady=16)

    def open_accounts(self):
        AccountWindow(self, on_continue=self.open_sender)

    def open_sender(self, selected_accounts):
        SenderWindow(self, selected_accounts)


if __name__ == "__main__":
    App().mainloop()
