<script setup>
import { ref } from 'vue'
import { ElMessage } from 'element-plus'
import api from '../api'

const text = ref('')
const method = ref('textrank')
const numSentences = ref(3)
const loading = ref(false)
const summary = ref('')
const sentences = ref([])
const elapsed = ref(0)
const generated = ref(false)

const methodOptions = [
  { label: 'TextRank（句子图排序）', value: 'textrank' },
  { label: 'LSA（潜在语义分析）', value: 'lsa' },
  { label: '生成式摘要（大模型）', value: 'abstractive' },
]

const exampleText =
  '近年来，随着互联网文本数据的爆炸式增长，如何从海量文档中快速获取核心信息成为自然语言处理领域的重要问题。' +
  '自动文本摘要技术通过压缩原始文档，生成能够概括全文主旨的简短文本，被广泛应用于新闻聚合、搜索引擎和智能问答等场景。' +
  '按照生成方式的不同，文本摘要方法可以分为抽取式与生成式两大类。' +
  '抽取式方法从原文中挑选若干重要句子直接拼接成摘要，实现简单且不易产生事实性错误，代表性算法包括基于图排序的 TextRank 和基于潜在语义分析的 LSA。' +
  'TextRank 将句子视为节点，以句子之间的相似度作为边的权重构建图结构，通过迭代计算得到句子的重要性排序。' +
  'LSA 则对句子与词语构成的矩阵进行奇异值分解，利用主成分分析挖掘潜在的语义结构，从而筛选出主题代表性最强的句子。' +
  '生成式方法借助序列到序列模型或大规模预训练语言模型，重新组织语言生成摘要，句子更加凝练流畅，但存在事实偏差的风险。' +
  '评价摘要质量通常采用 ROUGE 指标，通过计算生成摘要与参考摘要之间 n 元组的重叠程度来衡量信息覆盖度。' +
  '实验结果表明，融合位置信息与关键词覆盖度的改进方法在新闻数据集上取得了更好的效果。' +
  '未来的研究方向包括提升摘要的事实一致性以及支持用户可控的多粒度摘要生成。'

function fillExample() {
  text.value = exampleText
}

async function doSummary() {
  if (!text.value.trim()) {
    ElMessage.warning('请输入待摘要的文本')
    return
  }
  loading.value = true
  try {
    const res = await api.summary({
      text: text.value.trim(),
      method: method.value,
      num_sentences: numSentences.value,
    })
    summary.value = res.summary
    sentences.value = res.sentences
    elapsed.value = res.elapsed_ms
    generated.value = true
    ElMessage.success('摘要生成成功')
  } catch (e) {
    ElMessage.error(e.message)
  } finally {
    loading.value = false
  }
}

function compressionRate() {
  if (!text.value.trim() || !summary.value) return 0
  return Math.round((1 - summary.value.length / text.value.trim().length) * 100)
}

function methodName(m) {
  const map = { textrank: 'TextRank', lsa: 'LSA', abstractive: '生成式摘要（大模型）' }
  return map[m] || m
}
</script>

<template>
  <div class="view">
    <div class="panel">
      <h3 class="panel-title"><el-icon><Document /></el-icon> 摘要生成</h3>
      <p class="panel-desc">
        抽取式摘要生成：从原文中选取最具代表性的关键句组成摘要。
        TextRank 通过句子相似度图迭代排序选句；LSA 通过矩阵奇异值分解提取主成分对应句子。
      </p>

      <el-input
        v-model="text"
        type="textarea"
        :rows="8"
        placeholder="请输入待摘要的文本，或点击下方按钮填入示例"
      />
      <div class="btn-row">
        <el-button size="small" text type="primary" @click="fillExample">填入示例文本</el-button>
      </div>

      <el-form :inline="true" class="param-form">
        <el-form-item label="摘要方法">
          <el-select v-model="method" style="width: 220px">
            <el-option
              v-for="m in methodOptions"
              :key="m.value"
              :label="m.label"
              :value="m.value"
            />
          </el-select>
        </el-form-item>
        <el-form-item label="摘要句数">
          <el-input-number v-model="numSentences" :min="1" :max="10" />
        </el-form-item>
        <el-form-item>
          <el-button type="primary" :loading="loading" @click="doSummary">
            <el-icon><Document /></el-icon> 生成摘要
          </el-button>
        </el-form-item>
      </el-form>
    </div>

    <div v-if="generated" class="panel result-panel">
      <div class="result-header">
        <span>摘要方法：<b>{{ methodName(method) }}</b></span>
        <span>耗时 {{ elapsed }} ms · 压缩率 {{ compressionRate() }}%</span>
      </div>

      <div class="summary-box">
        <div class="summary-label">生成摘要：</div>
        <div class="summary-text">{{ summary }}</div>
      </div>

      <div v-if="method !== 'abstractive'" class="sentence-list">
        <div class="summary-label">选取的关键句：</div>
        <div v-for="(s, i) in sentences" :key="i" class="sentence-item">
          <span class="sentence-index">句 {{ i + 1 }}</span>{{ s }}
        </div>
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
.summary-box {
  background: #f0f9eb;
  border-left: 4px solid #67c23a;
  border-radius: 4px;
  padding: 14px 16px;
  margin-bottom: 16px;
}
.summary-label {
  font-weight: 600;
  color: #303133;
  margin-bottom: 8px;
}
.summary-text {
  color: #303133;
  line-height: 1.8;
  font-size: 14px;
}
.sentence-item {
  padding: 8px 0;
  border-bottom: 1px dashed #ebeef5;
  color: #606266;
  line-height: 1.7;
  font-size: 13px;
}
.sentence-index {
  display: inline-block;
  background: #e6f7ff;
  color: #409eff;
  border-radius: 3px;
  padding: 1px 6px;
  margin-right: 8px;
  font-size: 12px;
}
</style>
