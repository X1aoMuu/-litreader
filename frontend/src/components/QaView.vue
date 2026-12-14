<script setup>
import { ref, reactive, computed, onMounted, onBeforeUnmount, nextTick } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import api from '../api'
import DocDetailDrawer from './DocDetailDrawer.vue'

// ---------- 问答区 ----------
const input = ref('')
const topK = ref(3)
const loading = ref(false)
const phase = ref('')
const messages = ref([])
const scrollRef = ref(null)
let typeTimers = []

const examples = [
  '什么是注意力机制？它解决了什么问题？',
  '预训练语言模型有哪些代表？各自优缺点是什么？',
  '文本摘要主要有哪几类方法？',
  '深度学习在图像分类上的效果如何？',
]

const lastMode = computed(() => {
  for (let i = messages.value.length - 1; i >= 0; i--) {
    const m = messages.value[i]
    if (m.role === 'assistant' && m.mode) return m
  }
  return null
})

const modeText = computed(() => {
  const m = lastMode.value
  if (!m) return ''
  if (m.mode === 'generative') return `生成式回答 · ${m.model}`
  if (m.mode === 'extractive') return '抽取式回答 · 本地知识库'
  return '未命中知识库'
})

const modeType = computed(() => {
  const m = lastMode.value
  if (!m) return 'info'
  if (m.mode === 'generative') return 'success'
  if (m.mode === 'extractive') return 'warning'
  return 'info'
})

function paragraphs(text) {
  return (text || '').split(/\n+/).map((s) => s.trim()).filter(Boolean)
}

function scrollBottom() {
  nextTick(() => {
    const el = scrollRef.value
    if (el) el.scrollTop = el.scrollHeight
  })
}

// 逐字显示，模拟流式输出（答案本身是一次性返回的）
function typewrite(index) {
  const msg = messages.value[index]
  const full = msg.full || ''
  msg.text = ''
  let i = 0
  const step = Math.max(2, Math.ceil(full.length / 80))
  const timer = setInterval(() => {
    i += step
    msg.text = full.slice(0, i)
    scrollBottom()
    if (i >= full.length) {
      clearInterval(timer)
      typeTimers = typeTimers.filter((t) => t !== timer)
    }
  }, 20)
  typeTimers.push(timer)
}

async function send(preset) {
  const fromChip = typeof preset === 'string'
  const question = (fromChip ? preset : input.value).trim()
  if (!question || loading.value) return
  if (!fromChip) input.value = ''

  messages.value.push({ role: 'user', text: question })
  scrollBottom()

  loading.value = true
  phase.value = '正在检索知识库…'
  const phaseTimer = setTimeout(() => { phase.value = '正在组织回答…' }, 600)

  try {
    const res = await api.askQa({ question, top_k: topK.value })
    const idx = messages.value.push({
      role: 'assistant',
      text: '',
      full: res.answer,
      citations: res.citations || [],
      mode: res.mode,
      model: res.model,
      elapsed: res.elapsed_ms,
      used: res.used_chunks,
    }) - 1
    typewrite(idx)
    loadStats()
  } catch (e) {
    messages.value.push({
      role: 'assistant',
      text: '请求失败：' + e.message,
      error: true,
    })
  } finally {
    clearTimeout(phaseTimer)
    loading.value = false
    scrollBottom()
  }
}

function resetChat() {
  typeTimers.forEach(clearInterval)
  typeTimers = []
  messages.value = []
}

onBeforeUnmount(() => typeTimers.forEach(clearInterval))

// ---------- 引用与文献详情 ----------
const drawerVisible = ref(false)
const detailId = ref(null)
const detailScore = ref(null)

function openCitation(c) {
  if (c.source_type !== 'paper') return
  detailId.value = c.ref_id
  detailScore.value = c.score
  drawerVisible.value = true
}

function onSwitch(id) {
  detailId.value = id
  detailScore.value = null
}

// ---------- 知识库管理 ----------
const stats = ref({ paper_count: 0, entry_count: 0, chunk_count: 0, qa_count: 0, semantic_ready: false })
const entries = ref([])
const kbTotal = ref(0)
const page = ref(1)
const pageSize = 5
const keyword = ref('')
const rebuilding = ref(false)

const addVisible = ref(false)
const saving = ref(false)
const form = reactive({ title: '', content: '', tags: '' })

