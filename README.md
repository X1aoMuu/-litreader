# 智能文献阅读助手（Academic Literature Reading Assistant）

《自然语言处理》课程期末项目 · 小组综合实践项目

> **本目录为「智能问答增强版」**：在原有四大功能基础上新增**智能问答（RAG）+ 知识库**，
> 端口与原项目错开（前端 5174 / 后端 8001），两套可同时运行、互不影响。

项目源码仓库：**https://github.com/X1aoMuu/-litreader**

一个基于自然语言处理技术的学术文献阅读辅助系统，提供**文献语义检索**、**智能问答（RAG）**、**关键词提取**、**摘要生成**、**文献推荐**五大核心功能，并包含**知识库管理**、**登录注册**等辅助功能。

---

## 〇、快速开始（验收看这里）

**双击 `start.bat`** —— 自动检查环境 → 后台启动前后端 → 确认端口就绪 → 打开浏览器。

- 前端界面：http://localhost:5174
- 接口文档：http://127.0.0.1:8001/docs
- 演示账号：`demo` / `123456`　　备用：`testuser` / `123456`
- 停止服务：双击 `stop.bat`　　运行日志：`logs\backend.log`、`logs\frontend.log`

> 服务跑在独立后台进程里，启动窗口关掉不影响；环境有问题时先跑
> `python backend\scripts\check_env.py` 看是哪一项不满足。
> 详细的启动方式、演示步骤、答辩问答、常见问题，见 **[验收指南.md](../验收与演示/验收指南.md)**；
> 上台用的演示步骤卡（6 页 Word，可直接打印），见 **[答辩演示步骤.docx](../验收与演示/答辩演示步骤.docx)**；
> 交付物与课程要求逐条对照，见 **[交付清单.md](../验收与演示/交付清单.md)**。

---

## 一、项目简介

本系统面向需要阅读、检索学术文献的师生与科研人员，帮助用户在海量文献中快速定位相关内容、把握文献核心要点、发现关联文献。系统围绕"学术文献阅读"这一统一主题，形成"检索 → 理解 → 扩展"的完整业务闭环。

| 核心功能 | 技术方案 | 说明 |
|---|---|---|
| 文献语义检索 | 语义向量 + TF-IDF 混合检索 | 关键词匹配（IDF 加权）与语义相似度（句子嵌入余弦）融合 |
| **智能问答** | **RAG：向量检索 + 大模型生成 / 抽取式降级** | **问题先检索知识库（文献 + 人工条目），依据检索结果作答并给出引用来源；无 API Key 时自动降级为抽取式问答** |
| 关键词提取 | TF-IDF / TextRank | 词性过滤 + 权重排序，两种算法可对比 |
| 摘要生成 | TextRank / LSA + 大模型生成式 | 抽取式摘要，支持大模型生成式摘要（可选，无 key 自动降级） |
| 文献推荐 | 语义向量余弦相似度 | 为选中文献推荐内容最相近的文献 |

**辅助功能**：**知识库管理**（文献自动入库 + 人工新增/删除条目、实时重建索引、知识库概览）、**文献详情**（检索/推荐结果点开即看标题、分类、年份、来源、关键词、完整摘要与相似文献，可沿相似文献连续阅读）、登录注册（PBKDF2 密码哈希 + token 会话）、**记住账号**（本地记忆最近登录的 4 个账号，下次点一下即可填入，只存用户名不存密码），不计入核心功能数量。

## 二、技术栈

- **前端**：Vue 3 + Element Plus + Vite + Axios
- **后端**：Python FastAPI + Uvicorn
- **NLP**：jieba（分词/词性标注）、scikit-learn（TF-IDF/SVD/TextRank）、sentence-transformers（语义向量）
- **数据库**：MySQL 8.x（文献元数据、用户、会话 token）

## 三、项目结构

