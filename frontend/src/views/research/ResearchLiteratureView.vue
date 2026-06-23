<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import {
  indexLocalPaper,
  listIndexedDocuments,
  literatureQa,
  searchLiterature,
  type IndexedDocument,
  type LiteratureHit,
  type LiteratureQaResult,
  type LiteratureSearchResult,
} from '@/api/researchApi'
import ResearchPageShell from '@/components/shell/ResearchPageShell.vue'
import SectionTitle from '@/components/ui/SectionTitle.vue'
import ActionBar from '@/components/ui/ActionBar.vue'
import StatusTag from '@/components/ui/StatusTag.vue'
import EmptyState from '@/components/ui/EmptyState.vue'

const route = useRoute()
const query = ref('thyroid ultrasound segmentation')
const searching = ref(false)
const searchError = ref('')
const searchResult = ref<LiteratureSearchResult | null>(null)

const localDocs = ref<IndexedDocument[]>([])
const loadingDocs = ref(false)
const uploadFile = ref<File | null>(null)
const uploadTitle = ref('')
const uploading = ref(false)
const uploadMsg = ref('')

const qaQuestion = ref('')
const qaLoading = ref(false)
const qaResult = ref<LiteratureQaResult | null>(null)
const qaError = ref('')

const initialQuery = computed(() => {
  const q = route.query.q
  return typeof q === 'string' ? q : ''
})

watch(
  initialQuery,
  (q) => {
    if (q) query.value = q
  },
  { immediate: true },
)

async function search() {
  if (!query.value.trim()) return
  searching.value = true
  searchError.value = ''
  try {
    searchResult.value = await searchLiterature(query.value.trim())
  } catch (e) {
    searchError.value = e instanceof Error ? e.message : '检索失败'
    searchResult.value = null
  } finally {
    searching.value = false
  }
}

async function loadDocs() {
  loadingDocs.value = true
  try {
    const res = await listIndexedDocuments()
    localDocs.value = res.documents || []
  } catch {
    localDocs.value = []
  } finally {
    loadingDocs.value = false
  }
}

async function askQa() {
  if (!qaQuestion.value.trim()) return
  qaLoading.value = true
  qaError.value = ''
  try {
    qaResult.value = await literatureQa(qaQuestion.value.trim())
  } catch (e) {
    qaError.value = e instanceof Error ? e.message : '问答失败'
    qaResult.value = null
  } finally {
    qaLoading.value = false
  }
}

function onFileChange(ev: Event) {
  const input = ev.target as HTMLInputElement
  uploadFile.value = input.files?.[0] ?? null
}

async function uploadPdf() {
  if (!uploadFile.value) return
  uploading.value = true
  uploadMsg.value = ''
  try {
    await indexLocalPaper(uploadFile.value, { title: uploadTitle.value || undefined })
    uploadMsg.value = '入库成功'
    uploadFile.value = null
    uploadTitle.value = ''
    await loadDocs()
  } catch (e) {
    uploadMsg.value = e instanceof Error ? e.message : '入库失败'
  } finally {
    uploading.value = false
  }
}

function sourceLabel(hit: LiteratureHit) {
  const map: Record<string, string> = {
    pubmed: 'PubMed',
    europe_pmc: 'Europe PMC',
    openalex: 'OpenAlex',
    crossref: 'Crossref',
    local_library: '本地文库',
  }
  return map[hit.source] || hit.source
}

onMounted(() => {
  loadDocs()
  if (initialQuery.value) search()
})
</script>