const splitTags = (s) => (s || '').split(/[;；]/).map((x) => x.trim()).filter(Boolean)

async function loadStats() {
  try {
    stats.value = await api.kbStats()
  } catch {
    // 概览加载失败不打断主流程
  }
}

async function loadEntries() {
  try {
    const res = await api.listKb({
      keyword: keyword.value,
      limit: pageSize,
      offset: (page.value - 1) * pageSize,
    })
    entries.value = res.entries
    kbTotal.value = res.total
  } catch (e) {
    ElMessage.error(e.message)
  }
}

function searchEntries() {
  page.value = 1
  loadEntries()
}

function openAdd() {
  form.title = ''
  form.content = ''
  form.tags = ''
  addVisible.value = true
}

async function submitEntry() {
  if (form.title.trim().length < 2) {
    ElMessage.warning('标题至少 2 个字')
    return
  }
  if (form.content.trim().length < 5) {
    ElMessage.warning('内容至少 5 个字')
    return
  }
  saving.value = true
  try {
    await api.addKb({ ...form })
    ElMessage.success('已加入知识库')
    addVisible.value = false
    await loadEntries()
    await loadStats()
  } catch (e) {
    ElMessage.error(e.message)
  } finally {
    saving.value = false
  }
}

async function removeEntry(entry) {
  try {
    await ElMessageBox.confirm(`删除知识条目「${entry.title}」？`, '提示', {
      confirmButtonText: '删除',
      cancelButtonText: '取消',
      type: 'warning',
    })
  } catch {
    return
  }
  try {
    await api.deleteKb(entry.id)
    ElMessage.success('已删除')
    if (entries.value.length === 1 && page.value > 1) page.value -= 1
    await loadEntries()
    await loadStats()
  } catch (e) {
    ElMessage.error(e.message)
  }
}

async function rebuild() {
  rebuilding.value = true
  try {
    const r = await api.rebuildKb()
    ElMessage.success(`索引已重建：${r.chunk_count} 个知识块`)
    await loadStats()
  } catch (e) {
    ElMessage.error(e.message)
  } finally {
    rebuilding.value = false
  }
}

onMounted(() => {
  loadStats()
  loadEntries()
})
</script>

