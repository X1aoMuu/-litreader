<script setup>
import { ref, computed, watch } from 'vue'
import { ElMessage } from 'element-plus'
import api from '../api'

const props = defineProps({
  modelValue: { type: Boolean, default: false },
  docId: { type: Number, default: null },
  score: { type: [Number, String], default: null },   // 来自检索/推荐的相关度，可空
})
const emit = defineEmits(['update:modelValue', 'switch'])

const loading = ref(false)
const detail = ref(null)
const history = ref([])       // 详情内点“相似文献”后的回退栈

const visible = computed({
  get: () => props.modelValue,
  set: (v) => emit('update:modelValue', v),
})

const doc = computed(() => detail.value?.document || null)
const related = computed(() => detail.value?.related || [])

async function load(id) {
  if (!id) return
  loading.value = true
  try {
    detail.value = await api.getDocument(id, 5)
  } catch (e) {
    ElMessage.error(e.message)
    detail.value = null
  } finally {
    loading.value = false
  }
}

function openRelated(item) {
  history.value.push(props.docId)
  emit('switch', item.id)
  load(item.id)
}

function back() {
  const prev = history.value.pop()
  if (prev) {
    emit('switch', prev)
    load(prev)
  }
}

watch(
  () => [props.modelValue, props.docId],
  ([vis, id]) => {
    if (vis && id) {
      history.value = []
      load(id)
    }
  },
  { immediate: true }
)
</script>

<template>
  <el-drawer v-model="visible" size="600px" :with-header="false" destroy-on-close>
    <div v-loading="loading" class="detail-wrap">
      <template v-if="doc">
        <div class="detail-head">
          <div class="head-bar">
            <el-button v-if="history.length" link size="small" @click="back">
              <el-icon><Back /></el-icon> 返回上一篇
            </el-button>
            <el-button link size="small" class="close-btn" @click="visible = false">
              <el-icon><Close /></el-icon> 关闭
            </el-button>
          </div>
          <h2 class="detail-title">{{ doc.title }}</h2>
          <div class="detail-tags">
            <el-tag v-if="doc.category" size="small" type="info">{{ doc.category }}</el-tag>
            <el-tag v-if="doc.publish_year" size="small" type="success">
              {{ doc.publish_year }} 年
            </el-tag>
            <el-tag v-if="score !== null && score !== undefined && score !== ''" size="small" type="warning" effect="plain">
              相关度 {{ score }}
            </el-tag>
          </div>
        </div>

        <el-descriptions :column="2" border size="small" class="meta-table">
          <el-descriptions-item label="文献编号">#{{ doc.id }}</el-descriptions-item>
          <el-descriptions-item label="学科分类">{{ doc.category || '—' }}</el-descriptions-item>
          <el-descriptions-item label="发表年份">{{ doc.publish_year || '—' }}</el-descriptions-item>
          <el-descriptions-item label="数据来源">{{ doc.source || '本地示例语料库' }}</el-descriptions-item>
          <el-descriptions-item label="摘要字数">{{ detail.abstract_len }} 字</el-descriptions-item>
          <el-descriptions-item label="关键词数">{{ detail.keyword_list.length }} 个</el-descriptions-item>
        </el-descriptions>

        <div class="section">
          <div class="section-title">
            <el-icon><CollectionTag /></el-icon> 关键词
          </div>
          <div class="kw-box">
            <el-tag
              v-for="kw in detail.keyword_list"
              :key="kw"
              size="small"
              type="warning"
              effect="plain"
              class="kw-tag"
            >
              {{ kw }}
            </el-tag>
            <span v-if="!detail.keyword_list.length" class="empty-text">无关键词</span>
          </div>
        </div>

        <div class="section">
          <div class="section-title">
            <el-icon><Document /></el-icon> 摘要
          </div>
          <p class="abstract-text">{{ doc.abstract || '（该文献暂无摘要）' }}</p>
        </div>

        <div class="section">
          <div class="section-title">
            <el-icon><Connection /></el-icon> 相似文献（点开可继续查看）
          </div>
          <div v-if="!related.length" class="empty-text">暂无相似文献</div>
          <div
            v-for="(r, i) in related"
            :key="r.id"
            class="related-item"
            @click="openRelated(r)"
          >
            <span class="related-idx">{{ i + 1 }}</span>
            <div class="related-main">
              <div class="related-title">{{ r.title }}</div>
              <div class="related-meta">
                <span>{{ r.category }}</span>
                <span v-if="r.publish_year">· {{ r.publish_year }}</span>
                <span class="related-score">相似度 {{ (r.score * 100).toFixed(1) }}%</span>
              </div>
            </div>
            <el-icon class="related-arrow"><ArrowRight /></el-icon>
          </div>
        </div>
      </template>

      <el-empty v-else-if="!loading" description="未找到该文献" />
    </div>
  </el-drawer>
</template>

<style scoped>
.detail-wrap {
  min-height: 300px;
  padding: 0 4px;
}
.head-bar {
  display: flex;
  justify-content: space-between;
  margin-bottom: 8px;
}
.close-btn {
  margin-left: auto;
}
.detail-title {
  margin: 0 0 10px;
  font-size: 20px;
  line-height: 1.45;
  color: #303133;
}
.detail-tags {
  display: flex;
  gap: 8px;
  margin-bottom: 16px;
}
.meta-table {
  margin-bottom: 18px;
}
.section {
  margin-bottom: 18px;
}
.section-title {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 14px;
  font-weight: 700;
  color: #303133;
  margin-bottom: 8px;
  padding-left: 8px;
  border-left: 3px solid #409eff;
}
.kw-box {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}
.kw-tag {
  margin: 0;
}
.abstract-text {
  margin: 0;
  font-size: 13.5px;
  line-height: 2;
  color: #606266;
  text-align: justify;
  background: #fafbfc;
  border-radius: 6px;
  padding: 12px 14px;
}
.related-item {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 10px 12px;
  border-radius: 6px;
  cursor: pointer;
  transition: background 0.2s;
}
.related-item:hover {
  background: #f2f7ff;
}
.related-idx {
  width: 20px;
  height: 20px;
  border-radius: 50%;
  background: #e6a23c;
  color: #fff;
  font-size: 12px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}
.related-main {
  flex: 1;
  min-width: 0;
}
.related-title {
  font-size: 13.5px;
  color: #303133;
  margin-bottom: 3px;
}
.related-meta {
  font-size: 12px;
  color: #909399;
  display: flex;
  gap: 6px;
}
.related-score {
  color: #e6a23c;
}
.related-arrow {
  color: #c0c4cc;
}
.empty-text {
  color: #c0c4cc;
  font-size: 13px;
}
</style>
