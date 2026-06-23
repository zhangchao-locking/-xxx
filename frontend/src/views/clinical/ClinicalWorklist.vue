<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import {
  useClinicalWorklist,
  type QuickTab,
} from '@/composables/useClinicalWorklist'
import { usePortalAuth } from '@/composables/usePortalAuth'
import { deletePatient, updatePatient, getPatient, type PatientUpdateRequest, getSeriesPreviewUrl } from '@/api/studiesApi'

const { label } = usePortalAuth('clinical')

const {
  loading,
  syncLoading,
  error,
  hint,
  search,
  quickTab,
  modalityFilter,
  filteredRows,
  totalCount,
  selectedUid,
  selectedStudy,
  seriesList,
  seriesLoading,
  selectedSeriesUid,
  selectedSeries,
  detailTab,
  bundle,
  reports,
  detailLoading,
  aiSummary,
  reportStatus,
  sysBackend,
  sysInference,
  sysOrthanc,
  clock,
  loadStudies,
  syncOrthanc,
  selectRow,
  selectSeries,
  openWorkbench,
  openViewer,
  triggerAi,
  pollSystemStatus,
} = useClinicalWorklist()

// 患者编辑弹窗
const showEditPatientModal = ref(false)
const editingPatient = ref<{
  id: number
  patient_id: string
  patient_name: string | null
  sex: string | null
  birth_date: string | null
} | null>(null)
const editForm = ref<PatientUpdateRequest>({})
const editModalLoading = ref(false)

// 删除确认
const showDeleteConfirm = ref(false)
const deletingPatientId = ref<number | null>(null)
const deleteLoading = ref(false)

// 获取所有唯一的患者（去重）
const uniquePatients = computed(() => {
  const map = new Map<number, { id: number; patient_id: string; patient_name: string | null; study_count: number }>()
  for (const row of filteredRows.value) {
    if (!map.has(row.patient_db_id)) {
      map.set(row.patient_db_id, {
        id: row.patient_db_id,
        patient_id: row.patient_id,
        patient_name: row.patient_name,
        study_count: 1
      })
    } else {
      const p = map.get(row.patient_db_id)!
      p.study_count++
    }
  }
  return Array.from(map.values())
})

// 序列预览
const previewImageUrl = ref<string | null>(null)
const previewLoading = ref(false)
const previewError = ref(false)

// 监听选中序列的变化，加载预览
watch(selectedSeries, (series) => {
  if (series) {
    previewLoading.value = true
    previewError.value = false
    previewImageUrl.value = null
    // 加上时间戳避免缓存
    previewImageUrl.value = getSeriesPreviewUrl(series.id) + '?t=' + Date.now()
  } else {
    previewImageUrl.value = null
    previewLoading.value = false
    previewError.value = false
  }
})

function onPreviewLoad() {
  previewLoading.value = false
  previewError.value = false
}

function onPreviewError() {
  previewLoading.value = false
  previewError.value = true
  previewImageUrl.value = null
}

// 打开编辑弹窗
async function openEditPatient(patientDbId: number) {
  editModalLoading.value = true
  try {
    const patient = await getPatient(patientDbId)
    editingPatient.value = patient
    editForm.value = {
      patient_id: patient.patient_id,
      patient_name: patient.patient_name,
      sex: patient.sex,
      birth_date: patient.birth_date,
    }
    showEditPatientModal.value = true
  } catch (e) {
    alert('获取患者信息失败')
  } finally {
    editModalLoading.value = false
  }
}

// 保存编辑
async function savePatientEdit() {
  if (!editingPatient.value) return
  
  editModalLoading.value = true
  try {
    await updatePatient(editingPatient.value.id, editForm.value)
    alert('患者信息更新成功')
    showEditPatientModal.value = false
    await loadStudies()
  } catch (e) {
    alert('更新失败')
  } finally {
    editModalLoading.value = false
  }
}

// 打开删除确认
async function openDeleteConfirm(patientDbId: number) {
  deletingPatientId.value = patientDbId
  showDeleteConfirm.value = true
}

// 确认删除
async function confirmDelete() {
  if (!deletingPatientId.value) return
  
  deleteLoading.value = true
  try {
    const result = await deletePatient(deletingPatientId.value)
    alert(`删除成功！已删除 ${result.deleted_studies_count} 个检查`)
    showDeleteConfirm.value = false
    await loadStudies()
  } catch (e) {
    alert('删除失败')
  } finally {
    deleteLoading.value = false
  }
}

const listCountLabel = computed(
  () => `${filteredRows.value.length} / ${totalCount.value || '—'}`,
)

const quickTabs: { id: QuickTab; label: string }[] = [
  { id: 'all', label: '全部' },
  { id: 'CT', label: 'CT' },
  { id: 'MR', label: 'MRI' },
  { id: 'US', label: 'US' },
  { id: 'pending', label: '待处理' },
  { id: 'ai_done', label: 'AI 已完成' },
  { id: 'has_report', label: '有报告' },
]

