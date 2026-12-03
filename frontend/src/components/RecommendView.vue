<script setup>
import { ref, onMounted } from 'vue'
import { ElMessage } from 'element-plus'
import api from '../api'
import DocDetailDrawer from './DocDetailDrawer.vue'

const docs = ref([])
const total = ref(0)
const selectedId = ref(null)
const topK = ref(5)
const loading = ref(false)
const recommending = ref(false)
const sourceDoc = ref(null)
const results = ref([])
const elapsed = ref(0)
const recommended = ref(false)

// 详情抽屉
const detailVisible = ref(false)
const detailId = ref(null)
const detailScore = ref(null)

function openDetail(doc, score = null) {
  detailId.value = doc.id
  detailScore.value = score
  detailVisible.value = true
}

function onSwitch(id) {
  detailId.value = id
  detailScore.value = null
}

const page = ref(1)
const pageSize = ref(10)

async function loadDocs() {
  loading.value = true
  try {
    const res = await api.listDocuments({
      limit: pageSize.value,
      offset: (page.value - 1) * pageSize.value,
    })
    docs.value = res.documents
    total.value = res.total
  } catch (e) {
    ElMessage.error(e.message)
  } finally {
    loading.value = false
  }
}

async function doRecommend() {
  if (!selectedId.value) {
    ElMessage.warning('请先选择一篇文献')
    return
  }
  recommending.value = true
  try {
    const res = await api.recommend({
      doc_id: selectedId.value,
      top_k: topK.value,
    })
    sourceDoc.value = res.source_doc
    results.value = res.results
    elapsed.value = res.elapsed_ms
    recommended.value = true
    ElMessage.success(`推荐了 ${res.results.length} 篇相关文献`)
  } catch (e) {
    ElMessage.error(e.message)
  } finally {
    recommending.value = false
  }
}

function selectDoc(doc) {
  selectedId.value = doc.id
  recommended.value = false
}

onMounted(loadDocs)
</script>

<template>
  <div class="view">
    <div class="panel">
      <h3 class="panel-title"><el-icon><Connection /></el-icon> 相关文献推荐</h3>
      <p class="panel-desc">
        基于句向量余弦相似度，从语料库中为选中文献推荐内容最相近的其他文献。
        该功能可用于文献阅读时的关联扩展与学术追踪。
      </p>

      <div class="recommend-layout">
        <div class="doc-list">
          <div class="list-header">
            <span>文献库（共 {{ total }} 篇）</span>
            <el-pagination
              small
              layout="prev, pager, next"
              :total="total"
              :page-size="pageSize"
              v-model:current-page="page"
              @current-change="loadDocs"
            />
          </div>
          <el-skeleton :loading="loading" animated :rows="8">
            <div
              v-for="d in docs"
              :key="d.id"
              class="doc-item"
              :class="{ active: selectedId === d.id }"
              @click="selectDoc(d)"
            >
              <div class="doc-title">{{ d.title }}</div>
              <div class="doc-meta">
                <el-tag size="small" type="info">{{ d.category }}</el-tag>
                <span v-if="d.publish_year" class="doc-year">{{ d.publish_year }}</span>
                <el-button
                  link
                  type="primary"
                  size="small"
                  class="doc-detail-btn"
                  @click.stop="openDetail(d)"
                >
                  详情
                </el-button>
              </div>
            </div>
          </el-skeleton>
        </div>

        <div class="recommend-config">
          <div class="config-box">
            <div class="config-label">已选文献</div>
            <div class="selected-doc">{{ selectedId ? `ID: ${selectedId}` : '未选择' }}</div>
            <el-form label-position="top">
              <el-form-item label="推荐数量">
                <el-input-number v-model="topK" :min="1" :max="20" />
              </el-form-item>
              <el-button
                type="primary"
                :loading="recommending"
                @click="doRecommend"
                style="width: 100%"
              >
                <el-icon><Connection /></el-icon> 开始推荐
              </el-button>
            </el-form>
          </div>
        </div>
      </div>
    </div>

    <div v-if="recommended && sourceDoc" class="panel result-panel">
      <div class="result-header">
        <span>基于：<b>{{ sourceDoc.title }}</b></span>
        <span>耗时 {{ elapsed }} ms</span>
      </div>

      <el-empty v-if="results.length === 0" description="无相似文献" />

      <div v-for="(r, i) in results" :key="r.id" class="result-item">
        <div class="result-title">
          <span class="rank-badge">{{ i + 1 }}</span>
          <span class="title-text" @click="openDetail(r, `${(r.score * 100).toFixed(2)}%`)">
            {{ r.title }}
          </span>
          <el-tag size="small" type="info">{{ r.category }}</el-tag>
          <el-button
            link
            type="primary"
            size="small"
            class="detail-btn"
            @click="openDetail(r, `${(r.score * 100).toFixed(2)}%`)"
          >
            查看详情 <el-icon><ArrowRight /></el-icon>
          </el-button>
        </div>
        <div class="result-score">相似度：<b>{{ (r.score * 100).toFixed(2) }}%</b></div>
        <div class="result-abstract">{{ r.abstract }}</div>
      </div>
    </div>

    <DocDetailDrawer
      v-model="detailVisible"
      :doc-id="detailId"
      :score="detailScore"
      @switch="onSwitch"
    />
  </div>
