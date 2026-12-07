# seogeo-dataforseo（全局工具）

DataForSEO 的 MCP 服务 + CLI，供任意 Agent / 工作台调用。

定位：**通用数据工具**（不绑定 SEO·GEO 或任何单一业务台）。调用方自行组合：
关键词量级、难度、意图、SERP、竞品词、域名排名概览、外链摘要、LLM Mentions（AI Overview / ChatGPT）等。

## 凭据（交付时只换这个文件）

```
C:\scripts\seogeo-auth-config\dataforseo_conf.json
```

| 字段 | 说明 |
|---|---|
| `API_login` / `API_password` | DataForSEO 账号 |
| `Base64_format` | 可选，预生成的 `login:password` Base64（存在则优先用） |

也可用环境变量 `SEOGEO_AUTH_DIR` 指向别的目录（一台机器多套账号时有用）。
**代码里不含任何密钥**，交付客户时替换该 json 即可。

## 自检

```powershell
& 'C:\Users\Administrator\AppData\Local\Python\pythoncore-3.14-64\python.exe' C:\scripts\seogeo-dataforseo\server.py check
```

返回 `balance_usd` 即为可用。

## CLI

```powershell
python server.py list
python server.py dfs_keyword_ideas   --json "{\"keyword\":\"nail lamp\",\"location\":\"United States\"}"
python server.py dfs_keyword_difficulty --json "{\"keywords\":[\"uv nail lamp\",\"gel nail lamp\"]}"
python server.py dfs_search_intent   --json "{\"keywords\":[\"oem nail lamp\",\"nail lamp wholesale\"]}"
python server.py dfs_serp_google     --json "{\"keyword\":\"uv nail lamp\",\"depth\":10}"
python server.py dfs_serp_google_ai  --args-file args.json
python server.py dfs_domain_rank_overview --json "{\"domain\":\"sunuv.com\"}"
python server.py dfs_backlinks_summary --json "{\"domain\":\"sunuv.com\"}"
python server.py dfs_llm_mentions_search --json "{\"domain\":\"sunuv.com\",\"platform\":\"google\",\"limit\":10}"
python server.py dfs_llm_mentions_metrics --json "{\"domain\":\"sunuv.com\",\"platform\":\"google\"}"
python server.py dfs_ranked_keywords --json "{\"domain\":\"sunuv.com\",\"limit\":100}"
python server.py dfs_serp_competitors --json "{\"keywords\":[\"uv nail lamp\",\"gel nail lamp\"]}"
```

## 工具一览（通用）

| 工具 | 用途 |
|---|---|
| `dfs_account` | 余额 / 登录 |
| `dfs_serp_google` | Google 自然 SERP |
| `dfs_serp_google_ai` | SERP + AI Overview |
| `dfs_keyword_ideas` / `dfs_keyword_difficulty` / `dfs_search_intent` / `dfs_bulk_search_volume` | 词库与意图 |
| `dfs_ranked_keywords` / `dfs_serp_competitors` | 域名词库 / SERP 竞品 |
| `dfs_domain_rank_overview` | 域名排名与流量概览 |
| `dfs_backlinks_summary` | 外链摘要 |
| `dfs_llm_mentions_search` / `dfs_llm_mentions_metrics` / `dfs_llm_mentions_top_domains` | AI 提及、高频引用域名与页面 |
| `dfs_ai_keyword_volume` | AI 搜索关键词热度与月度趋势 |
| `dfs_llm_responses_live` | ChatGPT / Claude / Gemini / Perplexity 联网实时回答与引用 |
| `dfs_llm_scraper_live` | ChatGPT / Gemini 消费者端真实界面抓取 |

## MCP 挂载

```yaml
- id: mcp-seogeo-dataforseo
  name: "@deepseek-ai/dsh-mcp-client"
  config:
    serverName: seogeo_dataforseo
    transport: stdio
    command: "C:/Users/Administrator/AppData/Local/Python/pythoncore-3.14-64/python.exe"
    args: ["C:/scripts/seogeo-dataforseo/server.py"]
    cwd: "C:/scripts/seogeo-dataforseo"
    failOnStartupError: false
    toolCallTimeoutMs: 180000
```

## 计费

每个接口按次扣费（SERP live ~$0.002/次，Labs 接口各自不同）。跑批量前先 `check` 看余额。

## Windows PowerShell 注意

PowerShell 调原生程序会吃掉内层双引号，`--json '{"a":"b"}'` 常失败。三种可靠写法：

```powershell
# 1) 用简单参数（推荐）
python server.py dfs_search_intent --keywords "oem nail lamp,gel nail lamp"

# 2) 用参数文件
python server.py dfs_serp_google --args-file args.json

# 3) 转义内层引号
python server.py dfs_keyword_difficulty --json '{\"keywords\":[\"uv nail lamp\"]}'
```