function rowAiTagClass(aiStatus: string | undefined) {
  const s = aiStatus || '未发起'
  if (s.startsWith('已完成') || s === '有标注') return 'tag--ok'
  if (s === '运行中' || s === '排队中') return 'tag--warn'
  if (s === '失败') return 'tag--danger'
  return 'tag--muted'
}

function rowTags(row: {
  isCtSample: boolean
  isMriSample: boolean
  isUsNativeSample: boolean
  has_seg?: boolean
}) {
  const tags: string[] = []
  if (row.isCtSample) tags.push('CT样板')
  if (row.isMriSample) tags.push('MRI样板')
  if (row.isUsNativeSample) tags.push('US原生2D')
  if (row.has_seg) tags.push('有SEG')
  return tags
}

function onRowDblClick(studyUID: string) {
  openWorkbench(studyUID)
}

function shortUid(uid: string, n = 22) {
  if (uid.length <= n) return uid
  return `${uid.slice(0, n)}…`
}
</script>

<template>
  <div class="pacs-worklist">
    <!-- 区域 1：顶部全局功能栏 ~5% -->
    <header class="wl-topbar">
      <div class="wl-topbar__left">
        <h1 class="wl-title">临床工作列表</h1>
        <span class="wl-count">{{ listCountLabel }}</span>
        <input
          v-model="search"
          type="search"
          class="wl-search"
          placeholder="患者姓名 / 编号 / Study UID / 描述 / 登记号"
        />
        <div class="wl-tabs">
          <button
            v-for="t in quickTabs"
            :key="t.id"
            type="button"
            class="wl-tab"
            :class="{ active: quickTab === t.id }"
            @click="quickTab = t.id"
          >
            {{ t.label }}
          </button>
        </div>
      </div>
      <div class="wl-topbar__center">
        <button type="button" class="wl-btn wl-btn--primary" @click="openWorkbench()">
          打开工作台
        </button>
        <button type="button" class="wl-btn" :disabled="loading" @click="loadStudies">
          刷新列表
        </button>
        <button type="button" class="wl-btn" :disabled="!selectedStudy" @click="triggerAi">
          发起 AI
        </button>
        <button
          type="button"
          class="wl-btn"
          :disabled="!selectedStudy"
          @click="openWorkbench()"
        >
          查看报告
        </button>
        <button type="button" class="wl-btn wl-btn--ghost" disabled title="后续">
          导出摘要
        </button>
        <button type="button" class="wl-btn wl-btn--ghost" disabled title="后续">
          更多
        </button>
      </div>
      <div class="wl-topbar__right">
        <span class="wl-pill" :class="{ ok: sysInference === 'Real' }">AI {{ sysInference }}</span>
        <span class="wl-role">{{ label || '临床用户' }}</span>
        <span class="wl-brand">MedImg PACS</span>
      </div>
    </header>

  <p v-if="hint" class="wl-hint">{{ hint }}</p>
  <p v-if="error" class="wl-error">{{ error }}</p>

    <!-- 区域 2：筛选 + 主列表 ~50% -->
    <section class="wl-main">
      <div class="wl-filter-row">
        <label>
          模态
          <select v-model="modalityFilter" class="wl-select">
            <option value="all">全部</option>
            <option value="CT">CT</option>
            <option value="MR">MR</option>
          </select>
        </label>
        <button type="button" class="wl-btn wl-btn--sm" :disabled="syncLoading" @click="syncOrthanc">
          {{ syncLoading ? '同步中…' : '同步 Orthanc' }}
        </button>
      </div>

      <div class="wl-table-wrap">
        <table class="wl-table">
          <thead>
            <tr>
              <th>检查状态</th>
              <th>AI 状态</th>
              <th>检查时间</th>
              <th>患者编号</th>
              <th>姓名</th>
              <th>性别</th>
              <th>年龄</th>
              <th>模态</th>
              <th>检查描述</th>
              <th>序列数</th>
              <th>报告状态</th>
              <th>归档</th>
              <th>操作</th>
            </tr>
          </thead>
          <tbody>
            <tr v-if="loading && !filteredRows.length">
              <td colspan="13" class="wl-empty-row">加载中…</td>
            </tr>
            <tr v-else-if="!filteredRows.length">
              <td colspan="13" class="wl-empty-row">暂无检查</td>
            </tr>
            <tr
              v-for="row in filteredRows"
              :key="row.study_instance_uid"
              class="wl-row"
              :class="{ selected: selectedUid === row.study_instance_uid }"
              @click="selectRow(row.study_instance_uid)"
              @dblclick="onRowDblClick(row.study_instance_uid)"
            >
              <td><span class="tag tag--muted">{{ row.check_status || '已登记' }}</span></td>
              <td>
                <span class="tag tag--lg" :class="rowAiTagClass(row.ai_status)">
                  {{ row.ai_status || '未发起' }}
                </span>
              </td>
              <td>{{ row.exam_time || row.study_date || '—' }}</td>
              <td class="col-id">{{ row.patient_id || '—' }}</td>
              <td class="col-name">{{ row.patient_name || '—' }}</td>
              <td>{{ row.patient_sex_display || row.sex || '未知' }}</td>
              <td>{{ row.age_display || '—' }}</td>
              <td>
                <span class="tag tag--mod tag--lg">{{ row.primaryModality }}</span>
              </td>
              <td class="col-desc col-emphasis" :title="row.study_description || ''">
                {{ row.study_description || '—' }}
                <span v-for="tg in rowTags(row)" :key="tg" class="tag tag--inline">{{ tg }}</span>
              </td>
              <td>{{ row.series_count ?? '—' }}</td>
              <td>{{ row.report_status || '无报告' }}</td>
              <td><span class="tag tag--muted">{{ row.archive_status || '—' }}</span></td>
              <td>
                <div class="wl-cell-actions">
                  <button 
                    type="button" 
                    class="wl-link" 
                    @click.stop="openEditPatient(row.patient_db_id)"
                    title="编辑患者信息"
                  >
                    编辑
                  </button>
                  <button 
                    type="button" 
                    class="wl-link wl-link--danger" 
                    @click.stop="openDeleteConfirm(row.patient_db_id)"
                    title="删除患者"
                  >
                    删除
                  </button>
                </div>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </section>

    <!-- 区域 3：下部三栏 ~40% -->
    <section class="wl-detail">
      <!-- 左 25% 检查信息 -->
      <aside class="wl-panel wl-panel--info">
        <h2 class="wl-panel__title">检查信息</h2>
        <template v-if="selectedStudy">
          <dl class="wl-dl">
            <dt>患者姓名</dt>
            <dd>{{ selectedStudy.patient_name || '—' }}</dd>
            <dt>患者编号</dt>
            <dd>{{ selectedStudy.patient_id || '—' }}</dd>
            <dt>性别</dt>
            <dd>{{ selectedStudy.patient_sex_display || selectedStudy.sex || '未知' }}</dd>
            <dt>年龄</dt>
            <dd>{{ selectedStudy.age_display || '—' }}</dd>
            <dt>检查时间</dt>
            <dd>{{ selectedStudy.exam_time || selectedStudy.study_date || '—' }}</dd>
            <dt>模态</dt>
            <dd>{{ selectedStudy.primaryModality }}</dd>
            <dt>Study UID</dt>
            <dd class="mono" :title="selectedStudy.study_instance_uid">
              {{ shortUid(selectedStudy.study_instance_uid) }}
            </dd>
            <dt>默认序列</dt>
            <dd>{{ selectedSeries?.series_description || '—' }}</dd>
            <dt>AI 摘要</dt>
            <dd>{{ aiSummary?.source || '—' }}</dd>
            <dt>报告</dt>
            <dd>{{ reportStatus }}</dd>
          </dl>
          <p v-if="selectedStudy.isMriSample" class="wl-sample-tag">MRI 样板 · PV 验证</p>
          <p v-if="selectedStudy.isCtSample" class="wl-sample-tag">CT 样板 · TotalSegmentator</p>
        </template>
        <p v-else class="wl-muted">请选择列表中的检查</p>
        <div class="wl-panel__actions">
          <button type="button" class="wl-btn wl-btn--primary wl-btn--block" @click="openWorkbench()">
            打开工作台
          </button>
          <button type="button" class="wl-btn wl-btn--block" :disabled="!selectedStudy" @click="triggerAi">
            发起 AI 分割
          </button>
          <button type="button" class="wl-btn wl-btn--block" :disabled="!selectedStudy" @click="openWorkbench()">
            查看标注
          </button>
          <button type="button" class="wl-btn wl-btn--block" :disabled="!selectedStudy" @click="loadStudies">
            刷新详情
          </button>
        </div>
      </aside>

      <!-- 中 50% 序列 / AI / 报告 -->
      <div class="wl-panel wl-panel--center">
        <div class="wl-subtabs">
          <button
            type="button"
            :class="{ active: detailTab === 'series' }"
            @click="detailTab = 'series'"
          >
            序列
          </button>
          <button type="button" :class="{ active: detailTab === 'ai' }" @click="detailTab = 'ai'">
            AI 分析
          </button>
          <button
            type="button"
            :class="{ active: detailTab === 'report' }"
            @click="detailTab = 'report'"
          >
            报告
          </button>
        </div>

        <div v-show="detailTab === 'series'" class="wl-subpanel">
          <div v-if="seriesLoading" class="wl-muted">序列加载中…</div>
          <table v-else-if="seriesList.length" class="wl-table wl-table--compact">
            <thead>
              <tr>
                <th>#</th>
                <th>序列描述</th>
                <th>模态</th>
                <th>图像数</th>
                <th>操作</th>
              </tr>
            </thead>
            <tbody>
              <tr
                v-for="(ser, idx) in seriesList"
                :key="ser.series_instance_uid"
                :class="{ selected: selectedSeriesUid === ser.series_instance_uid }"
                @click="selectSeries(ser.series_instance_uid)"
              >
                <td>{{ idx + 1 }}</td>
                <td>{{ ser.series_description || '—' }}</td>
                <td>{{ ser.modality || '—' }}</td>
                <td>{{ ser.instance_count }}</td>
                <td>
                  <button
                    type="button"
                    class="wl-link"
                    @click.stop="openWorkbench(selectedStudy?.study_instance_uid, ser.series_instance_uid)"
                  >
                    打开
                  </button>
                </td>
              </tr>
            </tbody>
          </table>
          <p v-else class="wl-muted">无序列数据</p>
        </div>

        <div v-show="detailTab === 'ai'" class="wl-subpanel">
          <div v-if="detailLoading" class="wl-muted">加载 AI 对象…</div>
          <template v-else-if="aiSummary">
            <dl class="wl-dl wl-dl--grid">
              <dt>metrics.source</dt>
              <dd>{{ aiSummary.source }}</dd>
              <dt>model_type</dt>
              <dd>{{ aiSummary.modelType }}</dd>
              <dt>modality</dt>
              <dd>{{ aiSummary.modality }}</dd>
              <dt>segment_count</dt>
              <dd>{{ aiSummary.segmentCount ?? '—' }}</dd>
              <dt>DICOM SEG</dt>
              <dd>{{ aiSummary.dicomSeg ? '已上传 Orthanc' : '无' }}</dd>
              <dt>annotation</dt>
              <dd>
                {{
                  bundle?.sets?.[0]?.version?.id
                    ? `version #${bundle.sets[0].version.id}`
                    : '—'
                }}
              </dd>
            </dl>
            <p v-if="selectedStudy?.isMriSample" class="wl-note">
              MRI 当前为 PV 过渡推理（Otsu）；非最终 nnU-Net 临床模型。
            </p>
          </template>
          <p v-else class="wl-muted">暂无 AI 标注 bundle（可选中 CT/MRI 样板 study）</p>
        </div>

        <div v-show="detailTab === 'report'" class="wl-subpanel">
          <p>状态：{{ reportStatus }}</p>
          <ul v-if="reports.length" class="wl-report-list">
            <li v-for="r in reports" :key="r.id">
              #{{ r.id }} · {{ r.status }} · {{ r.title || '报告' }}
            </li>
          </ul>
          <p v-else class="wl-muted">无报告文档（可在工作台生成）</p>
          <button type="button" class="wl-btn" :disabled="!selectedStudy" @click="openWorkbench()">
            在工作台编辑报告
          </button>
        </div>

        <div class="wl-center-actions">
          <button type="button" class="wl-btn wl-btn--sm" @click="openViewer">打开序列</button>
          <button type="button" class="wl-btn wl-btn--sm" @click="triggerAi">发起 AI</button>
          <button type="button" class="wl-btn wl-btn--sm" @click="openWorkbench()">查看 SEG</button>
          <button type="button" class="wl-btn wl-btn--sm" @click="openWorkbench()">查看标注</button>
        </div>
      </div>

      <!-- 右 25% 预览 -->
      <aside class="wl-panel wl-panel--preview">
        <h2 class="wl-panel__title">图像预览</h2>
        <div class="wl-preview-box">
          <div v-if="previewLoading" class="wl-preview-loading">加载中...</div>
          <img 
            v-else-if="previewImageUrl && !previewError"
            :src="previewImageUrl" 
            alt="预览"
            class="wl-preview-image"
            @load="onPreviewLoad"
            @error="onPreviewError"
          />
          <div v-else-if="previewError" class="wl-preview-error">预览加载失败</div>
          <div v-else class="wl-preview-placeholder">预览占位</div>
          <p v-if="selectedSeries" class="wl-preview-meta">
            {{ selectedSeries.modality }} · {{ selectedSeries.instance_count }} 张<br />
            {{ selectedSeries.series_description }}
          </p>
          <p class="wl-muted wl-preview-hint">
            {{
              selectedStudy?.primaryModality === 'US'
                ? '进入工作台查看 US 原生 2D 影像'
                : '进入工作台查看完整 OHIF 影像'
            }}
          </p>
        </div>
        <dl class="wl-dl wl-dl--compact">
          <dt>模态</dt>
          <dd>{{ selectedStudy?.primaryModality || '—' }}</dd>
          <dt>SEG</dt>
          <dd>{{ aiSummary?.dicomSeg ? '有' : '—' }}</dd>
          <dt>Annotation</dt>
          <dd>{{ bundle?.sets?.length ? '有' : '—' }}</dd>
          <dt>AI</dt>
          <dd>{{ aiSummary ? '已完成' : '—' }}</dd>
        </dl>
        <div class="wl-panel__actions">
          <button type="button" class="wl-btn wl-btn--block" @click="openViewer">打开阅片</button>
          <button type="button" class="wl-btn wl-btn--block" @click="openWorkbench()">查看 AI 结果</button>
        </div>
      </aside>
    </section>

    <!-- 区域 4：底部状态栏 ~5% -->
    <footer class="wl-statusbar">
      <span>Backend: {{ sysBackend }}</span>
      <span>Orthanc: {{ sysOrthanc }}</span>
      <span>Inference: {{ sysInference }}</span>
      <span>筛选: {{ quickTab }} / {{ modalityFilter }}</span>
      <span class="wl-statusbar__time">{{ clock }}</span>
      <button type="button" class="wl-statusbar__refresh" @click="pollSystemStatus">刷新状态</button>
    </footer>

    <!-- 患者编辑弹窗 -->
    <div v-if="showEditPatientModal" class="modal-overlay" @click.self="showEditPatientModal = false">
      <div class="modal">
        <h3 class="modal-title">编辑患者信息</h3>
        <div v-if="editModalLoading" class="modal-loading">加载中…</div>
        <template v-else-if="editingPatient">
          <div class="form-group">
            <label>患者编号</label>
            <input 
              type="text" 
              v-model="editForm.patient_id" 
              class="form-input"
              placeholder="患者编号"
            />
          </div>
          <div class="form-group">
            <label>姓名</label>
            <input 
              type="text" 
              v-model="editForm.patient_name" 
              class="form-input"
              placeholder="患者姓名"
            />
          </div>
          <div class="form-group">
            <label>性别</label>
            <select v-model="editForm.sex" class="form-select">
              <option :value="null">未知</option>
              <option value="M">男</option>
              <option value="F">女</option>
            </select>
          </div>
          <div class="form-group">
            <label>出生日期</label>
            <input 
              type="text" 
              v-model="editForm.birth_date" 
              class="form-input"
              placeholder="YYYYMMDD"
            />
          </div>
          <div class="modal-actions">
            <button type="button" class="wl-btn" @click="showEditPatientModal = false">取消</button>
            <button type="button" class="wl-btn wl-btn--primary" @click="savePatientEdit" :disabled="editModalLoading">
              {{ editModalLoading ? '保存中…' : '保存' }}
            </button>
          </div>
        </template>
      </div>
    </div>

    <!-- 删除确认弹窗 -->
    <div v-if="showDeleteConfirm" class="modal-overlay" @click.self="showDeleteConfirm = false">
      <div class="modal">
        <h3 class="modal-title">确认删除患者</h3>
        <p class="modal-text">此操作将删除该患者及其所有关联的检查数据。此操作不可恢复！</p>
        <div class="modal-actions">
          <button type="button" class="wl-btn" @click="showDeleteConfirm = false">取消</button>
          <button type="button" class="wl-btn wl-btn--primary" style="background: var(--wl-danger-bg); border-color: var(--wl-danger);" @click="confirmDelete" :disabled="deleteLoading">
            {{ deleteLoading ? '删除中…' : '确认删除' }}
          </button>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