<template>
  <div class="qa-view">
    <div class="qa-layout">
      <!-- 左：对话 -->
      <section class="panel chat-panel">
        <div class="chat-head">
          <div>
            <h3 class="panel-title"><el-icon><ChatDotRound /></el-icon> 智能问答（RAG）</h3>
            <p class="panel-desc">
              问题先检索知识库（{{ stats.chunk_count }} 个知识块：文献库 + 人工条目），
              再依据检索到的资料作答，答案附引用来源，可追溯、不臆造。
            </p>
          </div>
          <div class="head-right">
            <el-tag v-if="modeText" size="small" :type="modeType" effect="light">{{ modeText }}</el-tag>
            <el-button v-if="messages.length" link size="small" @click="resetChat">清空对话</el-button>
          </div>
        </div>

        <div ref="scrollRef" class="chat-scroll">
          <div v-if="!messages.length" class="welcome">
            <el-icon class="welcome-icon"><ChatLineRound /></el-icon>
            <div class="welcome-title">向知识库提问</div>
            <div class="welcome-sub">
              系统会先在 39 篇文献与人工知识条目中检索相关片段，再组织成回答。
            </div>
            <div class="examples">
              <div v-for="q in examples" :key="q" class="example-chip" @click="send(q)">
                {{ q }}
              </div>
            </div>
          </div>

          <div v-for="(m, i) in messages" :key="i" class="msg" :class="m.role">
            <div class="avatar">
              <el-icon v-if="m.role === 'user'"><UserFilled /></el-icon>
              <el-icon v-else><Cpu /></el-icon>
            </div>
            <div class="bubble" :class="{ error: m.error }">
              <div v-if="m.role === 'user'" class="user-text">{{ m.text }}</div>

              <template v-else>
                <div class="answer-meta" v-if="m.mode">
                  <el-tag size="small" :type="m.mode === 'generative' ? 'success' : 'warning'" effect="plain">
                    {{ m.mode === 'generative' ? '生成式' : m.mode === 'extractive' ? '抽取式' : '未命中' }}
                  </el-tag>
                  <span class="meta-item">召回 {{ m.used }} 块</span>
                  <span class="meta-item">{{ m.elapsed }} ms</span>
                </div>
                <div class="answer-text">
                  <p v-for="(p, pi) in paragraphs(m.text)" :key="pi">{{ p }}</p>
                  <span v-if="m.text !== m.full" class="caret"></span>
                </div>

                <div v-if="m.citations && m.citations.length" class="citations">
                  <div class="citations-title">引用来源（{{ m.citations.length }}）</div>
                  <div
                    v-for="(c, ci) in m.citations"
                    :key="ci"
                    class="cite-card"
                    :class="{ clickable: c.source_type === 'paper' }"
                    @click="openCitation(c)"
                  >
                    <span class="cite-index">[{{ ci + 1 }}]</span>
                    <div class="cite-body">
                      <div class="cite-title">{{ c.title }}</div>
                      <div class="cite-snippet">{{ c.snippet }}</div>
                      <div class="cite-meta">
                        <el-tag size="small" effect="plain" :type="c.source_type === 'paper' ? 'info' : 'success'">
                          {{ c.source_type === 'paper' ? (c.category || '文献') : '知识条目' }}
                        </el-tag>
                        <span v-if="c.publish_year" class="cite-dim">{{ c.publish_year }}</span>
                        <span class="cite-dim">相关度 {{ c.score }}</span>
                        <span v-if="c.source_type === 'paper'" class="cite-link">查看文献 →</span>
                      </div>
                    </div>
                  </div>
                </div>
              </template>
            </div>
          </div>

          <div v-if="loading" class="msg assistant">
            <div class="avatar"><el-icon><Cpu /></el-icon></div>
            <div class="bubble thinking">
              <span class="dot"></span><span class="dot"></span><span class="dot"></span>
              <span class="phase">{{ phase }}</span>
            </div>
          </div>
        </div>

        <div class="chat-input">
          <el-input
            v-model="input"
            type="textarea"
            :rows="2"
            resize="none"
            placeholder="例如：什么是注意力机制？它解决了什么问题？（Enter 发送，Shift+Enter 换行）"
            @keydown.enter.exact.prevent="send()"
          />
          <div class="input-foot">
            <div class="input-opts">
              <span class="opt-label">召回条数</span>
              <el-input-number v-model="topK" :min="1" :max="8" size="small" controls-position="right" />
            </div>
            <el-button type="primary" :loading="loading" @click="send()">
              <el-icon><Promotion /></el-icon>&nbsp;提问
            </el-button>
          </div>
        </div>
      </section>

      <!-- 右：知识库 -->
      <aside class="panel kb-panel">
        <div class="kb-head">
          <span class="panel-title small"><el-icon><Collection /></el-icon> 知识库</span>
          <el-button size="small" type="primary" plain @click="openAdd">
            <el-icon><Plus /></el-icon>&nbsp;新增
          </el-button>
        </div>

        <div class="kb-stats">
          <div class="stat"><b>{{ stats.paper_count }}</b><span>文献</span></div>
          <div class="stat"><b>{{ stats.entry_count }}</b><span>条目</span></div>
          <div class="stat"><b>{{ stats.chunk_count }}</b><span>知识块</span></div>
          <div class="stat"><b>{{ stats.qa_count }}</b><span>问答</span></div>
        </div>

        <div class="kb-status">
          <el-tag size="small" :type="stats.semantic_ready ? 'success' : 'warning'" effect="light">
            {{ stats.semantic_ready ? '768 维语义索引就绪' : '词面检索模式' }}
          </el-tag>
          <el-button link size="small" type="primary" :loading="rebuilding" @click="rebuild">
            重建索引
          </el-button>
        </div>

        <el-input
          v-model="keyword"
          size="small"
          placeholder="搜索知识条目"
          clearable
          class="kb-search"
          @keyup.enter="searchEntries"
          @clear="searchEntries"
        >
          <template #prefix><el-icon><Search /></el-icon></template>
        </el-input>

        <div class="kb-list">
          <el-empty
            v-if="!entries.length"
            description="暂无人工条目，文献库已自动入库"
            :image-size="56"
          />
          <div v-for="e in entries" :key="e.id" class="kb-item">
            <div class="kb-item-head">
              <span class="kb-item-title" :title="e.title">{{ e.title }}</span>
              <el-button link type="danger" size="small" @click="removeEntry(e)">删除</el-button>
            </div>
            <div class="kb-item-meta">
              <el-tag v-for="t in splitTags(e.tags)" :key="t" size="small" effect="plain" type="warning">
                {{ t }}
              </el-tag>
              <span class="kb-dim">{{ e.content_len }} 字</span>
            </div>
          </div>
        </div>

        <el-pagination
          v-if="kbTotal > pageSize"
          small
          layout="prev, pager, next"
          :total="kbTotal"
          :page-size="pageSize"
          v-model:current-page="page"
          class="kb-pager"
          @current-change="loadEntries"
        />
      </aside>
    </div>

    <el-dialog v-model="addVisible" title="新增知识条目" width="560px">
      <el-form label-width="56px">
        <el-form-item label="标题">
          <el-input v-model="form.title" maxlength="100" show-word-limit placeholder="例如：BERT 的两个预训练任务" />
        </el-form-item>
        <el-form-item label="内容">
          <el-input
            v-model="form.content"
            type="textarea"
            :rows="6"
            maxlength="4000"
            show-word-limit
            placeholder="写一段完整说明，系统会按句子切块后编码进知识库索引"
          />
        </el-form-item>
        <el-form-item label="标签">
          <el-input v-model="form.tags" placeholder="分号分隔，如：预训练;BERT" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="addVisible = false">取消</el-button>
        <el-button type="primary" :loading="saving" @click="submitEntry">加入知识库</el-button>
      </template>
    </el-dialog>

    <DocDetailDrawer
      v-model="drawerVisible"
      :doc-id="detailId"
      :score="detailScore"
      @switch="onSwitch"
    />
  </div>
