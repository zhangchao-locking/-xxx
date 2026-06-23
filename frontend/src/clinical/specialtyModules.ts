/** Clinical workbench specialty — minimal dynamic module matching. */

export type WorkbenchPanelId = 'ai' | 'annotation' | 'report'

export interface ClinicalSpecialtyModule {
  module_key: string
  display_name: string
  description: string
  defaultAlgorithm?: string
  /** Show these left panels (subset of ai/annotation/report) */
  panels: WorkbenchPanelId[]
  defaultPanel: WorkbenchPanelId
  match: {
    modalities?: string[]
    model_types?: string[]
    body_parts?: string[]
  }
}

export const CLINICAL_SPECIALTY_MODULES: ClinicalSpecialtyModule[] = [
  {
    module_key: 'radiology_general',
    display_name: '放射通用',
    description: 'CT/MR 通用阅片、分割与报告',
    defaultAlgorithm: 'default_organ',
    panels: ['ai', 'annotation', 'report'],
    defaultPanel: 'ai',
    match: { modalities: ['CT', 'MR', 'CTA'] },
  },
  {
    module_key: 'neuro_mri',
    display_name: '神经 MRI',
    description: '脑 MRI 病灶分割与精标注',
    defaultAlgorithm: 'brain_lesion_demo',
    panels: ['ai', 'annotation', 'report'],
    defaultPanel: 'ai',
    match: {
      modalities: ['MR'],
      model_types: ['brain_lesion_demo', 'mri_brain_flair_3d'],
      body_parts: ['brain'],
    },
  },
  {
    module_key: 'us_thyroid',
    display_name: '甲状腺超声',
    description: 'TN3K 2D US 分割与报告样板（OHIF 阅片 + 工作台 overlay）',
    defaultAlgorithm: 'us_thyroid_tn3k_nnunet',
    panels: ['ai', 'annotation', 'report'],
    defaultPanel: 'ai',
    match: {
      modalities: ['US'],
      model_types: ['us_thyroid_tn3k_nnunet', 'us_thyroid_tn3k_mkunet'],
      body_parts: ['THYROID'],
    },
  },
  {
    module_key: 'ortho_spine',
    display_name: '骨科脊柱',
    description: '脊柱专科分割（demo 接入样板）',
    defaultAlgorithm: 'spine_seg_demo',
    panels: ['ai', 'annotation', 'report'],
    defaultPanel: 'ai',
    match: {
      modalities: ['CT'],
      model_types: ['spine_seg_demo'],
      body_parts: ['spine'],
    },
  },
]

export const DEFAULT_SPECIALTY_ID = 'radiology_general'

export interface SpecialtyMatchContext {
  modalities?: string | null
  primaryModality?: string | null
  selectedModelType?: string | null
}

export function resolveSpecialtyModule(ctx: SpecialtyMatchContext): ClinicalSpecialtyModule {
  const mod = (ctx.primaryModality || ctx.modalities || '').toUpperCase()
  const model = ctx.selectedModelType || ''

  for (const m of CLINICAL_SPECIALTY_MODULES) {
    if (m.module_key === DEFAULT_SPECIALTY_ID) continue
    const mm = m.match
    if (mm.model_types?.includes(model)) return m
    if (mm.modalities?.some((x) => mod.includes(x.toUpperCase()))) {
      if (m.module_key === 'us_thyroid' && mod.includes('US')) return m
      if (m.module_key === 'neuro_mri' && mod.includes('MR')) return m
      if (m.module_key === 'ortho_spine' && mod.includes('CT') && model.includes('spine')) return m
    }
  }

  if (mod.includes('MR') && (model.startsWith('mri_') || model.includes('brain'))) {
    return CLINICAL_SPECIALTY_MODULES.find((x) => x.module_key === 'neuro_mri')!
  }

  return CLINICAL_SPECIALTY_MODULES.find((x) => x.module_key === DEFAULT_SPECIALTY_ID)!
}