/*
  深色医学影像工作站主题 — 与 OHIF 阅片区统一深蓝灰基调
  详见 docs/clinical-worklist-dark-theme.md
*/
.pacs-worklist {
  /* L0 页面底 */
  --wl-bg: #0f1419;
  /* L1 顶栏/底栏 */
  --wl-bar: #161c24;
  /* L2 主列表区、筛选带 */
  --wl-surface: #1a222d;
  /* L3 详情面板 */
  --wl-panel: #1e2733;
  /* L4 输入框、预览凹槽 */
  --wl-inset: #121820;
  /* L5 表头、悬停 */
  --wl-elevated: #232d3b;

  --wl-border: #2e3a4a;
  --wl-border-subtle: #243040;

  --wl-accent: #3d8fd4;
  --wl-accent-dim: #2a6a9e;
  --wl-accent-hover: #5aa8e8;
  --wl-accent-muted: rgba(61, 143, 212, 0.18);

  --wl-text-primary: #eef2f8;
  --wl-text-secondary: #b4c4d8;
  --wl-text-muted: #8a9bb0;

  /* 字号层级（可读性优先，表格正文 ≥14px） */
  --wl-fs-page-title: 18px;
  --wl-fs-section: 15px;
  --wl-fs-table-head: 13px;
  --wl-fs-body: 14px;
  --wl-fs-body-sm: 13px;
  --wl-fs-caption: 12px;
  --wl-fs-tag: 12px;
  --wl-fs-statusbar: 12px;
  --wl-lh-tight: 1.35;
  --wl-lh-body: 1.45;
  --wl-row-pad-y: 9px;
  --wl-row-pad-x: 10px;

  --wl-ok: #4caf82;
  --wl-ok-bg: rgba(76, 175, 130, 0.14);
  --wl-warn: #d4a84b;
  --wl-warn-bg: rgba(212, 168, 75, 0.12);
  --wl-danger: #c97070;
  --wl-danger-bg: rgba(201, 112, 112, 0.14);

  --wl-row-hover: rgba(61, 143, 212, 0.08);
  --wl-row-selected: rgba(61, 143, 212, 0.22);
  --wl-row-selected-border: #3d8fd4;

  display: flex;
  flex-direction: column;
  height: calc(100vh - 52px);
  min-height: 640px;
  margin: calc(-1 * var(--space-lg));
  background: var(--wl-bg);
  color: var(--wl-text-primary);
  font-size: var(--wl-fs-body);
  line-height: var(--wl-lh-body);
}

