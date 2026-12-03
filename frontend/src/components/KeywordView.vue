<script setup>
import { ref } from 'vue'
import { ElMessage } from 'element-plus'
import api from '../api'

const text = ref('')
const method = ref('tfidf')
const topK = ref(8)
const loading = ref(false)
const keywords = ref([])
const elapsed = ref(0)
const extracted = ref(false)

const methodOptions = [
  { label: 'TF-IDF（词频-逆文档频率）', value: 'tfidf' },
  { label: 'TextRank（词共现图）', value: 'textrank' },
  { label: '两者对比', value: 'both' },
]

const exampleText =
  '随着深度学习技术的快速发展，卷积神经网络在图像分类任务中取得了显著进展。本文提出一种改进的残差网络结构，通过引入注意力机制增强特征表达能力，并在多个公开数据集上进行实验验证。'

function fillExample() {
  text.value = exampleText
}

async function doExtract() {
  if (!text.value.trim()) {
    ElMessage.warning('请输入待提取的文本')
    return
  }
  loading.value = true
  try {
    const res = await api.keywords({
      text: text.value.trim(),
      method: method.value,
      top_k: topK.value,
    })
    keywords.value = res.keywords
    elapsed.value = res.elapsed_ms
    extracted.value = true
    if (res.keywords.length === 0) {
      ElMessage.info('未能提取到关键词，请检查文本内容')
    } else {
      ElMessage.success(`成功提取 ${res.keywords.length} 个关键词`)
    }
  } catch (e) {
    ElMessage.error(e.message)
  } finally {
    loading.value = false
  }
}

function maxWeight() {
  if (!keywords.value.length) return 1
  return Math.max(...keywords.value.map((k) => k.weight))
}
</script>

<template>
  <div class="view">
    <div class="panel">
      <h3 class="panel-title"><el-icon><Aim /></el-icon> 关键词提取</h3>
      <p class="panel-desc">
        从输入文本中自动提取关键词。TF-IDF 基于词频与逆文档频率加权；TextRank 基于词共现图迭代排序。
        支持两种方法对比，用于评估不同算法的提取效果。
      </p>

      <el-input
        v-model="text"
        type="textarea"
        :rows="6"
        placeholder="请输入待提取关键词的文本，或点击下方按钮填入示例"
      />
      <div class="btn-row">
        <el-button size="small" text type="primary" @click="fillExample">填入示例文本</el-button>
      </div>

      <el-form :inline="true" class="param-form">
        <el-form-item label="提取方法">
          <el-select v-model="method" style="width: 220px">
            <el-option
              v-for="m in methodOptions"
              :key="m.value"
              :label="m.label"
              :value="m.value"
            />
          </el-select>
        </el-form-item>
        <el-form-item label="关键词数量">
          <el-input-number v-model="topK" :min="1" :max="30" />
        </el-form-item>
        <el-form-item>
          <el-button type="primary" :loading="loading" @click="doExtract">
            <el-icon><Aim /></el-icon> 提取
          </el-button>
        </el-form-item>
      </el-form>
    </div>

    <div v-if="extracted" class="panel result-panel">
      <div class="result-header">
        <span>提取方法：<b>{{ method === 'both' ? '两者对比' : (method === 'tfidf' ? 'TF-IDF' : 'TextRank') }}</b></span>
        <span>耗时 {{ elapsed }} ms</span>
      </div>

      <el-empty v-if="keywords.length === 0" description="无结果" />

      <div v-else class="kw-cloud">
        <el-tag
          v-for="(k, i) in keywords"
          :key="i"
          :style="{
            fontSize: (14 + (k.weight / maxWeight()) * 16) + 'px',
            padding: '6px 14px',
            margin: '4px',
          }"
          type="primary"
          effect="plain"
        >
          {{ k.word }}
          <span class="kw-weight">{{ k.weight }}</span>
        </el-tag>
      </div>
    </div>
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
.btn-row {
  text-align: right;
  margin-top: 4px;
}
.param-form {
  margin-top: 16px;
}
.result-header {
  display: flex;
  justify-content: space-between;
  color: #909399;
  font-size: 13px;
  margin-bottom: 16px;
}
.kw-cloud {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: center;
  padding: 16px 0;
}
.kw-weight {
  font-size: 11px;
  color: #909399;
  margin-left: 4px;
}
</style>
