# 2026-09-24 引文身份核对

`verify_citations.py` 未能跑完：OpenAlex 返回 429，`Retry-After: 24002` 秒，免费剩余额度为零。已停止该进程，不能宣称通过其自动撤稿核查。下列是**原站标题/ID 身份核对**，不是撤稿状态证明。

| 来源 | 核对的标识符 | 原站结果 |
|---|---|---|
| arXiv `citation_title` | `2606.04095`, `2503.22828`, `2608.05169`, `2605.27878`, `2601.09609`, `2408.07055` | 六页 HTTP 200，标题与本目录 PDF 原文及 `refs.json` 相符 |
| Crossref `works/{doi}` | `10.18653/v1/2025.naacl-long.63`, `10.18653/v1/2026.eacl-long.362`, `10.18653/v1/2024.findings-acl.297` | 三个 DOI 标题与 `refs.json` 相符 |
| Crossref `works/{doi}` | `10.1145/3772318.3791276`, `10.18653/v1/2026.findings-acl.410`, `10.1162/tacl_a_00638` | 三个 DOI 标题与 `refs.json` 相符；ACM 元数据使用 `High Quality Books`，以此为准 |

网络额度恢复后，可重新运行 `verify_citations.py --input refs.json`；在得到 exit 0 前，只报告“原站身份已人工核对，自动撤稿检查未完成”。