</template>

<style scoped>
.view {
  max-width: 1000px;
  margin: 0 auto;
}
.panel {
  background: #fff;
  border-radius: 8px;
  padding: 20px 24px;
  margin-bottom: 16px;
}
.panel-title {
  margin: 0 0 8px;
  display: flex;
  align-items: center;
  gap: 6px;
  color: #303133;
}
.panel-desc {
  color: #909399;
  font-size: 13px;
  margin: 0 0 16px;
}
.recommend-layout {
  display: flex;
  gap: 20px;
}
.doc-list {
  flex: 1;
  border: 1px solid #ebeef5;
  border-radius: 6px;
  padding: 12px;
  max-height: 460px;
  overflow-y: auto;
}
.list-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 8px;
  color: #606266;
  font-size: 13px;
}
.doc-item {
  padding: 10px 12px;
  border-radius: 4px;
  cursor: pointer;
  transition: background 0.2s;
}
.doc-item:hover {
  background: #f5f7fa;
}
.doc-item.active {
  background: #ecf5ff;
  border: 1px solid #409eff;
}
.doc-title {
  font-size: 13px;
  color: #303133;
  margin-bottom: 4px;
}
.doc-meta {
  display: flex;
  align-items: center;
  gap: 8px;
}
.doc-year {
  color: #909399;
  font-size: 12px;
}
.doc-detail-btn {
  margin-left: auto;
  padding: 0;
}
.recommend-config {
  width: 220px;
}
.config-box {
  border: 1px solid #ebeef5;
  border-radius: 6px;
  padding: 16px;
}
.config-label {
  color: #909399;
  font-size: 12px;
  margin-bottom: 4px;
}
.selected-doc {
  font-weight: 600;
  color: #409eff;
  margin-bottom: 12px;
}
.result-header {
  display: flex;
  justify-content: space-between;
  color: #909399;
  font-size: 13px;
  margin-bottom: 12px;
}
.result-item {
  padding: 14px 0;
  border-bottom: 1px solid #ebeef5;
}
.result-item:last-child {
  border-bottom: none;
}
.result-title {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 6px;
}
.rank-badge {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 22px;
  height: 22px;
  border-radius: 50%;
  background: #e6a23c;
  color: #fff;
  font-size: 12px;
  font-weight: 700;
  flex-shrink: 0;
}
.title-text {
  font-weight: 600;
  color: #303133;
  font-size: 15px;
  cursor: pointer;
  transition: color 0.2s;
}
.title-text:hover {
  color: #409eff;
  text-decoration: underline;
}
.detail-btn {
  margin-left: 4px;
  flex-shrink: 0;
}
.result-score {
  color: #909399;
  font-size: 12px;
  margin-bottom: 6px;
}
.result-score b {
  color: #e6a23c;
}
.result-abstract {
  color: #606266;
  font-size: 13px;
  line-height: 1.7;
}
</style>
