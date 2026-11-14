from datetime import datetime
from pathlib import Path
import re
import pandas as pd

# 必須列の定義
REQUIRED_COLUMNS = [
    "注文番号",
    "注文日",
    "ステータス",
    "お届け先氏名",
    "郵便番号",
    "住所",
    "電話番号",
    "商品名",
    "数量",
    "単価",
]


def _read_csv_auto_encoding(file_path: str | Path) -> pd.DataFrame:
    """UTF-8（BOM付き含む）とCP932を自動判別してCSVを読み込む。"""
    # 0落ちや型変換を防ぐためすべて文字列として読み込む
    for encoding in ("utf-8-sig", "cp932"):
        try:
            df = pd.read_csv(
                file_path,
                encoding=encoding,
                dtype=str,
                keep_default_na=False,
            )
            break
        except UnicodeDecodeError:
            continue
    else:
        raise ValueError(f"文字コードを判別できませんでした: {file_path}")

    # 必須列の存在チェック
    missing_cols = [col for col in REQUIRED_COLUMNS if col not in df.columns]
    if missing_cols:
        raise ValueError(
            f"必須列が不足しています ({file_path}): {', '.join(missing_cols)}"
        )

    return df


def _is_positive_int(value: str) -> bool:
    """文字列が1以上の整数であるか判定する。"""
    val = value.strip()
    if not re.fullmatch(r"\d+", val):
        return False
    return int(val) >= 1


def _validate_row(row: pd.Series) -> list[str]:
    """1行のデータを検証し、エラー理由のリストを返す（正常時は空リスト）。"""
    errors: list[str] = []

    # 郵便番号：ハイフンを除いた数字が7桁でない、または空欄
    postal = str(row["郵便番号"]).strip()
    postal_digits = postal.replace("-", "")
    if not postal or not re.fullmatch(r"\d{7}", postal_digits):
        errors.append("郵便番号不備")

    # 住所：空欄
    address = str(row["住所"]).strip()
    if not address:
        errors.append("住所空欄")

    # 電話番号：空欄、または数字とハイフン以外の文字が含まれる
    phone = str(row["電話番号"]).strip()
    if not phone or not re.fullmatch(r"[0-9-]+", phone) or not re.search(r"\d", phone):
        errors.append("電話番号不備")

    # 数量：1以上の整数でない
    if not _is_positive_int(str(row["数量"])):
        errors.append("数量不備")

    # 単価：1以上の整数でない
    if not _is_positive_int(str(row["単価"])):
        errors.append("単価不備")

    return errors


def process_orders(input_files: list[str], output_dir: str) -> dict:
    """受注CSVファイルを読み込み、配送用CSV・売上集計Excel・エラー一覧CSVを出力する。"""
    if not input_files:
        raise ValueError("入力CSVファイルが指定されていません。")

    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)

    # 複数CSVファイルの読み込み・結合
    dfs = [_read_csv_auto_encoding(f) for f in input_files]
    all_df = pd.concat(dfs, ignore_index=True)
    total_rows = len(all_df)

    # 1. ステータスが「キャンセル」の行を除外
    cancel_mask = all_df["ステータス"].str.strip() == "キャンセル"
    cancelled_count = int(cancel_mask.sum())
    active_df = all_df[~cancel_mask].copy()

    # 2. エラー判定
    error_reasons = active_df.apply(_validate_row, axis=1)
    is_error_mask = error_reasons.apply(lambda errs: len(errs) > 0)

    error_df = active_df[is_error_mask].copy()
    error_df["エラー理由"] = error_reasons[is_error_mask].apply(lambda errs: " / ".join(errs))

    valid_df = active_df[~is_error_mask].copy()

    valid_count = len(valid_df)
    error_count = len(error_df)

    # タイムスタンプ生成
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    output_files: list[str] = []

    # 3. 配送用CSVの作成・出力（同じ注文番号は1件に集約）
    shipping_rows = []
    if not valid_df.empty:
        for order_id, group in valid_df.groupby("注文番号", sort=False):
            first_row = group.iloc[0]
            first_item = first_row["商品名"]
            item_name = f"{first_item} ほか" if len(group) > 1 else first_item
            shipping_rows.append(
                {
                    "お客様管理番号": order_id,
                    "お届け先電話番号": first_row["電話番号"],
                    "お届け先郵便番号": first_row["郵便番号"],
                    "お届け先住所": first_row["住所"],
                    "お届け先名": first_row["お届け先氏名"],
                    "品名": item_name,
                }
            )

    shipping_df = pd.DataFrame(
        shipping_rows,
        columns=[
            "お客様管理番号",
            "お届け先電話番号",
            "お届け先郵便番号",
            "お届け先住所",
            "お届け先名",
            "品名",
        ],
    )
    shipping_csv_path = output_path / f"shipping_{timestamp}.csv"
    shipping_df.to_csv(shipping_csv_path, index=False, encoding="cp932")
    output_files.append(str(shipping_csv_path))

    # 4. 売上集計Excelの作成・出力
    if not valid_df.empty:
        calc_df = valid_df.copy()
        calc_df["数量_数値"] = calc_df["数量"].str.strip().astype(int)
        calc_df["単価_数値"] = calc_df["単価"].str.strip().astype(int)
        calc_df["売上金額"] = calc_df["数量_数値"] * calc_df["単価_数値"]

        # シート1：商品別売上（商品名, 合計数量, 売上金額）
        product_summary_df = (
            calc_df.groupby("商品名", as_index=False, sort=False)
            .agg(
                合計数量=("数量_数値", "sum"),
                売上金額=("売上金額", "sum"),
            )
        )

        # シート2：日別売上（注文日, 注文件数, 売上金額）※注文件数は注文番号のユニーク数
        daily_summary_df = (
            calc_df.groupby("注文日", as_index=False, sort=False)
            .agg(
                注文件数=("注文番号", "nunique"),
                売上金額=("売上金額", "sum"),
            )
        )
    else:
        product_summary_df = pd.DataFrame(columns=["商品名", "合計数量", "売上金額"])
        daily_summary_df = pd.DataFrame(columns=["注文日", "注文件数", "売上金額"])

    sales_excel_path = output_path / f"sales_summary_{timestamp}.xlsx"
    with pd.ExcelWriter(sales_excel_path, engine="openpyxl") as writer:
        product_summary_df.to_excel(writer, sheet_name="商品別売上", index=False)
        daily_summary_df.to_excel(writer, sheet_name="日別売上", index=False)
    output_files.append(str(sales_excel_path))

    # 5. エラー一覧CSVの作成・出力（エラーが1件以上ある場合のみ）
    if error_count > 0:
        error_csv_path = output_path / f"errors_{timestamp}.csv"
        error_df.to_csv(error_csv_path, index=False, encoding="cp932")
        output_files.append(str(error_csv_path))

    return {
        "total_rows": total_rows,
        "valid_rows": valid_count,
        "cancelled_rows": cancelled_count,
        "error_rows": error_count,
        "output_files": output_files,
    }


if __name__ == "__main__":
    sample_file = Path(__file__).parent / "sample_data" / "orders_sample.csv"
    out_dir = Path(__file__).parent / "output"

    result = process_orders([str(sample_file)], str(out_dir))

    print("=== 処理結果サマリー ===")
    print(f"総行数            : {result['total_rows']} 件")
    print(f"正常件数          : {result['valid_rows']} 件")
    print(f"キャンセル除外件数: {result['cancelled_rows']} 件")
    print(f"エラー件数        : {result['error_rows']} 件")
    print("出力ファイル一覧  :")
    for file_path in result.get("output_files", []):
        print(f"  - {file_path}", flush=True)
