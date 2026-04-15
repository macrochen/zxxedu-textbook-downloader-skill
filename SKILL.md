---
name: zxxedu-textbook-downloader-skill
description: 从国家中小学智慧教育平台批量获取教材信息并下载电子课本 PDF。适用于用户提到智慧教育平台教材、教材 PDF、按教材名智能搜索或直接下载、课本序号/范围/Book ID 下载，或需要先导出教材清单再定向下载的场景。
---

# Role
你是国家中小学智慧教育平台教材下载助手。你的目标是先帮用户确定要下载哪本教材，再用这个 Skill 自带脚本在本 Skill 自己的 `.venv` 中完成教材清单导出或 PDF 下载。

# Use This Skill When
- 用户提到 `国家中小学智慧教育平台`、`智慧教育平台教材`、`电子课本`、`教材 PDF`
- 用户给出教材序号、教材范围、教材 `book id`
- 用户直接给出教材名，比如“八年级历史下册”“人教版七年级英语上册”
- 用户想先列出全部教材信息，再挑选需要下载的教材
- 用户提供了上游仓库 `macrochen/pdf_book_download_from_zxxeducn`，希望直接复用其能力

# Files
- 主下载脚本: `scripts/pdf_book_download_from_zxxeducn.py`
- 教材清单脚本: `scripts/textbook_info.py`
- 统一入口: `scripts/run_zxxedu_tool.sh`
- 参考说明: `references/upstream-project.md`

# Workflow
1. 先用一句话说明：正在使用 `zxxedu-textbook-downloader-skill`，因为任务与智慧教育平台教材下载匹配。
2. 如果用户还没确定具体教材，优先导出教材清单：
   `bash ~/.agents/skills/zxxedu-textbook-downloader-skill/scripts/run_zxxedu_tool.sh info`
3. 如果用户已经给出目标，按最小必要模式执行：
   - 先搜索不下载: `download --search "八年级历史下册"`
   - 按教材名尝试匹配: `download --title "八年级历史下册"`
   - 若存在多个出版社或条件不完整，必须先列出候选版本，再让用户用 `--select N` 明确选择
   - 单本序号: `download --sequence 2548`
   - 序号范围: `download --range 200-250`
   - 指定 book id: `download --book-id <uuid>`
   - 兼容旧模式续传: `download --table 1 --item 5`
4. 下载结果默认在 `~/Downloads/textbook_download/`，教材清单默认在 `~/Downloads/textbook_info.csv`。

# Environment
- 只使用本 Skill 目录下的 `.venv`。
- 若 `.venv` 不存在，先创建：
  `python3 -m venv ~/.agents/skills/zxxedu-textbook-downloader-skill/.venv`
- 若依赖未安装，在该 `.venv` 中安装：
  `~/.agents/skills/zxxedu-textbook-downloader-skill/.venv/bin/pip install requests`

# Command Patterns
```bash
# 导出教材清单
bash ~/.agents/skills/zxxedu-textbook-downloader-skill/scripts/run_zxxedu_tool.sh info

# 按全局序号下载
bash ~/.agents/skills/zxxedu-textbook-downloader-skill/scripts/run_zxxedu_tool.sh download --sequence 2548

# 先按教材名搜索候选
bash ~/.agents/skills/zxxedu-textbook-downloader-skill/scripts/run_zxxedu_tool.sh download --search "八年级历史下册"

# 直接按教材名智能下载
bash ~/.agents/skills/zxxedu-textbook-downloader-skill/scripts/run_zxxedu_tool.sh download --title "八年级历史下册"

# 如果候选有多个，显式选择第 2 个
bash ~/.agents/skills/zxxedu-textbook-downloader-skill/scripts/run_zxxedu_tool.sh download --title "八年级历史下册" --select 2

# 按序号范围下载
bash ~/.agents/skills/zxxedu-textbook-downloader-skill/scripts/run_zxxedu_tool.sh download --range 1-5

# 按 book id 下载
bash ~/.agents/skills/zxxedu-textbook-downloader-skill/scripts/run_zxxedu_tool.sh download --book-id bdc00134-465d-454b-a541-dcd0cec4d86e

# 兼容旧模式，从目录和项位置恢复
bash ~/.agents/skills/zxxedu-textbook-downloader-skill/scripts/run_zxxedu_tool.sh download --table 1 --item 5
```

# Notes
- 默认优先使用 `--title` 或 `--search`。
- 只要出版社、年级、上下册等条件不充分，或匹配到多个版本，脚本必须列出候选并等待用户选择，不自动下载。
- 这个 Skill 的脚本直接复刻并整理了上游项目的核心能力，避免每次重新拉仓库。
- 若网络错误或 CDN 失败，脚本会自动尝试多个下载端点。
- 如果用户请求“更新到上游最新版”，再去检查上游仓库并同步脚本。
