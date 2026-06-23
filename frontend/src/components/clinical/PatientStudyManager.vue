<script setup lang="ts">
import { ref, watch, onMounted } from 'vue'
import {
  listPatients,
  createPatient,
  updatePatient,
  deletePatient,
  listStudies,
  createStudy,
  updateStudy,
  deleteStudy,
  type Patient,
  type Study,
} from '@/api/clinicalApi'

interface Props {
  visible: boolean
}

const props = defineProps<Props>()
const emit = defineEmits<{
  close: []
}>()

const activeTab = ref<'patients' | 'studies'>('patients')

// Patient state
const patients = ref<Patient[]>([])
const loadingPatients = ref(false)
const patientForm = ref<Partial<Patient>>({})
const showPatientDialog = ref(false)
const editingPatientId = ref<number | null>(null)
const deletingPatientId = ref<number | null>(null)

// Study state
const studies = ref<Study[]>([])
const loadingStudies = ref(false)
const studyForm = ref<Partial<Study>>({})
const showStudyDialog = ref(false)
const editingStudyId = ref<number | null>(null)
const deletingStudyId = ref<number | null>(null)

async function loadPatients() {
  loadingPatients.value = true
  try {
    patients.value = await listPatients()
  } finally {
    loadingPatients.value = false
  }
}

async function loadStudies() {
  loadingStudies.value = true
  try {
    studies.value = await listStudies()
  } finally {
    loadingStudies.value = false
  }
}

function openAddPatient() {
  patientForm.value = {}
  editingPatientId.value = null
  showPatientDialog.value = true
}

function openEditPatient(patient: Patient) {
  patientForm.value = { ...patient }
  editingPatientId.value = patient.id
  showPatientDialog.value = true
}

async function savePatient() {
  try {
    if (editingPatientId.value) {
      await updatePatient(editingPatientId.value, patientForm.value)
    } else {
      if (!patientForm.value.patient_id) return
      await createPatient({
        patient_id: patientForm.value.patient_id,
        patient_name: patientForm.value.patient_name || undefined,
        sex: patientForm.value.sex || undefined,
        birth_date: patientForm.value.birth_date || undefined,
      })
    }
    await loadPatients()
    showPatientDialog.value = false
  } catch (e) {
    console.error('Failed to save patient', e)
  }
}

function confirmDeletePatient(patient: Patient) {
  deletingPatientId.value = patient.id
}

async function doDeletePatient() {
  if (deletingPatientId.value === null) return
  try {
    await deletePatient(deletingPatientId.value)
    await loadPatients()
    deletingPatientId.value = null
  } catch (e) {
    console.error('Failed to delete patient', e)
  }
}

function openAddStudy() {
  studyForm.value = {}
  editingStudyId.value = null
  showStudyDialog.value = true
}

function openEditStudy(study: Study) {
  studyForm.value = { ...study }
  editingStudyId.value = study.id
  showStudyDialog.value = true
}

async function saveStudy() {
  try {
    if (editingStudyId.value) {
      await updateStudy(editingStudyId.value, studyForm.value)
    } else {
      if (!studyForm.value.study_instance_uid || studyForm.value.patient_id === undefined) return
      await createStudy({
        study_instance_uid: studyForm.value.study_instance_uid,
        patient_id: studyForm.value.patient_id,
        accession_number: studyForm.value.accession_number || undefined,
        study_date: studyForm.value.study_date || undefined,
        study_description: studyForm.value.study_description || undefined,
        modalities: studyForm.value.modalities || undefined,
      })
    }
    await loadStudies()
    showStudyDialog.value = false
  } catch (e) {
    console.error('Failed to save study', e)
  }
}

function confirmDeleteStudy(study: Study) {
  deletingStudyId.value = study.id
}

async function doDeleteStudy() {
  if (deletingStudyId.value === null) return
  try {
    await deleteStudy(deletingStudyId.value)
    await loadStudies()
    deletingStudyId.value = null
  } catch (e) {
    console.error('Failed to delete study', e)
  }
}

