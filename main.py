import os
import subprocess
import sys
import time
import tkinter as tk
from tkinter import messagebox, simpledialog

class BodySelectionDialog(simpledialog.Dialog):
    """本文ファイル選択用のカスタムダイアログ"""
    def __init__(self, parent, title, body_files):
        self.body_files = body_files # ファイルパスのリスト
        self.selected_path = None
        super().__init__(parent, title=title)

    def body(self, master):
        self.title("本文ファイルを選択してください")
        self.geometry("700x500")

        # --- アプリタイトル ---
        app_title_label = tk.Label(master, text="IPメッセンジャー 定型送信ツール", font=("", 12, "bold"))
        app_title_label.pack(pady=(5, 0))

        # --- 操作説明 ---
        instruction_label = tk.Label(master, text="ファイルを選択してプレビューを確認します。(ダブルクリックでメモ帳で編集)", justify=tk.LEFT)
        instruction_label.pack(pady=(5, 10), anchor='w', padx=5)

        # PanedWindowで左（リスト）と右（プレビュー）を分割
        paned_window = tk.PanedWindow(master, orient=tk.HORIZONTAL)
        paned_window.pack(fill=tk.BOTH, expand=True, padx=5, pady=(0, 5))

        # --- 左側：ファイルリスト ---
        list_frame = tk.Frame(paned_window)
        self.listbox = tk.Listbox(list_frame, selectmode=tk.SINGLE, exportselection=False)
        scrollbar = tk.Scrollbar(list_frame, orient="vertical", command=self.listbox.yview)
        self.listbox.config(yscrollcommand=scrollbar.set)

        for file_path in self.body_files:
            self.listbox.insert(tk.END, os.path.basename(file_path))

        self.listbox.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        paned_window.add(list_frame, width=200) # 初期幅を指定

        # --- 右側：プレビュー ---
        preview_frame = tk.Frame(paned_window)
        self.preview_text = tk.Text(preview_frame, wrap=tk.WORD, state='disabled', height=10)
        preview_scrollbar = tk.Scrollbar(preview_frame, orient="vertical", command=self.preview_text.yview)
        self.preview_text.config(yscrollcommand=preview_scrollbar.set)

        self.preview_text.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        preview_scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        paned_window.add(preview_frame)

        self.listbox.bind('<<ListboxSelect>>', self.update_preview)
        self.listbox.bind('<Double-1>', self.open_in_notepad)

        if self.body_files:
            self.listbox.select_set(0)
            self.listbox.event_generate("<<ListboxSelect>>")

        return self.listbox

    def update_preview(self, event=None):
        selected_indices = self.listbox.curselection()
        if not selected_indices: return
        file_path = self.body_files[selected_indices[0]]
        try:
            with open(file_path, 'r', encoding='utf-8') as f: content = f.read()
            self.preview_text.config(state='normal'); self.preview_text.delete('1.0', tk.END); self.preview_text.insert('1.0', content); self.preview_text.config(state='disabled')
        except Exception as e:
            self.preview_text.config(state='normal'); self.preview_text.delete('1.0', tk.END); self.preview_text.insert('1.0', f"ファイル読み込み失敗:\n{e}"); self.preview_text.config(state='disabled')

    def apply(self):
        selected_indices = self.listbox.curselection()
        if selected_indices: self.result = self.body_files[selected_indices[0]]

    def open_in_notepad(self, event=None):
        """リストボックスで選択中のファイルをメモ帳で開く"""
        selected_indices = self.listbox.curselection()
        if not selected_indices:
            return
        file_path = self.body_files[selected_indices[0]]
        try:
            # Popenは非同期的。メモ帳を起動してスクリプトは続行する。
            subprocess.Popen(['notepad.exe', file_path])
        except Exception as e:
            messagebox.showerror("エラー", f"メモ帳の起動に失敗しました。\n{e}", parent=self)

