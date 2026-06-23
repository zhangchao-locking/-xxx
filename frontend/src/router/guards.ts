import type { Router } from 'vue-router'
import { isPortalLoggedIn, portalFromPath, type Portal } from '@/stores/auth'
import { loginPath } from '@/api/authApi'

const LOGIN_ROUTE_NAMES = new Set(['patientLogin', 'clinicalLogin', 'researchLogin'])

function requiredPortal(path: string): Portal | null {
  return portalFromPath(path)
}

export function setupAuthGuards(router: Router) {
  router.beforeEach((to, _from, next) => {
    if (to.path === '/' || to.path === '/portal') {
      next()
      return
    }

    const portal = requiredPortal(to.path)
    if (!portal) {
      next()
      return
    }

    if (LOGIN_ROUTE_NAMES.has(String(to.name))) {
      if (isPortalLoggedIn(portal)) {
        const redirect = (to.query.redirect as string) || defaultHome(portal)
        next(redirect)
        return
      }
      next()
      return
    }

    if (!isPortalLoggedIn(portal)) {
      next({ path: loginPath(portal), query: { redirect: to.fullPath } })
      return
    }

    next()
  })
}

function defaultHome(portal: Portal): string {
  if (portal === 'patient') return '/patient/exams'
  if (portal === 'clinical') return '/clinical/worklist'
  return '/research'
}