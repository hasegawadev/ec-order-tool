import json
import os
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox, scrolledtext, ttk

from main import process_orders

# 設定ファイルとデフォルト出力先のパス定義
BASE_DIR = Path(__file__).resolve().parent
CONFIG_FILE = BASE_DIR / "config.json"
DEFAULT_OUTPUT_DIR = "./output"


class OrderToolGUI:
    """EC受注データ変換＆請求集計ツールのメインウィンドウクラス。"""

    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title("EC受注データ変換＆請求集計ツール")
        self.root.geometry("680x580")
        self.root.minsize(600, 520)

        # 状態保持用変数
        self.selected_files: list[str] = []
        self.output_dir_var = tk.StringVar(value=self._load_output_dir())
        self.alert_var = tk.StringVar(value="")

        self._build_ui()

    def _load_output_dir(self) -> str:
        """config.jsonから前回の出力先フォルダを読み込む（なければデフォルト）。"""
        if CONFIG_FILE.exists():
            try:
                with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                    data = json.load(f)
                saved_dir = data.get("output_dir", "").strip()
                if saved_dir:
                    return saved_dir
            except Exception:
                pass
        return DEFAULT_OUTPUT_DIR

    def _save_output_dir(self, output_dir: str) -> None:
        """選択された出力先フォルダをconfig.jsonに保存する。"""
        try:
            with open(CONFIG_FILE, "w", encoding="utf-8") as f:
                json.dump({"output_dir": output_dir}, f, ensure_ascii=False, indent=2)
        except Exception:
            pass

    def _build_ui(self) -> None:
        """画面レイアウトを構築する。"""
        main_frame = ttk.Frame(self.root, padding=15)
        main_frame.pack(fill=tk.BOTH, expand=True)

        # --- 1. 入力CSV選択エリア ---
        input_group = ttk.LabelFrame(main_frame, text="1. 入力CSVファイル", padding=10)
        input_group.pack(fill=tk.X, pady=(0, 10))

        btn_frame = ttk.Frame(input_group)
        btn_frame.pack(fill=tk.X, pady=(0, 6))

        select_csv_btn = ttk.Button(
            btn_frame,
            text="受注CSVを選択（複数可）",
            command=self._on_select_csv,
        )
        select_csv_btn.pack(side=tk.LEFT)

        self.file_count_label = ttk.Label(btn_frame, text="未選択")
        self.file_count_label.pack(side=tk.LEFT, padx=10)

        # 選択ファイル一覧のリストボックス（スクロールバー付き）
        list_frame = ttk.Frame(input_group)
        list_frame.pack(fill=tk.X)

        scrollbar = ttk.Scrollbar(list_frame, orient=tk.VERTICAL)
        self.file_listbox = tk.Listbox(
            list_frame,
            height=4,
            yscrollcommand=scrollbar.set,
            activestyle="none",
        )
        scrollbar.config(command=self.file_listbox.yview)
        self.file_listbox.pack(side=tk.LEFT, fill=tk.X, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        # --- 2. 出力先フォルダ選択エリア ---
        output_group = ttk.LabelFrame(main_frame, text="2. 出力先フォルダ", padding=10)
        output_group.pack(fill=tk.X, pady=(0, 10))

        select_dir_btn = ttk.Button(
            output_group,
            text="出力先フォルダを選択",
            command=self._on_select_output_dir,
        )
        select_dir_btn.pack(side=tk.LEFT, padx=(0, 8))

        output_entry = ttk.Entry(
            output_group,
            textvariable=self.output_dir_var,
            state="readonly",
        )
        output_entry.pack(side=tk.LEFT, fill=tk.X, expand=True)

        # --- 3. 実行ボタンエリア ---
        action_frame = ttk.Frame(main_frame)
        action_frame.pack(fill=tk.X, pady=(0, 10))

        self.run_btn = tk.Button(
            action_frame,
            text="変換・集計を実行",
            command=self._on_execute,
            bg="#0066cc",
            fg="white",
            font=("Meiryo UI", 11, "bold"),
            height=2,
            relief=tk.RAISED,
            cursor="hand2",
        )
        self.run_btn.pack(fill=tk.X)

        # --- 4. 処理結果・ログ表示エリア ---
        result_group = ttk.LabelFrame(main_frame, text="3. 処理結果・ログ", padding=10)
        result_group.pack(fill=tk.BOTH, expand=True)

        # エラー注意喚起ラベル（エラー1件以上の時に強調表示）
        self.alert_label = tk.Label(
            result_group,
            textvariable=self.alert_var,
            fg="#cc0000",
            font=("Meiryo UI", 10, "bold"),
            anchor="w",
        )
        self.alert_label.pack(fill=tk.X, pady=(0, 4))

        self.log_text = scrolledtext.ScrolledText(
            result_group,
            height=9,
            state=tk.DISABLED,
            font=("Consolas", 10),
        )
        self.log_text.pack(fill=tk.BOTH, expand=True, pady=(0, 8))

        # 出力先フォルダを開くボタン
        bottom_frame = ttk.Frame(result_group)
        bottom_frame.pack(fill=tk.X)

        self.open_dir_btn = ttk.Button(
            bottom_frame,
            text="出力先フォルダを開く",
            command=self._on_open_output_dir,
            state=tk.DISABLED,
        )
        self.open_dir_btn.pack(side=tk.RIGHT)

    def _on_select_csv(self) -> None:
        """受注CSVファイル（複数可）を選択するダイアログを開く。"""
        files = filedialog.askopenfilenames(
            title="受注CSVファイルを選択してください（複数選択可）",
            filetypes=[("CSVファイル", "*.csv"), ("すべてのファイル", "*.*")],
        )
        if not files:
            return

        self.selected_files = list(files)
        self.file_listbox.delete(0, tk.END)
        for file_path in self.selected_files:
            self.file_listbox.insert(tk.END, file_path)

        self.file_count_label.config(text=f"{len(self.selected_files)} ファイル選択中")

    def _on_select_output_dir(self) -> None:
        """出力先フォルダを選択し、設定ファイルに保存する。"""
        current_dir = self.output_dir_var.get() or DEFAULT_OUTPUT_DIR
        selected_dir = filedialog.askdirectory(
            title="出力先フォルダを選択してください",
            initialdir=current_dir if os.path.exists(current_dir) else str(BASE_DIR),
        )
        if not selected_dir:
            return

        self.output_dir_var.set(selected_dir)
        self._save_output_dir(selected_dir)

    def _write_log(self, text: str) -> None:
        """ログ表示欄の内容を書き換える。"""
        self.log_text.config(state=tk.NORMAL)
        self.log_text.delete("1.0", tk.END)
        self.log_text.insert(tk.END, text)
        self.log_text.config(state=tk.DISABLED)

    def _on_execute(self) -> None:
        """変換・集計処理を実行し、結果を画面に表示する。"""
        if not self.selected_files:
            messagebox.showwarning(
                "ファイル未選択",
                "受注CSVファイルが選択されていません。\n「受注CSVを選択（複数可）」からファイルを選択してください。",
            )
            return

        output_dir = self.output_dir_var.get().strip() or DEFAULT_OUTPUT_DIR
        self._save_output_dir(output_dir)

        try:
            result = process_orders(self.selected_files, output_dir)
        except PermissionError as e:
            messagebox.showerror(
                "ファイルアクセスエラー",
                f"ファイルが開かれたままロックされている可能性があります。\nExcelやテキストエディタを閉じてから再実行してください。\n\n詳細: {e}",
            )
            return
        except Exception as e:
            messagebox.showerror(
                "エラーが発生しました",
                f"処理中にエラーが発生しました。\n\n詳細: {e}",
            )
            return

        resolved_output_dir = str(Path(output_dir).resolve())
        error_count = result.get("error_rows", 0)

        # エラー件数が1件以上ある場合の注意喚起表示
        if error_count >= 1:
            alert_msg = (
                f"エラーデータが{error_count}件見つかりました。エラー一覧CSVを確認してください"
            )
            self.alert_var.set(f"⚠ {alert_msg}")
        else:
            self.alert_var.set("")

        # 処理結果サマリーの組み立て
        lines = [
            "=== 処理結果サマリー ===",
            f"総行数            : {result.get('total_rows', 0)} 件",
            f"正常件数          : {result.get('valid_rows', 0)} 件",
            f"キャンセル除外件数: {result.get('cancelled_rows', 0)} 件",
            f"エラー件数        : {error_count} 件",
            f"出力先パス        : {resolved_output_dir}",
            "",
            "【出力ファイル一覧】",
        ]
        for file_path in result.get("output_files", []):
            lines.append(f"  - {file_path}")

        if error_count >= 1:
            lines.append("")
            lines.append(
                f"※ エラーデータが{error_count}件見つかりました。エラー一覧CSVを確認してください"
            )

        self._write_log("\n".join(lines))
        self.open_dir_btn.config(state=tk.NORMAL)

    def _on_open_output_dir(self) -> None:
        """出力先フォルダをエクスプローラーで開く。"""
        output_dir = Path(self.output_dir_var.get().strip() or DEFAULT_OUTPUT_DIR).resolve()
        if not output_dir.exists():
            messagebox.showwarning("フォルダ未作成", f"フォルダが存在しません:\n{output_dir}")
            return
        try:
            os.startfile(str(output_dir))
        except Exception as e:
            messagebox.showerror("エラー", f"フォルダを開けませんでした。\n\n詳細: {e}")


if __name__ == "__main__":
    root = tk.Tk()
    app = OrderToolGUI(root)
    root.mainloop()
