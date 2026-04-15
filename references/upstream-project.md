# Upstream Project

- Repository: `https://github.com/macrochen/pdf_book_download_from_zxxeducn`
- Default branch: `main`
- Core files:
  - `pdf_book_download_from_zxxeducn.py`
  - `textbook_info.py`

# Included Capabilities

- 导出全部教材的基础清单
- 按全局序号下载教材
- 按序号范围批量下载教材
- 按 `book id` 精确下载教材
- 兼容原项目的 `--single`、`--limit`、`--table`、`--item` 模式
- 下载时自动尝试多个 CDN 地址

# Default Outputs

- 教材清单: `~/Downloads/textbook_info.csv`
- PDF 下载目录: `~/Downloads/textbook_download/`