```
litreader/
├── backend/                    # 后端
│   ├── app/
│   │   ├── main.py             # FastAPI 入口
│   │   ├── core/
│   │   │   ├── config.py       # 配置（数据库连接、LLM API 等）
│   │   │   └── database.py     # 数据库连接与建表
│   │   ├── models/
│   │   │   └── schemas.py      # Pydantic 请求/响应模型
│   │   ├── services/
│   │   │   ├── preprocess.py   # 分词、词性过滤、自定义词典
│   │   │   ├── index_service.py# TF-IDF 索引、检索、关键词、推荐
│   │   │   ├── vector_service.py # 语义向量检索（sentence-transformers）
│   │   │   ├── kb_service.py   # 知识库：知识块组装、向量索引、混合召回
│   │   │   ├── qa_service.py   # 智能问答：RAG 提示词、大模型生成、抽取式降级
│   │   │   ├── summarizer.py   # 抽取式摘要（TextRank/LSA）
│   │   │   ├── llm_summary.py  # 生成式摘要（大模型 API，可选）
│   │   │   └── auth_service.py # 用户认证（注册/登录/token）
│   │   └── api/
│   │       ├── routes.py       # 核心功能 API 路由
│   │       ├── qa.py           # 智能问答 + 知识库 API 路由
│   │       └── auth.py         # 认证 API 路由
│   ├── scripts/
│   │   ├── import_data.py      # 导入文献数据
│   │   ├── test_api.py         # 系统测试脚本（32 项）
│   │   ├── test_qa_api.py      # 智能问答与知识库测试脚本（20 项）
│   │   ├── capture_screenshots.py # 运行截图脚本
│   │   └── capture_code.py     # 代码截图脚本
│   ├── data/
│   │   ├── generate_papers.py  # 生成示例语料
│   │   ├── papers.csv          # 示例文献数据
│   │   ├── stopwords.txt       # 停用词表
│   │   ├── doc_vectors.npz     # 语义向量缓存（首次运行自动生成）
│   │   └── kb_vectors.npz      # 知识库向量缓存（知识库变更后自动重建）
│   └── requirements.txt        # Python 依赖
└── frontend/                   # 前端
    ├── src/
    │   ├── main.js
    │   ├── App.vue             # 主界面（登录守卫 + 五个功能页签）
    │   ├── api.js              # 后端 API 封装（含 token 注入）
    │   └── components/
    │       ├── LoginView.vue   # 登录/注册页
    │       ├── SearchView.vue  # 检索页
    │       ├── QaView.vue      # 智能问答页（对话 + 知识库面板）
    │       ├── KeywordView.vue # 关键词页
    │       ├── SummaryView.vue # 摘要页
    │       ├── RecommendView.vue # 推荐页
    │       └── DocDetailDrawer.vue # 文献详情抽屉（检索/问答/推荐共用）
    └── package.json
```

## 四、环境要求

- Python 3.9+（本项目在 3.13 测试通过）
- Node.js 16+（本项目在 22 测试通过）
- MySQL 5.7+ / 8.x

## 五、安装与启动

### 1. 数据库准备

确保本机 MySQL 已启动。默认配置如下（可在 `backend/app/core/config.py` 或环境变量中修改）：

```
host: 127.0.0.1
port: 3306
user: root
password: 123456
database: litreader
```

可通过环境变量覆盖：

```bash
export LITREADER_DB_HOST=127.0.0.1
export LITREADER_DB_USER=root
export LITREADER_DB_PASSWORD=你的密码
export LITREADER_DB_NAME=litreader
```

### 2. 后端启动

```bash
cd backend
pip install -r requirements.txt

# 生成示例语料并导入数据库（自动建库建表）
python data/generate_papers.py
python -m scripts.import_data

# 启动后端服务
python -m uvicorn app.main:app --host 127.0.0.1 --port 8001
```

启动后访问 `http://127.0.0.1:8001/docs` 可查看 API 文档。

> **关于语义向量模型**：检索功能默认使用 `shibing624/text2vec-base-chinese`（768 维中文语义向量模型）。首次运行时若本地无缓存，会从国内镜像（hf-mirror.com）下载约 400MB 模型；下载完成后缓存在本地，之后秒级加载。若网络受限无法下载，系统会自动降级为纯 TF-IDF 检索，功能不受影响。

### 3. 前端启动

```bash
cd frontend
npm install
npm run dev
```

浏览器访问 `http://localhost:5174`，先注册账号登录后即可使用。

## 六、API 接口说明

### 核心功能

| 方法 | 路径 | 功能 | 关键参数 |
|---|---|---|---|
| POST | `/api/search` | 文献检索 | `query`, `mode`(hybrid/semantic/keyword), `top_k` |
| POST | `/api/keywords` | 关键词提取 | `text`, `method`(tfidf/textrank/both), `top_k` |
| POST | `/api/summary` | 摘要生成 | `text`, `method`(textrank/lsa/abstractive), `num_sentences` |
| POST | `/api/recommend` | 文献推荐 | `doc_id`, `top_k` |
| GET | `/api/documents` | 文献列表 | `limit`, `offset` |
| GET | `/api/documents/{id}` | 文献详情 | `related_k`（附带几篇相似文献，0-20，默认 5） |

### 智能问答与知识库

| 方法 | 路径 | 功能 | 说明 |
|---|---|---|---|
| POST | `/api/qa/ask` | 知识库问答（RAG） | `question`, `top_k`(1-8)；返回 `answer` + `citations` + `mode`(generative/extractive/no-context) |
| GET | `/api/qa/history` | 最近问答记录 | `limit`(1-50)，只返回当前用户 |
| GET | `/api/kb` | 知识条目列表 | `keyword`, `limit`, `offset` |
| POST | `/api/kb` | 新增知识条目 | `title`, `content`, `tags`；入库后立即进入索引 |
| DELETE | `/api/kb/{id}` | 删除知识条目 | 不存在返回 404 |
| POST | `/api/kb/rebuild` | 重建知识库索引 | 强制重新编码全部知识块 |
| GET | `/api/kb/stats` | 知识库概览 | 文献数 / 条目数 / 知识块数 / 问答数 / 语义索引状态 |

