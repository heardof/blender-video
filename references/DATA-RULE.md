# 数据核实规则（内容闸门）

## 硬性纪律

1. **所有数字必须来自机构官方原文**，禁止"据统计""研究发现"这类模糊归因
2. **未核实一律留占位**（琥珀黄"数据待填入"框），绝不编造
3. **标注四要素**：机构 + 报告名 + 年份 + 发布日
4. **口径不可混用**：攻击次数 ≠ 受害人数 ≠ 损失金额
5. **片尾固定字幕**：「数据来源见片尾，年份以报告原文为准」

## 核实流程（AI 执行）

```
1. web_fetch 机构官网报告页（如 https://www.verizon.com/business/resources/reports/dbir/）
2. 找到 PDF 直链，curl 下载到 research/
3. Python + PyMuPDF 提取文本：import fitz; doc=fitz.open(pdf); page.get_text()
4. grep 关键词定位数字，打印上下文 3 行确认口径
5. 写入 research-data.ts：{ value, context, org, report, year, published, url, caveat }
```

## 常见权威源

| 领域 | 机构 | 报告页 |
|---|---|---|
| 数据泄露 | Verizon | https://www.verizon.com/business/resources/reports/dbir/ |
| （示例：由领域专家按主题填写官方数据源） | 机构官方原文 | 待核实网址 |
| 安全趋势 | 各类 | 官方年报/白皮书 |

## 避坑

- PDF 用 PyMuPDF（pymupdf），别用 pypdf/pdfplumber（可能没装）
- 部分官网是 Cloudflare（如 three.js.dev），按 `config/theme.json.step4_素材.noCloudflareUrls` 排除
- 数字ing具体值前，必须在原文上下文里确认口径，不能只看摘要页的宣传数字