.wl-topbar {
  flex: 0 0 auto;
  min-height: 52px;
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 6px 12px;
  background: var(--wl-bar);
  border-bottom: 1px solid var(--wl-border);
}
.wl-topbar__left {
  flex: 1;
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
  min-width: 0;
}
.wl-topbar__center {
  display: flex;
  gap: 6px;
  flex-shrink: 0;
}
.wl-topbar__right {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-shrink: 0;
  font-size: var(--wl-fs-body-sm);
  color: var(--wl-text-secondary);
}
.wl-title {
  margin: 0;
  font-size: var(--wl-fs-page-title);
  font-weight: 700;
  letter-spacing: 0.02em;
  white-space: nowrap;
}
.wl-count {
  color: var(--wl-text-secondary);
  white-space: nowrap;
}
.wl-search {
  width: min(300px, 30vw);
  padding: 6px 10px;
  font-size: var(--wl-fs-body-sm);
  border: 1px solid var(--wl-border);
  border-radius: 2px;
  background: var(--wl-inset);
  color: var(--wl-text-primary);
}
.wl-search::placeholder {
  color: var(--wl-text-muted);
}
.wl-tabs {
  display: flex;
  gap: 2px;
}
.wl-tab {
  padding: 6px 10px;
  border: 1px solid transparent;
  background: transparent;
  color: var(--wl-text-secondary);
  cursor: pointer;
  border-radius: 2px;
  font-size: var(--wl-fs-body-sm);
  font-weight: 500;
}
.wl-tab:hover {
  color: var(--wl-text-primary);
  background: var(--wl-row-hover);
}
.wl-tab.active {
  background: var(--wl-inset);
  border-color: var(--wl-border);
  color: var(--wl-accent-hover);
}
.wl-btn {
  padding: 6px 12px;
  border: 1px solid var(--wl-border);
  background: var(--wl-elevated);
  color: var(--wl-text-primary);
  cursor: pointer;
  border-radius: 2px;
  font-size: var(--wl-fs-body-sm);
  font-weight: 500;
}
.wl-btn:hover:not(:disabled) {
  border-color: var(--wl-accent-dim);
  background: var(--wl-panel);
}
.wl-btn:disabled {
  opacity: 0.45;
  cursor: not-allowed;
}
.wl-btn--primary {
  background: var(--wl-accent-dim);
  border-color: var(--wl-accent);
  color: var(--wl-text-primary);
}
.wl-btn--primary:hover:not(:disabled) {
  background: var(--wl-accent);
  border-color: var(--wl-accent-hover);
}
.wl-btn--ghost {
  background: transparent;
}
.wl-btn--sm {
  padding: 3px 8px;
}
.wl-btn--block {
  width: 100%;
  margin-bottom: 4px;
}
.wl-pill {
  padding: 4px 8px;
  border: 1px solid var(--wl-border);
  border-radius: 2px;
  font-size: var(--wl-fs-body-sm);
  font-weight: 600;
}
.wl-role {
  font-size: var(--wl-fs-body-sm);
  color: var(--wl-text-secondary);
}
.wl-pill.ok {
  border-color: var(--wl-ok);
  background: var(--wl-ok-bg);
  color: var(--wl-ok);
}
.wl-brand {
  font-weight: 600;
  letter-spacing: 0.04em;
  color: var(--wl-accent-hover);
}
.wl-hint {
  margin: 0;
  padding: 6px 14px;
  background: var(--wl-ok-bg);
  color: var(--wl-ok);
  font-size: var(--wl-fs-body-sm);
  border-bottom: 1px solid var(--wl-border-subtle);
}
.wl-error {
  margin: 0;
  padding: 6px 14px;
  background: var(--wl-danger-bg);
  color: var(--wl-danger);
  font-size: var(--wl-fs-body-sm);
  border-bottom: 1px solid var(--wl-border-subtle);
}