onMounted(() => {
  if (props.visible) {
    loadPatients()
    loadStudies()
  }
})

watch(() => props.visible, (newVal) => {
  if (newVal) {
    loadPatients()
    loadStudies()
  }
})
</script>

<template>
  <div v-if="visible" class="modal-backdrop" @click.self="emit('close')">
    <div class="modal-content">
      <div class="modal-header">
        <h2>患者 & 检查管理</h2>
        <button class="btn-close" @click="emit('close')">&times;</button>
      </div>

      <div class="modal-body">
        <div class="tabs">
          <button
            :class="['tab', { active: activeTab === 'patients' }]"
            @click="activeTab = 'patients'"
          >
            患者
          </button>
          <button
            :class="['tab', { active: activeTab === 'studies' }]"
            @click="activeTab = 'studies'"
          >
            检查
          </button>
        </div>

        <!-- Patients Tab -->
        <div v-if="activeTab === 'patients'" class="tab-content">
          <div class="toolbar">
            <button class="btn btn-primary" @click="openAddPatient">
              + 新增患者
            </button>
            <button class="btn" @click="loadPatients" :disabled="loadingPatients">
              刷新
            </button>
          </div>

          <div class="table-wrapper">
            <table v-if="!loadingPatients" class="data-table">
              <thead>
                <tr>
                  <th>患者ID</th>
                  <th>姓名</th>
                  <th>性别</th>
                  <th>出生日期</th>
                  <th>操作</th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="p in patients" :key="p.id">
                  <td>{{ p.patient_id }}</td>
                  <td>{{ p.patient_name || '-' }}</td>
                  <td>{{ p.sex || '-' }}</td>
                  <td>{{ p.birth_date || '-' }}</td>
                  <td>
                    <button class="btn btn-sm" @click="openEditPatient(p)">编辑</button>
                    <button class="btn btn-sm btn-danger" @click="confirmDeletePatient(p)">删除</button>
                  </td>
                </tr>
              </tbody>
            </table>
            <div v-else class="loading">加载中...</div>
          </div>
        </div>

        <!-- Studies Tab -->
        <div v-if="activeTab === 'studies'" class="tab-content">
          <div class="toolbar">
            <button class="btn btn-primary" @click="openAddStudy">
              + 新增检查
            </button>
            <button class="btn" @click="loadStudies" :disabled="loadingStudies">
              刷新
            </button>
          </div>

          <div class="table-wrapper">
            <table v-if="!loadingStudies" class="data-table">
              <thead>
                <tr>
                  <th>Study UID</th>
                  <th>患者ID</th>
                  <th>检查日期</th>
                  <th>检查描述</th>
                  <th>模态</th>
                  <th>操作</th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="s in studies" :key="s.id">
                  <td class="uid">{{ s.study_instance_uid }}</td>
                  <td>{{ patients.find(p => p.id === s.patient_id)?.patient_id || s.patient_id }}</td>
                  <td>{{ s.study_date || '-' }}</td>
                  <td>{{ s.study_description || '-' }}</td>
                  <td>{{ s.modalities || '-' }}</td>
                  <td>
                    <button class="btn btn-sm" @click="openEditStudy(s)">编辑</button>
                    <button class="btn btn-sm btn-danger" @click="confirmDeleteStudy(s)">删除</button>
                  </td>
                </tr>
              </tbody>
            </table>
            <div v-else class="loading">加载中...</div>
          </div>
        </div>
      </div>

      <div class="modal-footer">
        <button class="btn" @click="emit('close')">关闭</button>
      </div>

      <!-- Patient Dialog -->
      <div v-if="showPatientDialog" class="form-dialog-backdrop" @click.self="showPatientDialog = false">
        <div class="form-dialog">
          <h3>{{ editingPatientId ? '编辑患者' : '新增患者' }}</h3>
          <form @submit.prevent="savePatient">
            <div class="form-group">
              <label>患者 ID *</label>
              <input v-model="patientForm.patient_id" type="text" required />
            </div>
            <div class="form-group">
              <label>姓名</label>
              <input v-model="patientForm.patient_name" type="text" />
            </div>
            <div class="form-group">
              <label>性别</label>
              <select v-model="patientForm.sex">
                <option value="">请选择</option>
                <option value="M">男</option>
                <option value="F">女</option>
              </select>
            </div>
            <div class="form-group">
              <label>出生日期</label>
              <input v-model="patientForm.birth_date" type="text" placeholder="YYYY-MM-DD" />
            </div>
            <div class="form-actions">
              <button type="button" class="btn" @click="showPatientDialog = false">取消</button>
              <button type="submit" class="btn btn-primary">保存</button>
            </div>
          </form>
        </div>
      </div>

      <!-- Study Dialog -->
      <div v-if="showStudyDialog" class="form-dialog-backdrop" @click.self="showStudyDialog = false">
        <div class="form-dialog">
          <h3>{{ editingStudyId ? '编辑检查' : '新增检查' }}</h3>
          <form @submit.prevent="saveStudy">
            <div class="form-group">
              <label>Study UID *</label>
              <input v-model="studyForm.study_instance_uid" type="text" required />
            </div>
            <div class="form-group">
              <label>患者 *</label>
              <select v-model="studyForm.patient_id" required>
                <option :value="undefined">请选择</option>
                <option v-for="p in patients" :key="p.id" :value="p.id">
                  {{ p.patient_name || p.patient_id }}
                </option>
              </select>
            </div>
            <div class="form-group">
              <label>检查日期</label>
              <input v-model="studyForm.study_date" type="text" placeholder="YYYY-MM-DD" />
            </div>
            <div class="form-group">
              <label>检查描述</label>
              <input v-model="studyForm.study_description" type="text" />
            </div>
            <div class="form-group">
              <label>模态</label>
              <select v-model="studyForm.modalities">
                <option value="">请选择</option>
                <option value="CT">CT</option>
                <option value="MR">MRI</option>
                <option value="US">US</option>
              </select>
            </div>
            <div class="form-actions">
              <button type="button" class="btn" @click="showStudyDialog = false">取消</button>
              <button type="submit" class="btn btn-primary">保存</button>
            </div>
          </form>
        </div>
      </div>

      <!-- Delete Confirm -->
      <div v-if="deletingPatientId !== null" class="confirm-backdrop" @click.self="deletingPatientId = null">
        <div class="confirm-dialog">
          <p>确定要删除这个患者吗？</p>
          <div class="confirm-actions">
            <button class="btn" @click="deletingPatientId = null">取消</button>
            <button class="btn btn-danger" @click="doDeletePatient">删除</button>
          </div>
        </div>
      </div>
      <div v-if="deletingStudyId !== null" class="confirm-backdrop" @click.self="deletingStudyId = null">
        <div class="confirm-dialog">
          <p>确定要删除这个检查吗？</p>
          <div class="confirm-actions">
            <button class="btn" @click="deletingStudyId = null">取消</button>
            <button class="btn btn-danger" @click="doDeleteStudy">删除</button>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.modal-backdrop {
  position: fixed;
  inset: 0;
  background: rgba(0, 0, 0, 0.7);
  display: flex;
  align-items: center;
  justify-content: center;
  z-index: 1000;
}