</template>

<style scoped>
.qa-view {
  max-width: 1180px;
  margin: 0 auto;
}
.qa-layout {
  display: flex;
  gap: 16px;
  align-items: stretch;
}
.panel {
  background: #fff;
  border-radius: 8px;
  padding: 18px 20px;
}
.chat-panel {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  height: calc(100vh - 210px);
  min-height: 480px;
}
.chat-head {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 12px;
  padding-bottom: 12px;
  border-bottom: 1px solid #ebeef5;
}
.panel-title {
  margin: 0 0 6px;
  display: flex;
  align-items: center;
  gap: 6px;
  color: #303133;
  font-size: 16px;
}
.panel-title.small {
  font-size: 15px;
  margin: 0;
}
.panel-desc {
  color: #909399;
  font-size: 12px;
  line-height: 1.6;
  margin: 0;
  max-width: 560px;
}
.head-right {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-shrink: 0;
}
.chat-scroll {
  flex: 1;
  overflow-y: auto;
  padding: 14px 4px 6px;
  scroll-behavior: smooth;
}
.welcome {
  text-align: center;
  padding: 40px 20px;
  color: #909399;
}
.welcome-icon {
  font-size: 42px;
  color: #c0c4cc;
}
.welcome-title {
  font-size: 17px;
  color: #303133;
  font-weight: 600;
  margin: 12px 0 6px;
}
.welcome-sub {
  font-size: 13px;
  margin-bottom: 20px;
}
.examples {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  justify-content: center;
}
.example-chip {
  background: #f0f7ff;
  border: 1px solid #d9ecff;
  color: #337ecc;
  border-radius: 16px;
  padding: 6px 14px;
  font-size: 13px;
  cursor: pointer;
  transition: all 0.2s;
}
.example-chip:hover {
  background: #409eff;
  color: #fff;
  border-color: #409eff;
}
.msg {
  display: flex;
  gap: 10px;
  margin-bottom: 16px;
}
.msg.user {
  flex-direction: row-reverse;
}
.avatar {
  width: 30px;
  height: 30px;
  border-radius: 50%;
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
  background: #e6f0ff;
  color: #409eff;
  font-size: 16px;
}
.msg.user .avatar {
  background: #409eff;
  color: #fff;
}
.bubble {
  max-width: 84%;
  background: #f7f8fa;
  border-radius: 10px;
  padding: 10px 14px;
  font-size: 13px;
  line-height: 1.75;
  color: #303133;
}
.msg.user .bubble {
  background: #409eff;
  color: #fff;
}
.bubble.error {
  background: #fef0f0;
  color: #f56c6c;
}
.user-text {
  white-space: pre-wrap;
}
.answer-meta {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-bottom: 6px;
}
.meta-item {
  color: #909399;
  font-size: 12px;
}
.answer-text p {
  margin: 0 0 6px;
}
.answer-text p:last-child {
  margin-bottom: 0;
}
.caret {
  display: inline-block;
  width: 7px;
  height: 14px;
  background: #409eff;
  vertical-align: -2px;
  animation: blink 0.9s steps(1) infinite;
}
@keyframes blink {
  50% { opacity: 0; }
}
.citations {
  margin-top: 10px;
  border-top: 1px dashed #dcdfe6;
  padding-top: 8px;
}
.citations-title {
  font-size: 12px;
  color: #909399;
  margin-bottom: 6px;
}
.cite-card {
  display: flex;
  gap: 8px;
  background: #fff;
  border: 1px solid #ebeef5;
  border-radius: 6px;
  padding: 8px 10px;
  margin-bottom: 6px;
}
.cite-card.clickable {
  cursor: pointer;
  transition: all 0.2s;
}
.cite-card.clickable:hover {
  border-color: #409eff;
  box-shadow: 0 2px 8px rgba(64, 158, 255, 0.15);
}
.cite-index {
  color: #409eff;
  font-weight: 600;
  flex-shrink: 0;
}
.cite-body {
  min-width: 0;
  flex: 1;
}
.cite-title {
  font-weight: 600;
  font-size: 13px;
  color: #303133;
  margin-bottom: 2px;
}
.cite-snippet {
  color: #909399;
  font-size: 12px;
  line-height: 1.6;
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
}
.cite-meta {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-top: 6px;
  flex-wrap: wrap;
}
.cite-dim {
  color: #b1b3b8;
  font-size: 12px;
}
.cite-link {
  color: #409eff;
  font-size: 12px;
  margin-left: auto;
}
.bubble.thinking {
  display: flex;
  align-items: center;
  gap: 5px;
}
.dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: #409eff;
  animation: bounce 1.2s infinite;
}
.dot:nth-child(2) { animation-delay: 0.15s; }
.dot:nth-child(3) { animation-delay: 0.3s; }
@keyframes bounce {
  0%, 60%, 100% { transform: translateY(0); opacity: 0.4; }
  30% { transform: translateY(-4px); opacity: 1; }
}
.phase {
  color: #909399;
  font-size: 12px;
  margin-left: 6px;
}
.chat-input {
  border-top: 1px solid #ebeef5;
  padding-top: 12px;
}
.input-foot {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-top: 8px;
}
.input-opts {
  display: flex;
  align-items: center;
  gap: 8px;
}
.opt-label {
  font-size: 12px;
  color: #909399;
}