.wl-main {
  flex: 1 1 50%;
  min-height: 0;
  display: flex;
  flex-direction: column;
  padding: 0 8px;
  background: var(--wl-bg);
}
.wl-filter-row {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 8px 6px;
  font-size: var(--wl-fs-body-sm);
  color: var(--wl-text-secondary);
  background: var(--wl-surface);
  border-bottom: 1px solid var(--wl-border-subtle);
}
.wl-select {
  margin-left: 4px;
  background: var(--wl-inset);
  color: var(--wl-text-primary);
  border: 1px solid var(--wl-border);
  border-radius: 2px;
  padding: 4px 8px;
  font-size: var(--wl-fs-body-sm);
}
.wl-table-wrap {
  flex: 1;
  overflow: auto;
  background: var(--wl-surface);
  border: 1px solid var(--wl-border);
  border-radius: 2px;
}
.wl-table {
  width: 100%;
  border-collapse: collapse;
  color: var(--wl-text-primary);
  font-size: var(--wl-fs-body);
}
.wl-table th {
  position: sticky;
  top: 0;
  z-index: 1;
  background: var(--wl-elevated);
  text-align: left;
  padding: 10px var(--wl-row-pad-x);
  border-bottom: 2px solid var(--wl-border);
  color: var(--wl-text-secondary);
  font-size: var(--wl-fs-table-head);
  font-weight: 700;
  letter-spacing: 0.02em;
  text-transform: none;
  white-space: nowrap;
}
.wl-table td {
  padding: var(--wl-row-pad-y) var(--wl-row-pad-x);
  border-bottom: 1px solid var(--wl-border-subtle);
  vertical-align: middle;
  line-height: var(--wl-lh-tight);
}
.col-name {
  font-weight: 600;
  color: var(--wl-text-primary);
}
.col-id {
  font-weight: 500;
  color: var(--wl-text-secondary);
}
.col-emphasis {
  font-weight: 500;
  color: var(--wl-text-primary);
  line-height: var(--wl-lh-body);
}
.wl-row {
  cursor: pointer;
  background: var(--wl-surface);
}
.wl-row:hover {
  background: var(--wl-row-hover);
}
.wl-row.selected {
  background: var(--wl-row-selected);
  box-shadow: inset 4px 0 0 var(--wl-row-selected-border);
}
.wl-row.selected td {
  color: var(--wl-text-primary);
}
.wl-table--compact {
  font-size: var(--wl-fs-body-sm);
}
.wl-table--compact tbody tr {
  cursor: pointer;
  background: var(--wl-panel);
}
.wl-table--compact tbody tr:hover {
  background: var(--wl-row-hover);
}
.wl-table--compact tr.selected {
  background: var(--wl-row-selected);
  box-shadow: inset 3px 0 0 var(--wl-row-selected-border);
}
.col-desc {
  max-width: 220px;
}
.tag {
  display: inline-block;
  padding: 3px 8px;
  border-radius: 2px;
  font-size: var(--wl-fs-tag);
  font-weight: 600;
  line-height: 1.2;
  border: 1px solid var(--wl-border);
  background: var(--wl-inset);
  color: var(--wl-text-secondary);
}
.tag--lg {
  padding: 4px 10px;
  font-size: var(--wl-fs-body-sm);
}
.tag--ok {
  border-color: rgba(76, 175, 130, 0.55);
  background: var(--wl-ok-bg);
  color: #6dd4a8;
}
.tag--warn {
  border-color: rgba(212, 168, 75, 0.55);
  background: var(--wl-warn-bg);
  color: #e8c06a;
}
.tag--danger {
  border-color: rgba(201, 112, 112, 0.55);
  background: var(--wl-danger-bg);
  color: var(--wl-danger);
}
.tag--mod {
  border-color: rgba(61, 143, 212, 0.55);
  background: var(--wl-accent-muted);
  color: var(--wl-accent-hover);
}
.tag--muted {
  color: var(--wl-text-secondary);
  font-weight: 500;
  border-color: var(--wl-border-subtle);
}
.tag--inline {
  margin-left: 4px;
}
.wl-empty-row {
  text-align: center;
  padding: 24px;
  color: var(--wl-text-muted);
}

