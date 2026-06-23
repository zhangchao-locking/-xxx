import { createRouter, createWebHistory } from 'vue-router'
import ClinicalLayout from '@/layout/ClinicalLayout.vue'
import PatientLayout from '@/layout/PatientLayout.vue'
import ResearchLayout from '@/layout/ResearchLayout.vue'

const router = createRouter({
  history: createWebHistory(),
  routes: [
    {
      path: '/',
      name: 'portal',
      component: () => import('@/views/portal/PortalView.vue'),
      meta: { title: '平台门户' },
    },
    {
      path: '/portal',
      redirect: '/',
    },
    {
      path: '/clinical',
      component: ClinicalLayout,
      redirect: '/clinical/worklist',
      children: [
        {
          path: 'login',
          name: 'clinicalLogin',
          component: () => import('@/views/clinical/ClinicalLoginView.vue'),
          meta: { title: '临床登录', public: true },
        },
        {
          path: 'import',
          name: 'clinicalImport',
          component: () => import('@/views/data/ImportView.vue'),
          meta: { title: 'DICOM 导入' },
        },
        {
          path: 'worklist',
          name: 'clinicalWorklist',
          component: () => import('@/views/clinical/ClinicalWorklist.vue'),
          meta: { title: '临床工作列表' },
        },
        {
          path: 'viewer',
          name: 'clinicalViewer',
          component: () => import('@/views/data/OhifBrowserView.vue'),
          meta: { title: '影像浏览', fullscreen: true },
        },
        {
          path: 'workbench',
          name: 'clinicalWorkbench',
          component: () => import('@/views/clinical/ClinicalWorkbench.vue'),
          meta: { title: '临床工作台' },
        },
        {
          path: 'segmentation',
          redirect: (to) => ({
            path: '/clinical/workbench',
            query: to.query.studyUID ? { studyUID: to.query.studyUID } : {},
          }),
        },
        {
          path: 'report',
          redirect: (to) => ({
            path: '/clinical/workbench',
            query: to.query.studyUID ? { studyUID: to.query.studyUID } : {},
          }),
        },
      ],
    },
    {
      path: '/data/import',
      redirect: '/clinical/import',
    },
    {
      path: '/data/patients',
      redirect: '/clinical/worklist',
    },
    {
      path: '/data/viewer',
      redirect: (to) => ({
        path: '/clinical/viewer',
        query: to.query,
      }),
    },
    {
      path: '/patient',
      component: PatientLayout,
      redirect: '/patient/login',
      children: [
        {
          path: 'login',
          name: 'patientLogin',
          component: () => import('@/views/patient/PatientLoginView.vue'),
          meta: { title: '患者登录' },
        },
        {
          path: 'exams',
          name: 'patientExams',
          component: () => import('@/views/patient/PatientExamsView.vue'),
          meta: { title: '我的检查' },
        },
        {
          path: 'exams/:studyUID',
          name: 'patientExamDetail',
          component: () => import('@/views/patient/PatientExamDetailView.vue'),
          meta: { title: '检查详情' },
        },
        {
          path: 'viewer',
          name: 'patientViewer',
          component: () => import('@/views/patient/PatientViewerView.vue'),
          meta: { title: '影像浏览' },
        },
        {
          path: 'reports',
          name: 'patientReports',
          component: () => import('@/views/patient/PatientReportsView.vue'),
          meta: { title: '我的报告' },
        },
        {
          path: 'reports/:reportId',
          name: 'patientReportDetail',
          component: () => import('@/views/patient/PatientReportDetailView.vue'),
          meta: { title: '报告详情' },
        },
      ],
    },
    {
      path: '/research',
      component: ResearchLayout,
      children: [
        {
          path: 'login',
          name: 'researchLogin',
          component: () => import('@/views/research/ResearchLoginView.vue'),
          meta: { title: '科研登录', public: true },
        },
        {
          path: '',
          name: 'researchHome',
          component: () => import('@/views/research/ResearchHomeView.vue'),
          meta: { title: '科研入口' },
        },
        {
          path: 'datasets',
          name: 'researchDatasets',
          component: () => import('@/views/research/ResearchDatasetsView.vue'),
          meta: { title: '数据集' },
        },
        {
          path: 'datasets/:id',
          name: 'researchDatasetDetail',
          component: () => import('@/views/research/ResearchDatasetDetailView.vue'),
          meta: { title: '数据集详情' },
        },
        {
          path: 'cases',
          name: 'researchCases',
          component: () => import('@/views/research/ResearchCasesView.vue'),
          meta: { title: '病例筛选' },
        },
        {
          path: 'experiments',
          name: 'researchExperiments',
          component: () => import('@/views/research/ResearchExperimentsView.vue'),
          meta: { title: '实验' },
        },
        {
          path: 'auto-research',
          name: 'researchAutoResearch',
          component: () => import('@/views/research/ResearchAutoResearchView.vue'),
          meta: { title: '自动科研' },
        },
        {
          path: 'literature',
          name: 'researchLiterature',
          component: () => import('@/views/research/ResearchLiteratureView.vue'),
          meta: { title: '论文文献' },
        },
      ],
    },
  ],
})

export default router