/* 知识库面板 */
.kb-panel {
  width: 330px;
  flex-shrink: 0;
  display: flex;
  flex-direction: column;
  height: calc(100vh - 210px);
  min-height: 480px;
}
.kb-head {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 12px;
}
.kb-stats {
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  gap: 6px;
  margin-bottom: 10px;
}
.stat {
  background: #f7f9fc;
  border-radius: 6px;
  padding: 8px 0;
  text-align: center;
}
.stat b {
  display: block;
  font-size: 17px;
  color: #409eff;
  line-height: 1.3;
}
.stat span {
  font-size: 11px;
  color: #909399;
}
.kb-status {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 10px;
}
.kb-search {
  margin-bottom: 10px;
}
.kb-list {
  flex: 1;
  overflow-y: auto;
  min-height: 0;
}
.kb-item {
  border-bottom: 1px solid #f2f3f5;
  padding: 8px 0;
}
.kb-item:last-child {
  border-bottom: none;
}
.kb-item-head {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 8px;
}
.kb-item-title {
  font-size: 13px;
  color: #303133;
  font-weight: 600;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.kb-item-meta {
  display: flex;
  align-items: center;
  gap: 6px;
  margin-top: 4px;
  flex-wrap: wrap;
}
.kb-dim {
  font-size: 11px;
  color: #b1b3b8;
}
.kb-pager {
  justify-content: center;
  margin-top: 8px;
}
</style>