.wl-detail {
  flex: 0 0 38%;
  min-height: 200px;
  display: grid;
  grid-template-columns: 1fr 2fr 1fr;
  gap: 6px;
  padding: 6px 8px 4px;
  border-top: 1px solid var(--wl-border);
  background: var(--wl-bg);
}
.wl-panel {
  background: var(--wl-panel);
  border: 1px solid var(--wl-border);
  border-radius: 2px;
  padding: 8px;
  min-height: 0;
  overflow: auto;
  display: flex;
  flex-direction: column;
}
.wl-panel__title {
  margin: 0 0 10px;
  font-size: var(--wl-fs-section);
  font-weight: 700;
  color: var(--wl-text-primary);
  border-bottom: 1px solid var(--wl-border-subtle);
  padding-bottom: 6px;
}
.wl-dl {
  margin: 0 0 10px;
  display: grid;
  grid-template-columns: 80px 1fr;
  gap: 6px 10px;
  font-size: var(--wl-fs-body-sm);
}
.wl-dl dt {
  color: var(--wl-text-secondary);
  font-weight: 500;
}
.wl-dl dd {
  margin: 0;
  word-break: break-all;
  color: var(--wl-text-primary);
}
.wl-dl--grid {
  grid-template-columns: 100px 1fr;
}
.wl-dl--compact {
  margin-top: auto;
  font-size: var(--wl-fs-caption);
}
.mono {
  font-family: ui-monospace, monospace;
  font-size: var(--wl-fs-caption);
}
.wl-muted {
  color: var(--wl-text-secondary);
  font-size: var(--wl-fs-body-sm);
}
.wl-sample-tag {
  margin: 0 0 10px;
  padding: 6px 8px;
  background: var(--wl-accent-muted);
  border-left: 3px solid var(--wl-accent);
  color: var(--wl-text-secondary);
  font-size: var(--wl-fs-caption);
  line-height: var(--wl-lh-body);
}
.wl-panel__actions {
  margin-top: auto;
  padding-top: 8px;
}
.wl-subtabs {
  display: flex;
  gap: 2px;
  margin-bottom: 8px;
}
.wl-subtabs button {
  flex: 1;
  padding: 8px 6px;
  border: 1px solid var(--wl-border);
  background: var(--wl-bar);
  color: var(--wl-text-secondary);
  cursor: pointer;
  font-size: var(--wl-fs-body-sm);
  font-weight: 600;
}
.wl-subtabs button:hover {
  color: var(--wl-text-primary);
}
.wl-subtabs button.active {
  background: var(--wl-inset);
  color: var(--wl-accent-hover);
  border-color: var(--wl-accent-dim);
}
.wl-subpanel {
  flex: 1;
  overflow: auto;
  min-height: 80px;
}
.wl-note {
  font-size: var(--wl-fs-caption);
  color: var(--wl-warn);
  margin-top: 8px;
  line-height: var(--wl-lh-body);
}
.wl-center-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 4px;
  margin-top: 8px;
  padding-top: 6px;
  border-top: 1px solid var(--wl-border);
}
.wl-link {
  background: none;
  border: none;
  color: var(--wl-accent-hover);
  cursor: pointer;
  text-decoration: underline;
  font-size: var(--wl-fs-body-sm);
  font-weight: 500;
}
.wl-preview-box {
  flex: 1;
  min-height: 100px;
  background: var(--wl-inset);
  border: 1px dashed var(--wl-border);
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  padding: 8px;
  text-align: center;
  margin-bottom: 8px;
}
.wl-preview-placeholder {
  margin: 0;
  color: var(--wl-text-secondary);
  font-size: var(--wl-fs-body-sm);
}
.wl-preview-meta {
  margin: 8px 0 0;
  font-size: var(--wl-fs-caption);
  color: var(--wl-text-secondary);
}
.wl-preview-hint {
  margin: 6px 0 0;
  font-size: var(--wl-fs-caption);
}