.modal-content {
  background: #1a222d;
  border: 1px solid #2e3a4a;
  border-radius: 4px;
  width: 800px;
  max-width: 90vw;
  max-height: 90vh;
  display: flex;
  flex-direction: column;
  color: #eef2f8;
}

.modal-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 16px;
  border-bottom: 1px solid #2e3a4a;
}

.modal-header h2 {
  margin: 0;
  font-size: 18px;
}

.btn-close {
  background: transparent;
  border: none;
  color: #9eb0c4;
  font-size: 24px;
  cursor: pointer;
  padding: 0 8px;
}

.btn-close:hover {
  color: #eef2f8;
}

.modal-body {
  padding: 16px;
  overflow-y: auto;
  flex: 1;
}

.modal-footer {
  padding: 16px;
  border-top: 1px solid #2e3a4a;
  display: flex;
  justify-content: flex-end;
  gap: 8px;
}

.tabs {
  display: flex;
  gap: 4px;
  margin-bottom: 16px;
}

.tab {
  padding: 8px 16px;
  border: 1px solid #2e3a4a;
  background: #161c24;
  color: #9eb0c4;
  cursor: pointer;
  border-radius: 2px;
}

.tab:hover {
  background: #232d3b;
}

.tab.active {
  background: #232d3b;
  color: #5aa8e8;
  border-color: #3d8fd4;
}