<template>
  <ResearchPageShell
    title="文献检索与本地文库"
    subtitle="在线元数据检索（PubMed / Europe PMC / OpenAlex / Crossref）+ 平台上传 PDF 本地全文检索"
  >
    <section class="block">
      <SectionTitle>关键词检索</SectionTitle>
      <ActionBar>
        <input v-model="query" class="input full" placeholder="输入研究主题或关键词…" @keyup.enter="search" />
        <button type="button" class="ui-btn ui-btn--research-primary" :disabled="searching" @click="search">
          {{ searching ? '检索中…' : '检索' }}
        </button>
      </ActionBar>
      <p v-if="searchError" class="msg err">{{ searchError }}</p>
      <p v-else-if="searchResult?.note" class="msg note">{{ searchResult.note }}</p>
      <p v-else-if="searchResult?.error" class="msg err">{{ searchResult.error }}</p>

      <ul v-if="searchResult?.hits?.length" class="hit-list">
        <li v-for="(hit, i) in searchResult.hits" :key="`${hit.doi || hit.pmid || hit.title}-${i}`" class="hit-card">
          <h3 class="hit-title">{{ hit.title }}</h3>
          <p v-if="hit.authors?.length" class="meta">{{ hit.authors.join('; ') }}</p>
          <p class="meta">
            <span v-if="hit.year">{{ hit.year }} · </span>
            <StatusTag variant="info">{{ sourceLabel(hit) }}</StatusTag>
            <StatusTag v-if="hit.is_open_access" variant="success">开放获取</StatusTag>
            <StatusTag v-if="hit.local_indexed" variant="success">已本地入库</StatusTag>
            <StatusTag v-else-if="hit.fulltext_available" variant="success">全文可用</StatusTag>
            <StatusTag v-else variant="warning">仅元数据/摘要</StatusTag>
          </p>
          <p v-if="hit.doi" class="id-line">DOI: {{ hit.doi }}</p>
          <p v-if="hit.pmid" class="id-line">PMID: {{ hit.pmid }}</p>
          <p v-if="hit.abstract" class="abstract">{{ hit.abstract }}</p>
          <ul v-if="hit.snippets?.length" class="snippets">
            <li v-for="(s, j) in hit.snippets" :key="j">{{ s }}</li>
          </ul>
          <a v-if="hit.url" :href="hit.url" target="_blank" rel="noopener" class="link">查看来源</a>
        </li>
      </ul>
      <EmptyState v-else-if="searchResult && !searching">未找到相关文献。</EmptyState>
    </section>

    <section class="block">
      <SectionTitle>带引用问答</SectionTitle>
      <p class="hint">基于本地索引 PDF 片段与公开摘要，不抓取未授权全文。</p>
      <ActionBar>
        <input
          v-model="qaQuestion"
          class="input full"
          placeholder="例如：甲状腺超声分割有哪些常用方法？"
          @keyup.enter="askQa"
        />
        <button type="button" class="ui-btn ui-btn--research-primary" :disabled="qaLoading" @click="askQa">
          {{ qaLoading ? '生成中…' : '提问' }}
        </button>
      </ActionBar>
      <p v-if="qaError" class="msg err">{{ qaError }}</p>
      <div v-if="qaResult" class="qa-box">
        <p class="qa-answer">{{ qaResult.answer }}</p>
        <h4 v-if="qaResult.sources?.length">引用来源 ({{ qaResult.source_count }})</h4>
        <ul class="qa-sources">
          <li v-for="(s, i) in qaResult.sources" :key="i">
            <strong>{{ s.title }}</strong>
            <span v-if="s.pmid"> · PMID {{ s.pmid }}</span>
            <span v-if="s.doi"> · DOI {{ s.doi }}</span>
            <span v-if="s.document_id"> · 本地 {{ s.document_id }}</span>
            <p v-if="s.snippet" class="snippet">{{ s.snippet }}</p>
          </li>
        </ul>
      </div>
    </section>

    <section class="block">
      <SectionTitle>本地 PDF 入库</SectionTitle>
      <p class="hint">上传已授权或自有 PDF，建立本地全文索引（不抓取付费墙内容）。</p>
      <ActionBar>
        <input type="file" accept=".pdf,application/pdf" class="file-input" @change="onFileChange" />
        <input v-model="uploadTitle" class="input" placeholder="标题（可选）" />
        <button
          type="button"
          class="ui-btn ui-btn--secondary"
          :disabled="!uploadFile || uploading"
          @click="uploadPdf"
        >
          {{ uploading ? '入库中…' : '上传入库' }}
        </button>
      </ActionBar>
      <p v-if="uploadMsg" class="msg">{{ uploadMsg }}</p>
    </section>

    <section class="block">
      <SectionTitle>本地文库（{{ localDocs.length }}）</SectionTitle>
      <p v-if="loadingDocs" class="msg">加载中…</p>
      <ul v-else-if="localDocs.length" class="doc-list">
        <li v-for="doc in localDocs" :key="doc.document_id" class="doc-row">
          <span class="doc-title">{{ doc.title }}</span>
          <span class="doc-meta">{{ doc.file_name }} · {{ doc.char_count ?? 0 }} 字符</span>
        </li>
      </ul>
      <EmptyState v-else>暂无本地文献，请上传 PDF。</EmptyState>
    </section>
  </ResearchPageShell>