class UserSelectionDialog(simpledialog.Dialog):
    """ユーザー選択用のカスタムダイアログ"""
    def __init__(self, parent, title, users):
        self.users = users
        self.selected_ids = []

        # スクリプトのディレクトリを取得し、groupsフォルダのパスを決定
        # PyInstallerでexe化した場合も考慮
        script_dir = os.path.dirname(os.path.abspath(sys.argv[0] if hasattr(sys, 'frozen') else __file__))
        self.groups_dir = os.path.join(script_dir, "groups")
        os.makedirs(self.groups_dir, exist_ok=True)

        super().__init__(parent, title=title)

    def body(self, master):
        self.title("宛先を選択してください")
        self.geometry("600x500") # ウィンドウサイズを調整

        # --- アプリタイトル ---
        app_title_label = tk.Label(master, text="IPメッセンジャー 定型送信ツール", font=("", 12, "bold"))
        app_title_label.pack(pady=(5, 10))

        # --- 上部：グループ管理フレーム ---
        group_frame = tk.Frame(master)
        group_frame.pack(fill='x', padx=5, pady=5)

        self.selected_group = tk.StringVar(master)
        self.selected_group.trace_add('write', self._on_group_selected)
        self.group_option_menu = tk.OptionMenu(group_frame, self.selected_group, "グループを選択...")
        self.group_option_menu.pack(side='left', fill='x', expand=True)
        self._update_group_dropdown() # ドロップダウンを初期化

        tk.Button(group_frame, text="全解除", command=self._clear_all_selections).pack(side='left', padx=(5, 0))
        tk.Button(group_frame, text="保存", command=self._save_group).pack(side='left', padx=(5, 0))

        # チェックボックスの状態を保持する変数のリスト
        self.vars = [tk.BooleanVar() for _ in self.users]

        # スクロールバー付きのフレームを作成
        self.canvas = tk.Canvas(master)
        scrollbar = tk.Scrollbar(master, orient="vertical", command=self.canvas.yview)
        scrollable_frame = tk.Frame(self.canvas)

        scrollable_frame.bind(
            "<Configure>",
            lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all"))
        )

        self.canvas.create_window((0, 0), window=scrollable_frame, anchor="nw")
        self.canvas.configure(yscrollcommand=scrollbar.set)
        
        # チェックボックスを配置
        for i, user in enumerate(self.users):
            cb = tk.Checkbutton(scrollable_frame, text=user['display'], variable=self.vars[i], anchor='w')
            cb.pack(fill='x', padx=5, pady=2)

        self.canvas.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")
        
        # --- マウスホイールでのスクロールを有効にする ---
        def _bind_to_mousewheel(event):
            self.canvas.bind_all("<MouseWheel>", self._on_mousewheel)

        def _unbind_from_mousewheel(event):
            self.canvas.unbind_all("<MouseWheel>")

        # マウスがリストエリア(フレーム)に入った/出たときにバインド/アンバインド
        scrollable_frame.bind("<Enter>", _bind_to_mousewheel)
        scrollable_frame.bind("<Leave>", _unbind_from_mousewheel)

        return scrollable_frame

    def apply(self):
        """OKボタンが押されたときの処理"""
        self.selected_ids = [self.users[i]['id'] for i, var in enumerate(self.vars) if var.get()]

    def buttonbox(self):
        """カスタムボタンボックスを作成する"""
        box = tk.Frame(self)

        # '本文選択画面へ' ボタン
        w = tk.Button(box, text="本文選択画面へ", width=15, command=self.ok, default=tk.ACTIVE)
        w.pack(side=tk.LEFT, padx=5, pady=5)

        # '送信中断' ボタン
        w = tk.Button(box, text="送信中断", width=15, command=self.cancel)
        w.pack(side=tk.LEFT, padx=5, pady=5)

        self.bind("<Return>", self.ok)
        self.bind("<Escape>", self.cancel)

        box.pack()

    def _on_mousewheel(self, event):
        """マウスホイールでリストをスクロールする"""
        # WindowsとmacOSではevent.deltaを使用 (Linuxではevent.num)
        # 正の値は上スクロール、負の値は下スクロール
        self.canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")

    def _get_group_files(self):
        """groupsフォルダからグループファイル名（拡張子なし）のリストを取得"""
        try:
            return sorted([os.path.splitext(f)[0] for f in os.listdir(self.groups_dir) if f.lower().endswith('.txt')])
        except OSError:
            return []

    def _update_group_dropdown(self):
        """グループ選択のドロップダウンメニューを更新する"""
        menu = self.group_option_menu['menu']
        menu.delete(0, 'end')

        # --- 特別メニュー ---
        menu.add_command(label="全員", command=lambda: self.selected_group.set("全員"))
        menu.add_separator()

        group_names = self._get_group_files()
        if not group_names:
            menu.add_command(label="保存済みのグループなし", state="disabled")
        else:
            for name in group_names:
                menu.add_command(label=name, command=lambda value=name: self.selected_group.set(value))
        self.selected_group.set("グループを選択...")

    def _clear_all_selections(self):
        """すべてのチェックを外す"""
        for var in self.vars:
            var.set(False)
        # ドロップダウンの表示もリセットする
        self.selected_group.set("グループを選択...")

    def _on_group_selected(self, *args):
        """グループが選択されたときに自動的にチェックを入れる"""
        group_name = self.selected_group.get()
        if not group_name or group_name == "グループを選択...":
            return

        # 「全員」が選択された場合の特別処理
        if group_name == "全員":
            exclude_keywords = ['メンバマスタ', 'サーバ']
            # 条件に合うユーザー（人間）にチェックを入れる
            for i, user in enumerate(self.users):
                # user['display'] に除外キーワードが含まれていないかチェック
                is_human = not any(keyword in user['display'] for keyword in exclude_keywords)
                # チェックボックスの状態を更新
                self.vars[i].set(is_human)
            return

        group_file_path = os.path.join(self.groups_dir, f"{group_name}.txt")
        try:
            with open(group_file_path, 'r', encoding='utf-8') as f:
                group_member_ids = {line.strip() for line in f if line.strip()}

            # 全員のチェックを一旦外す
            for var in self.vars: var.set(False)
            # グループメンバーにチェックを入れる
            for i, user in enumerate(self.users):
                if user['id'] in group_member_ids:
                    self.vars[i].set(True)
        except Exception as e:
            messagebox.showerror("エラー", f"グループファイルの読み込みに失敗しました。\n{e}", parent=self)

    def _save_group(self):
        """現在チェックされているユーザーをグループとして保存する"""
        current_selection_ids = [self.users[i]['id'] for i, var in enumerate(self.vars) if var.get()]
        if not current_selection_ids:
            messagebox.showwarning("警告", "グループとして保存するメンバーを1人以上選択してください。", parent=self)
            return

        group_name = simpledialog.askstring("グループ保存", "グループ名を入力してください:", parent=self)
        if group_name and group_name.strip():
            clean_group_name = group_name.strip()
            # 「全員」という名前での保存を禁止
            if clean_group_name == "全員":
                messagebox.showerror("エラー", "「全員」は予約された名前のため、グループ名として使用できません。", parent=self)
                return

            group_file_path = os.path.join(self.groups_dir, f"{clean_group_name}.txt")
            try:
                with open(group_file_path, 'w', encoding='utf-8') as f:
                    for user_id in current_selection_ids:
                        f.write(f"{user_id}\n")
                messagebox.showinfo("成功", f"グループ '{clean_group_name}' を保存しました。", parent=self)
                self._update_group_dropdown() # 保存後にドロップダウンを更新
            except Exception as e:
                messagebox.showerror("エラー", f"グループファイルの保存に失敗しました。\n{e}", parent=self)

