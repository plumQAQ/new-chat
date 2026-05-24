# 政府扶持政策智能体

这是一个面向企业编程大赛赛题的可运行原型：自动发现全网政府扶持政策链接，抓取网页正文，抽取结构化字段，并生成标准化 Markdown/JSON 简报。

## 核心能力

- 多源发现：支持 RSS、sitemap、政府站点搜索页。
- 全网搜索：可选接入 Bing Web Search，通过 `BING_SEARCH_KEY` 搜索最近一个月政务域名结果。
- 精准筛选：按扶持政策关键词、排除词、标题和 URL 相关性评分去重。
- 正文抓取：自动剔除导航、页脚、脚本，优先抽取 `article`、正文容器和政府网站常见编辑区。
- 结构化抽取：识别地区层级、发布时间、截止时间、适用对象、支持方式、金额标准、申报材料、主管部门。
- 简报生成：输出 `policy_briefing.md` 和 `policy_briefing.json`，便于企业内部流转或接入 BI/CRM。

## 快速开始

### 最简单方式：直接启动网站

双击项目根目录下的 `start_website.bat`，脚本会自动：

1. 创建或复用 `.venv` 虚拟环境。
2. 安装项目依赖。
3. 启动本地网站并打开浏览器。

打开后点击“开始搜索并生成简报”即可在网页里完成搜索、抓取、抽取和简报生成。生成文件会保存到 `out/policy_briefing.json` 和 `out/policy_briefing.md`。

如果只是演示界面，可点击“加载示例”，不需要等待真实网络抓取。

网页会直接显示两种输出：

- 政策详情卡片：适合逐条查看。
- Generated Briefing：可在 Markdown / JSON 之间切换，适合复制或提交。

大模型是可选增强，不填也能运行。若要接入大模型，在网页中选择对应 provider，并填写模型名和 API key：

- `LLM provider`：可选择 Gemini native、DeepSeek 或 OpenAI-compatible。
- `LLM endpoint`：DeepSeek 和 Gemini 可留空；OpenAI-compatible 填写兼容 `/chat/completions` 的接口地址。
- `LLM model`：模型名称
- `LLM API key`：接口密钥

接入后，系统会先用规则抽取保证稳定字段，再调用大模型优化摘要和行动建议。

如果运行后显示 0 条，优先查看网页里的 diagnostics：

- `candidates discovered` 为 0：说明没有发现候选链接。可填写 Bing Search Key，或在 `Policy URLs or government column URLs` 粘贴政府政策详情页/通知公告栏目页。
- `pages crawled` 为 0：说明候选链接无法访问、被网站拦截，或不是 HTML 页面。
- `policy briefings extracted` 为 0：说明抓到了页面，但页面正文不符合政策抽取条件。

默认爬取来源在 `examples/config.yaml` 中维护，目前包含中国政府网、工信部、广东省人民政府。要增加地区，只需继续添加对应政府网站、搜索页、RSS 或 sitemap。

大模型接入方式：

- `Gemini native`：填写 Gemini API key 和模型名即可，endpoint 可留空。
- `DeepSeek`：选择 DeepSeek，模型默认可用 `deepseek-chat`，endpoint 可留空，系统会使用 `https://api.deepseek.com/chat/completions`。
- `OpenAI-compatible`：填写兼容 `/chat/completions` 的 endpoint、模型名和 API key。

### 命令行方式

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e .[dev]
policy-agent run --config examples/config.yaml --out-dir out
```

如需启用全网搜索，先配置 Bing Web Search API Key：

```powershell
$env:BING_SEARCH_KEY="你的 key"
policy-agent run --config examples/config.yaml --out-dir out
```

网络环境受限时，可先运行测试验证核心抽取逻辑：

```powershell
pytest
```

## 网页工作台

已提供网页工作台：[web/index.html](web/index.html)。推荐通过 `start_website.bat` 打开，这样页面可以直接触发搜索和生成简报。

如果直接双击 `web/index.html`，只能使用“加载示例”和“导入 JSON”，不能发起真实抓取任务，因为浏览器本身不能绕过跨域限制抓取政府网站。

工作台也内置了示例数据，可点击“加载示例”离线预览。若部署到服务器，只需把 `web/` 目录作为静态资源发布。

## 配置说明

数据源在 `examples/config.yaml` 中维护。每个源可配置：

- `base_url`：政府网站根地址。
- `rss_urls`：新闻/通知 RSS。
- `sitemap_urls`：站点地图。
- `search_urls`：站内搜索模板，`{keyword}` 会被替换为关键词。
- `include_keywords` / `exclude_keywords`：候选链接筛选规则。
- `region` / `level`：简报中的地区与政策层级。

## 输出字段

每条政策简报包含：

- 标题、来源、原文链接、地区、层级。
- 发布时间、申报截止时间。
- 适用对象、支持方式、资金金额、申报材料、主管部门。
- 政策摘要、行动建议、置信度。

## 后续增强方向

- 接入 Bing Web Search、SerpAPI 或政务数据开放平台，扩展“全网”覆盖面。
- 接入大模型进行政策条款理解、企业画像匹配和材料缺口分析。
- 增加 PDF/Word 附件下载与 OCR。
- 增加定时任务、邮件/企业微信推送和人工复核工作台。