.wl-preview-loading,
.wl-preview-error {
  display: flex;
  align-items: center;
  justify-content: center;
  min-height: 150px;
  color: var(--wl-text-secondary);
  font-size: var(--wl-fs-caption);
}

.wl-preview-error {
  color: var(--wl-danger);
}

.wl-preview-image {
  width: 100%;
  max-height: 300px;
  object-fit: contain;
  background: #000;
  border: 1px solid var(--wl-border);
  border-radius: 4px;
}
.wl-report-list {
  margin: 8px 0;
  padding-left: 18px;
  font-size: var(--wl-fs-body-sm);
  line-height: var(--wl-lh-body);
}

.wl-statusbar {
  flex: 0 0 32px;
  display: flex;
  align-items: center;
  gap: 16px;
  padding: 0 14px;
  background: var(--wl-bar);
  border-top: 1px solid var(--wl-border);
  font-size: var(--wl-fs-statusbar);
  color: var(--wl-text-secondary);
}
.wl-statusbar__time {
  margin-left: auto;
}
.wl-statusbar__refresh {
  background: transparent;
  border: 1px solid var(--wl-border);
  color: var(--wl-text-secondary);
  padding: 4px 8px;
  cursor: pointer;
  font-size: var(--wl-fs-caption);
}

/* 单元格操作按钮 */
.wl-cell-actions {
  display: flex;
  gap: 8px;
  align-items: center;
}