def parse_user_list(output)->list:
    """ipcmd listの出力をパースして、ユーザー情報のリストを返す"""
    users = []
    lines = output.strip().split('\n')
    for line in lines:
        line = line.strip()
        if not line:
            continue
        try:
            # 識別子 (例: YOSHIHIRO_SHIMIZU-<...>) を抽出
            last_slash_index = line.rfind('/')
            last_paren_index = line.rfind(')')
            if last_slash_index != -1 and last_paren_index != -1:
                identifier = line[last_slash_index + 1 : last_paren_index]
                users.append({'display': line, 'id': identifier})
        except IndexError:
            # パースできない行はスキップ
            print(f"警告: 解析できない行がありました: {line}")
            continue
    return users

def is_ipmsg_running():
    """IP Messenger (ipmsg.exe) が実行中か確認する"""
    try:
        # tasklistコマンドでipmsg.exeのプロセスを検索
        # '/NH' (No Header) オプションでヘッダー行を非表示にする
        command = ['tasklist', '/FI', 'IMAGENAME eq ipmsg.exe', '/NH']
        # Windowsのコマンドプロンプトはデフォルトでcp932(Shift_JIS)
        result = subprocess.run(command, capture_output=True, text=True, encoding='cp932', errors='replace')
        
        # 出力に "ipmsg.exe" が含まれていれば実行中と判断
        return result.returncode == 0 and 'ipmsg.exe' in result.stdout.lower()
    except FileNotFoundError:
        # tasklist.exeが見つからない場合 (通常はありえないが念のため)
        print("警告: tasklist.exeが見つかりません。IP Messengerの実行状態を確認できませんでした。")
        return True # チェックをスキップして続行させる
    except Exception as e:
        print(f"プロセスの確認中にエラーが発生しました: {e}")
        return False # 不明な場合はFalseを返す

