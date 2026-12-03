<script setup>
import { ref } from 'vue'
import { ElMessage } from 'element-plus'
import api from '../api'
import DocDetailDrawer from './DocDetailDrawer.vue'

const query = ref('')
const mode = ref('hybrid')
const topK = ref(10)
const loading = ref(false)
const results = ref([])
const elapsed = ref(0)
const searched = ref(false)

// 详情抽屉
const detailVisible = ref(false)
const detailId = ref(null)
const detailScore = ref(null)

function openDetail(doc) {
  detailId.value = doc.id
  detailScore.value = doc.score
  detailVisible.value = true
}

function onSwitch(id) {
  detailId.value = id
  detailScore.value = null
}

const modeOptions = [
  { label: '混合检索（关键词+语义）', value: 'hybrid' },
  { label: '语义检索', value: 'semantic' },
  { label: '关键词检索', value: 'keyword' },
]

async function doSearch() {
  if (!query.value.trim()) {
    ElMessage.warning('请输入检索内容')
    return
  }
  loading.value = true
  try {
    const res = await api.search({
      query: query.value.trim(),
      mode: mode.value,
      top_k: topK.value,
    })
    results.value = res.results
    elapsed.value = res.elapsed_ms
    searched.value = true
    if (res.results.length === 0) {
      ElMessage.info('未检索到相关文献，请尝试更换关键词')
    } else {
      ElMessage.success(`检索到 ${res.total} 条相关文献`)
    }
  } catch (e) {
    ElMessage.error(e.message)
  } finally {
    loading.value = false
  }
}
</script>

<template>
  <div class="view">
    <div class="panel">
      <h3 class="panel-title"><el-icon><Search /></el-icon> 文献语义检索</h3>
      <p class="panel-desc">
        语义检索：用 768 维中文句向量模型（text2vec-base-chinese）编码查询与文献，按余弦相似度排序；
        关键词检索：TF-IDF 逆文档频率加权；混合检索：两者各按 0.5 融合。
      </p>

      <el-form :inline="true" class="search-form">
        <el-form-item label="检索内容" class="query-item">
          <el-input
            v-model="query"
            placeholder="例如：深度学习 图像分类"
            clearable
            @keyup.enter="doSearch"
            style="width: 360px"
          />
        </el-form-item>
        <el-form-item label="检索模式">
          <el-select v-model="mode" style="width: 210px">
            <el-option
              v-for="m in modeOptions"
              :key="m.value"
              :label="m.label"
              :value="m.value"
            />
          </el-select>
        </el-form-item>
        <el-form-item label="返回条数">
          <el-input-number v-model="topK" :min="1" :max="50" />
        </el-form-item>
        <el-form-item>
          <el-button type="primary" :loading="loading" @click="doSearch">
            <el-icon><Search /></el-icon> 检索
          </el-button>
        </el-form-item>
      </el-form>
    </div>

    <div v-if="searched" class="panel result-panel">
      <div class="result-header">
        <span class="result-count">共 {{ results.length }} 条结果</span>
        <span class="result-time">耗时 {{ elapsed }} ms</span>
      </div>

      <el-empty v-if="results.length === 0" description="无结果" />

      <div v-for="(r, i) in results" :key="r.id" class="result-item">
        <div class="result-title">
          <span class="rank-badge">{{ i + 1 }}</span>
          <span class="title-text" @click="openDetail(r)">{{ r.title }}</span>
          <el-tag size="small" type="info">{{ r.category }}</el-tag>
          <el-tag size="small" v-if="r.publish_year" type="success">{{ r.publish_year }}</el-tag>
          <el-button link type="primary" size="small" class="detail-btn" @click="openDetail(r)">
            查看详情 <el-icon><ArrowRight /></el-icon>
          </el-button>
        </div>
        <div class="result-score">相关度得分：<b>{{ r.score }}</b></div>
        <div class="result-abstract">{{ r.abstract }}</div>
        <div class="result-keywords" v-if="r.keywords">
          <el-tag
            v-for="kw in r.keywords.split(';')"
            :key="kw"
            size="small"
            type="warning"
            effect="plain"
            class="kw-tag"
          >
            {{ kw }}
          </el-tag>
        </div>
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
.search-form {
  margin: 0;
}
.query-item {
  margin-right: 16px;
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
  background: #409eff;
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
  margin-bottom: 8px;
}
.kw-tag {
  margin-right: 6px;
}
</style>