.wl-link--danger {
  color: var(--wl-danger);
}

/* 弹窗 */
.modal-overlay {
  position: fixed;
  top: 0;
  left: 0;
  right: 0;
  bottom: 0;
  background: rgba(0, 0, 0, 0.6);
  display: flex;
  align-items: center;
  justify-content: center;
  z-index: 1000;
}

.modal {
  background: var(--wl-panel);
  border: 1px solid var(--wl-border);
  border-radius: 4px;
  padding: 24px;
  min-width: 400px;
  max-width: 500px;
}

.modal-title {
  margin: 0 0 20px 0;
  font-size: 18px;
  color: var(--wl-text-primary);
}

.modal-text {
  margin: 0 0 20px 0;
  color: var(--wl-text-secondary);
}

.modal-loading {
  text-align: center;
  padding: 20px;
  color: var(--wl-text-secondary);
}

.modal-actions {
  display: flex;
  justify-content: flex-end;
  gap: 12px;
  margin-top: 24px;
}

.form-group {
  margin-bottom: 16px;
}

.form-group label {
  display: block;
  margin-bottom: 6px;
  color: var(--wl-text-secondary);
  font-size: 13px;
}

.form-input,
.form-select {
  width: 100%;
  padding: 8px 12px;
  background: var(--wl-inset);
  border: 1px solid var(--wl-border);
  border-radius: 2px;
  color: var(--wl-text-primary);
  font-size: 14px;
  box-sizing: border-box;
}

.form-input:focus,
.form-select:focus {
  outline: none;
  border-color: var(--wl-accent);
}
</style>