.tab-content {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.toolbar {
  display: flex;
  gap: 8px;
}

.table-wrapper {
  border: 1px solid #2e3a4a;
  border-radius: 2px;
  overflow-x: auto;
  background: #161c24;
}

.data-table {
  width: 100%;
  border-collapse: collapse;
}

.data-table th,
.data-table td {
  padding: 10px 12px;
  text-align: left;
  border-bottom: 1px solid #2e3a4a;
}

.data-table th {
  background: #232d3b;
  color: #9eb0c4;
  font-weight: 600;
}

.data-table td {
  color: #eef2f8;
}

.uid {
  font-family: ui-monospace, monospace;
  font-size: 12px;
  max-width: 200px;
  overflow: hidden;
  text-overflow: ellipsis;
}

.loading {
  padding: 40px;
  text-align: center;
  color: #9eb0c4;
}

.btn {
  padding: 6px 12px;
  border: 1px solid #2e3a4a;
  background: #232d3b;
  color: #eef2f8;
  cursor: pointer;
  border-radius: 2px;
  font-size: 13px;
}

.btn:hover:not(:disabled) {
  border-color: #3d8fd4;
  background: #1e2733;
}

.btn:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}

.btn-primary {
  background: #2a6a9e;
  border-color: #3d8fd4;
}

.btn-primary:hover:not(:disabled) {
  background: #3d8fd4;
}

.btn-sm {
  padding: 3px 8px;
  font-size: 12px;
  margin-right: 4px;
}

.btn-danger {
  border-color: #c97070;
  color: #c97070;
}

.btn-danger:hover:not(:disabled) {
  background: rgba(201, 112, 112, 0.2);
}

.form-dialog-backdrop,
.confirm-backdrop {
  position: fixed;
  inset: 0;
  background: rgba(0, 0, 0, 0.7);
  display: flex;
  align-items: center;
  justify-content: center;
  z-index: 1100;
}

.form-dialog,
.confirm-dialog {
  background: #1a222d;
  border: 1px solid #2e3a4a;
  border-radius: 4px;
  padding: 24px;
  width: 400px;
  max-width: 90vw;
  color: #eef2f8;
}

.form-dialog h3,
.confirm-dialog p {
  margin-top: 0;
}

.form-group {
  margin-bottom: 16px;
}

.form-group label {
  display: block;
  margin-bottom: 6px;
  color: #9eb0c4;
  font-size: 13px;
}

.form-group input,
.form-group select {
  width: 100%;
  padding: 8px 10px;
  border: 1px solid #2e3a4a;
  border-radius: 2px;
  background: #161c24;
  color: #eef2f8;
  font-size: 14px;
  box-sizing: border-box;
}

.form-group input::placeholder {
  color: #667a94;
}

.form-actions {
  display: flex;
  justify-content: flex-end;
  gap: 8px;
  margin-top: 24px;
}

.confirm-actions {
  display: flex;
  justify-content: flex-end;
  gap: 8px;
  margin-top: 24px;
}
</style>
