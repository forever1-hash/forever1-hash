import os
import sys
import traceback
import pandas as pd
from openpyxl import load_workbook
from openpyxl.styles import Font, PatternFill, Alignment
from datetime import datetime

# ==================== 配置区（可修改） ====================
if getattr(sys, "frozen", False):
    BASE_DIR = os.path.dirname(sys.executable)
else:
    BASE_DIR = os.path.dirname(os.path.abspath(__file__))

INPUT_FOLDER = os.path.join(BASE_DIR, "报表文件夹")
OUTPUT_FILE = os.path.join(BASE_DIR, "合并汇总结果.xlsx")
SUM_COLUMN = "工资"
LOG_FILE = os.path.join(BASE_DIR, "合并日志.txt")
# =========================================================


def write_log(msg):
    with open(LOG_FILE, "a", encoding="utf-8") as f:
        f.write(f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] {msg}\n")
    print(msg)


def merge_excels():
    if not os.path.exists(INPUT_FOLDER):
        write_log(f"❌ 文件夹不存在：{INPUT_FOLDER}")
        sys.exit(1)

    all_files = [
        f for f in os.listdir(INPUT_FOLDER)
        if f.lower().endswith(".xlsx") and not f.startswith("~$")
    ]

    if not all_files:
        write_log("⚠️ 文件夹中没有找到 .xlsx 文件")
        sys.exit(1)

    write_log(f"📂 共找到 {len(all_files)} 个Excel文件，开始处理...")

    df_list = []
    success_files, failed_files = 0, 0
    success_sheets = 0

    for filename in all_files:
        file_path = os.path.join(INPUT_FOLDER, filename)
        try:
            # ---- 校验文件是否损坏 ----
            wb = load_workbook(file_path, read_only=True)
            sheet_names = wb.sheetnames
            wb.close()

            if not sheet_names:
                write_log(f"⚠️ 跳过无Sheet文件：{filename}")
                failed_files += 1
                continue

            # ---- 读取所有 Sheet ----
            sheets = pd.read_excel(file_path, sheet_name=None, engine="openpyxl")

            file_rows = 0
            file_sheets = 0
            for sname, sdf in sheets.items():
                # 跳过完全空白的 Sheet
                if sdf.empty and sdf.dropna(how="all").empty:
                    write_log(f"⏭️ 跳过空Sheet：{filename} / {sname}")
                    continue

                sdf = sdf.dropna(how="all")          # 去掉全空行
                sdf["数据来源"] = f"{filename}（{sname}）"
                df_list.append(sdf)
                file_rows += len(sdf)
                file_sheets += 1
                success_sheets += 1

            if file_sheets == 0:
                write_log(f"⚠️ 文件内无有效数据：{filename}")
                failed_files += 1
            else:
                success_files += 1
                write_log(f"✅ 成功读取：{filename}（{file_sheets} 个Sheet，共 {file_rows} 行）")

        except Exception as e:
            failed_files += 1
            write_log(f"❌ 跳过异常文件：{filename}，原因：{e}")
            write_log(traceback.format_exc())

    if not df_list:
        write_log("❌ 没有任何有效数据，程序退出")
        sys.exit(1)

    total_df = pd.concat(df_list, ignore_index=True)
    write_log(
        f"🔗 合并完成：共 {len(total_df)} 行数据，"
        f"成功文件 {success_files} 个（{success_sheets} 个Sheet），失败文件 {failed_files} 个"
    )
    return total_df


def build_summary(df):
    if SUM_COLUMN not in df.columns:
        write_log(f"⚠️ 表中没有列「{SUM_COLUMN}」，跳过求和计算")
        return None

    df[SUM_COLUMN] = pd.to_numeric(df[SUM_COLUMN], errors="coerce").fillna(0)

    summary = (
        df.groupby("数据来源", as_index=False)[SUM_COLUMN]
        .sum()
        .rename(columns={SUM_COLUMN: f"{SUM_COLUMN}合计"})
    )
    total_row = pd.DataFrame({
        "数据来源": ["【全部合计】"],
        f"{SUM_COLUMN}合计": [summary[f"{SUM_COLUMN}合计"].sum()]
    })
    summary = pd.concat([summary, total_row], ignore_index=True)
    return summary


def save_output(total_df, summary):
    with pd.ExcelWriter(OUTPUT_FILE, engine="openpyxl") as writer:
        total_df.to_excel(writer, sheet_name="总表", index=False)
        if summary is not None:
            summary.to_excel(writer, sheet_name="汇总", index=False)

    wb = load_workbook(OUTPUT_FILE)
    header_fill = PatternFill("solid", fgColor="4472C4")
    header_font = Font(color="FFFFFF", bold=True)

    for ws in wb.worksheets:
        for cell in ws[1]:
            cell.fill = header_fill
            cell.font = header_font
            cell.alignment = Alignment(horizontal="center", vertical="center")

        for col in ws.columns:
            max_len = 8
            letter = col[0].column_letter
            for cell in col:
                if cell.value:
                    max_len = max(max_len, min(len(str(cell.value)), 40))
            ws.column_dimensions[letter].width = max_len + 2

        ws.freeze_panes = "A2"

    wb.save(OUTPUT_FILE)
    write_log(f"💾 结果已保存：{OUTPUT_FILE}")


def main():
    open(LOG_FILE, "w", encoding="utf-8").close()
    try:
        total_df = merge_excels()
        summary = build_summary(total_df)
        save_output(total_df, summary)
        write_log("🎉 全部任务完成！")
    except Exception:
        write_log("💥 程序异常终止：")
        write_log(traceback.format_exc())
        input("按回车键退出...")


if __name__ == "__main__":
    main()