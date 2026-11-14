# EC受注データ変換＆請求集計ツール

ECサイト（楽天市場等）の受注CSVを読み込み、配送伝票発行用CSVと経理確認用の月次売上集計Excelを一括生成するWindows向けデスクトップ業務自動化ツールです。

## 主な機能
- **文字コード自動判別**：Shift-JIS（CP932）およびUTF-8（BOM付き含む）のCSVを自動判別して読み込みます（複数ファイルの一括処理に対応）。
- **ヤマトB2クラウド用CSV出力**：同一注文番号の複数商品を1件に集約し、取り込み用フォーマット（CP932）で出力します。
- **月次売上集計Excel出力**：「商品別売上」「日別売上」の2シート構成で自動集計します。
- **データクレンジング＆エラー振り分け**：
  - 「キャンセル」ステータスの注文は集計・配送対象から自動除外します。
  - 郵便番号・住所・電話番号・数量/単価に不備がある行は処理を止めずに分離し、`errors_YYYYMMDD_HHMMSS.csv` として理由付きで書き出します。
- **非エンジニア向けGUI＆exe化対応**：Tkinter製のデスクトップGUIを備え、前回選択した出力先フォルダを自動記憶します。PyInstallerによりPython環境がないWindows PCでも単体動作する `.exe` 形式で配布可能です。

## 技術スタック
- **言語**：Python 3
- **ライブラリ**：pandas, openpyxl, tkinter
- **パッケージング**：PyInstaller

## 使い方（開発環境での実行）
1. 必要ライブラリのインストール
   ```bash
   pip install -r requirements.txt
   ```
2. GUIアプリの起動
   ```bash
   python gui.py
   ```
3. コアモジュールの単体テスト実行（サンプルデータ処理）
   ```bash
   python main.py
   ```
<img width="682" height="612" alt="スクリーンショット 2026-11-15 014622" src="https://github.com/user-attachments/assets/f97e191f-21fc-459a-bc1e-d7dc4b351785" />