> 以上接口均需 `Authorization: Bearer <token>`，未登录返回 401。

### 用户认证

| 方法 | 路径 | 功能 | 说明 |
|---|---|---|---|
| POST | `/api/auth/register` | 注册 | `username`, `password`, `nickname` |
| POST | `/api/auth/login` | 登录 | 返回 `token` |
| POST | `/api/auth/logout` | 注销 | 需 `Authorization: Bearer <token>` |
| GET | `/api/auth/me` | 获取当前用户 | 需 token |
| GET | `/api/health` | 健康检查 | - |

## 七、系统测试

后端启动后，运行测试脚本：

```bash
cd backend
python scripts/test_api.py
```

测试覆盖**登录注册 + 四大核心功能**的**正常输入、异常输入（空文本、非法参数、错误密码）与边界输入（超范围参数、无匹配词、句数超原文等）**，共 32 个测试用例。

智能问答与知识库另有独立测试脚本：

```bash
cd backend
python scripts/test_qa_api.py
```

覆盖 **20 个用例**：问答正常/异常/边界（未登录 401、空问题 422、top_k 超范围 422、知识库无相关内容降级）、知识库增删查（重复标题 400、标题过短 422）、**新增条目后问答立即命中 Top1、删除后不再命中**（验证 RAG 闭环），以及索引重建与问答历史。脚本会自建并清理测试条目，不污染数据库。

## 八、数据说明

- **数据来源**：`backend/data/papers.csv`，为课程演示用途构造的 39 条中文学术论文示例（标题 + 摘要 + 关键词 + 学科分类 + 年份），覆盖自然语言处理、计算机视觉、机器学习、数据挖掘等方向。
- **数据结构**：
  - `documents` 表：文献元数据（id、title、abstract、keywords、category、publish_year）
  - `users` 表：用户（id、username、password_hash、nickname）
  - `auth_tokens` 表：登录会话（token、user_id、expires_at）
  - `query_log` 表：检索日志（query_text、result_ids、created_at）
  - `kb_entries` 表：人工知识条目（id、title、content、tags、created_by、created_at）
  - `qa_history` 表：问答历史（question、answer、citations、mode、elapsed_ms、created_by）
- **知识库构成**：39 篇文献（每篇一个知识块）+ 人工条目（按 400 字切块），合计 39 个知识块起步，新增条目后自动并入索引。
- **使用权限**：示例数据为教学用途，实际部署时可替换为 CNKI 题录或 arXiv 摘要等真实数据。

## 九、注意事项

- **摘要功能**：默认使用本地抽取式（TextRank/LSA），无需外部依赖。若需生成式摘要，可在环境变量配置大模型 API（OpenAI 兼容协议，如通义千问/DeepSeek）：

  ```bash
  export LITREADER_LLM_API_KEY=你的key
  export LITREADER_LLM_API_BASE=https://dashscope.aliyuncs.com/compatible-mode/v1
  export LITREADER_LLM_MODEL=qwen-plus
  ```

  未配置 key 时，`abstractive` 方法自动降级为抽取式摘要。

- **智能问答（RAG）**：链路为「问题 → 混合检索知识块 → 组装上下文 → 生成/抽取作答 → 附引用」。两条路径自动切换：
  - 配置了 `LITREADER_LLM_API_KEY`：调用大模型，提示词要求"只依据资料作答、用 [编号] 标注来源"，抑制幻觉；
  - 未配置或调用失败：退化为抽取式问答，从知识块中挑与问题最相关的原文句子组成要点，答案完全可追溯。
  
  相关性阈值经过实测标定（相关 0.68+、间接相关 0.53~0.58、术语相近但领域无关 0.38~0.41、日常无关 ~0.18）：低于 0.30 直接判为未命中，0.30~0.50 仍作答但明确提示"没有直接相关的资料"，避免"什么都能答"。

- **知识库缓存**：知识块向量缓存在 `backend/data/kb_vectors.npz`，用知识块签名校验，条目增删后自动重建，无需手动清缓存。

- **密码安全**：密码使用 PBKDF2-HMAC-SHA256 加盐哈希存储，不保存明文。
- **语义向量缓存**：文献语义向量缓存于 `backend/data/doc_vectors.npz`，首次构建后重启服务可秒级加载。
- **停用词表**：支持 UTF-8 与 GBK 编码自动识别。