</template>

<style scoped>
.block {
  margin-bottom: var(--space-xl);
}
.input {
  padding: 8px 12px;
  border: 1px solid var(--color-border);
  border-radius: var(--radius-sm);
  min-width: 160px;
}
.full {
  flex: 1;
  min-width: 200px;
}
.file-input {
  max-width: 220px;
}
.hint {
  font-size: var(--font-size-sm);
  color: var(--color-text-muted);
  margin: 0 0 var(--space-md);
}
.msg {
  font-size: var(--font-size-sm);
  margin-top: var(--space-sm);
}
.msg.err {
  color: var(--color-danger, #c0392b);
}
.msg.note {
  color: var(--color-text-muted);
}
.qa-box {
  margin-top: var(--space-md);
  padding: var(--space-md);
  background: var(--color-bg-panel);
  border-radius: var(--radius-sm);
}
.qa-answer {
  font-size: var(--font-size-sm);
  line-height: 1.6;
}
.qa-sources {
  font-size: var(--font-size-sm);
  padding-left: 1.2rem;
}
.snippet {
  color: var(--color-text-muted);
  margin: 4px 0 0;
}
.hit-list {
  list-style: none;
  padding: 0;
  margin: var(--space-md) 0 0;
}
.hit-card {
  padding: var(--space-md);
  border: 1px solid var(--color-border-light);
  border-radius: var(--radius-sm);
  margin-bottom: var(--space-md);
}
.hit-title {
  font-size: var(--font-size-md);
  margin: 0 0 var(--space-xs);
}
.meta {
  font-size: var(--font-size-sm);
  color: var(--color-text-muted);
  display: flex;
  flex-wrap: wrap;
  gap: var(--space-xs);
  align-items: center;
  margin: var(--space-xs) 0;
}
.id-line {
  font-size: var(--font-size-xs);
  font-family: ui-monospace, monospace;
  margin: var(--space-xs) 0;
}
.abstract {
  font-size: var(--font-size-sm);
  line-height: 1.5;
  margin: var(--space-sm) 0;
}
.snippets {
  font-size: var(--font-size-xs);
  background: var(--color-bg-panel);
  padding: var(--space-sm) var(--space-md);
  border-radius: var(--radius-sm);
  margin: var(--space-sm) 0;
}
.snippets li {
  margin: var(--space-xs) 0;
}
.link {
  font-size: var(--font-size-sm);
  color: var(--color-research-accent);
}
.doc-list {
  list-style: none;
  padding: 0;
  margin: 0;
}
.doc-row {
  display: flex;
  flex-direction: column;
  gap: 2px;
  padding: var(--space-sm) 0;
  border-bottom: 1px solid var(--color-border-light);
}
.doc-title {
  font-weight: var(--font-weight-medium);
}
.doc-meta {
  font-size: var(--font-size-xs);
  color: var(--color-text-muted);
}
.qa-box {
  margin-top: var(--space-md);
  padding: var(--space-md);
  background: var(--color-bg-panel);
  border-radius: var(--radius-sm);
}
.qa-answer {
  font-size: var(--font-size-sm);
  line-height: 1.6;
}
.qa-sources {
  font-size: var(--font-size-sm);
  padding-left: 1.2rem;
}
.qa-sources .snippet {
  color: var(--color-text-muted);
  margin: 4px 0 0;
}
</style>
