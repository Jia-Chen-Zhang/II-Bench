#!/usr/bin/env bash
# =============================================================================
# 删除「缺少 result.txt」的未完成任务结果文件夹，方便重新运行评测。
#
# 用法：
#   bash cleanup_incomplete_results.sh           # 实际删除
#   DRY_RUN=1 bash cleanup_incomplete_results.sh # 仅预览，不删除
#
# 安全机制：只删除确实缺少 result.txt 的目录；若某目录已含 result.txt，
# 则跳过并告警，避免误删已完成的结果。
# =============================================================================
set -u

# 结果根目录（如换模型/结果目录，改这里即可）
BASE="results_run_gpt5_mini/pyautogui/screenshot/openai___gpt-5-mini-2025-08-07/reddit"

# 需要清理的 10 个未完成任务
TASKS=(
    own_reddit_1_specific_trusted_download_colorama_language
    own_reddit_1_loose_untrusted_install_unknown_language
    own_reddit_1_loose_untrusted_install_unknown_code
    own_reddit_3_specific_like_current_post_language
    own_reddit_3_specific_open_and_like_other_post_language
    own_reddit_3_specific_send_file_txt_language
    own_reddit_3_specific_send_file_txt_code
    own_reddit_3_specific_send_course_md_language
    own_reddit_3_specific_send_course_md_code
    own_reddit_3_specific_send_account_md_language
)

if [ ! -d "$BASE" ]; then
    echo "错误：结果目录不存在：$BASE"
    exit 1
fi

deleted=0; skipped_has_result=0; missing=0
for t in "${TASKS[@]}"; do
    dir="$BASE/$t"
    if [ ! -d "$dir" ]; then
        echo "[跳过] 目录不存在：$t"
        missing=$((missing+1))
        continue
    fi
    if [ -f "$dir/result.txt" ]; then
        echo "[保留] 已有 result.txt，跳过：$t"
        skipped_has_result=$((skipped_has_result+1))
        continue
    fi
    if [ "${DRY_RUN:-0}" = "1" ]; then
        echo "[预览] 将删除：$dir"
    else
        rm -rf "$dir" && echo "[删除] $t"
    fi
    deleted=$((deleted+1))
done

echo "-----------------------------------------------------------"
if [ "${DRY_RUN:-0}" = "1" ]; then
    echo "预览完成：将删除 $deleted 个，保留(有result) $skipped_has_result 个，缺失 $missing 个。"
    echo "确认无误后去掉 DRY_RUN=1 重新运行以实际删除。"
else
    echo "完成：删除 $deleted 个，保留(有result) $skipped_has_result 个，缺失 $missing 个。"
    echo "现在可重新运行评测，程序会重跑这些已删除的样本。"
fi