def main():
    """
    IPメッセンジャーへのメッセージ送信を制御するメイン関数
    """
    root = None
    try:
        # 0. IP Messengerが起動しているか確認
        if not is_ipmsg_running():
            print("エラー: IP Messenger (ipmsg.exe) が起動していません。")
            print("IP Messengerを起動してから、再度このスクリプトを実行してください。")
            return

        # 1. ipcmd.exeのパスを特定
        user_profile = os.getenv("USERPROFILE")
        if not user_profile:
            print("エラー: 環境変数 USERPROFILE が見つかりませんでした。")
            return
        ipcmd_path = os.path.join(user_profile, "AppData", "Local", "IPMsg", "ipcmd.exe")

        if not os.path.exists(ipcmd_path):
            print(f"エラー: ipcmd.exe が見つかりませんでした。\nパス: {ipcmd_path}")
            return

        # 2. ユーザーリストを取得してパース
        print("ユーザーリストを取得しています...")
        # ipcmdの標準出力のエンコーディングはutf-8。終了コードとしてユーザー数を返すため、0以上なら成功と見なす。
        # check=Trueを外し、手動でリターンコードをチェックする
        result = subprocess.run([ipcmd_path, "list"], capture_output=True, text=True, encoding='utf-8', errors='replace')

        # 終了コードが負の値の場合はエラーとして扱う
        if result.returncode < 0:
            # 予期せぬエラーコードの場合は例外を発生させる
            raise subprocess.CalledProcessError(result.returncode, result.args, result.stdout, result.stderr)

        # 出力から 'stat=XX' の行を除外してパースする
        user_lines = [line for line in result.stdout.strip().split('\n') if not line.startswith('stat=')]
        users = parse_user_list('\n'.join(user_lines))

        if not users:
            print("送信可能なユーザーが見つかりませんでした。")
            return

        # --- GUI処理開始 ---
        root = tk.Tk()
        root.withdraw()  # メインウィンドウは非表示

        # 3. ユーザー選択ダイアログを表示
        dialog = UserSelectionDialog(root, title="宛先選択", users=users)
        selected_user_ids = dialog.selected_ids

        if not selected_user_ids:
            print("宛先が選択されなかったため、処理を中断しました。")
            return

        # 4. 本文ファイルを選択させる
        # PyInstallerでexe化した場合も考慮し、実行ファイルの場所を基準にする
        script_dir = os.path.dirname(os.path.abspath(sys.argv[0] if hasattr(sys, 'frozen') else __file__))
        body_dir = os.path.join(script_dir, "body")

        # bodyフォルダが存在しない場合は作成し、メッセージを表示して終了
        if not os.path.isdir(body_dir):
            os.makedirs(body_dir)
            messagebox.showinfo(
                "初回設定",
                f"本文ファイル用の'body'フォルダを新規作成しました。\n\n"
                f"フォルダを開きますので、本文を記述したテキストファイル（.txt）を追加してください。",
                parent=root
            )
            # 作成したフォルダをエクスプローラで開く (Windowsのみ)
            os.startfile(body_dir)
            return

        body_files = [os.path.join(body_dir, f) for f in sorted(os.listdir(body_dir)) if f.lower().endswith('.txt')]
        if not body_files:
            messagebox.showinfo(
                "ファイル未作成",
                f"'body'フォルダ内に、本文ファイル（.txt）が見つかりませんでした。\n\nフォルダを開きますので、本文を記述したテキストファイルを作成してください。",
                parent=root)
            # フォルダをエクスプローラで開く (Windowsのみ)
            os.startfile(body_dir)
            return

        body_dialog = BodySelectionDialog(root, title="本文選択", body_files=body_files)
        body_path = body_dialog.result
        if not body_path:
            print("本文ファイルが選択されなかったため、処理を中断しました。")
            return

        try:
            with open(body_path, "r", encoding="utf-8") as f:
                msg_text = f.read()
        except Exception as e:
            messagebox.showerror("エラー", f"本文ファイルの読み込みに失敗しました。\nパス: {body_path}\n詳細: {e}", parent=root)
            return

        # 5. 送信確認ダイアログを表示
        receivers_str = ",".join(selected_user_ids)
        confirmation_message = f"以下の宛先にメッセージを送信します。\n({len(selected_user_ids)}名)\n\n---\n\n{msg_text}"
        is_confirmed = messagebox.askyesno("最終確認", confirmation_message, parent=root)

        # 6. メッセージを送信
        if is_confirmed:
            print("メッセージを送信しています...")
            args = ["send", receivers_str, f"/msgfile={body_path}"]
            subprocess.run([ipcmd_path] + args, check=True)
            print("メッセージは送信されました。")
        else:
            print("メッセージ送信はキャンセルされました。")

    except subprocess.CalledProcessError as e:
        print(f"コマンドの実行に失敗しました: {e}")
        # エラー出力も表示するとデバッグに役立ちます
        if e.stdout:
            print(f"標準出力:\n{e.stdout}")
        if e.stderr:
            print(f"標準エラー出力:\n{e.stderr}")
    except Exception as e:
        print(f"予期せぬエラーが発生しました: {e}")

    finally:
        if root and root.winfo_exists():
            root.destroy()
        print("処理を終了しました。")
        time.sleep(3)


if __name__ == "__main__":
    main()
