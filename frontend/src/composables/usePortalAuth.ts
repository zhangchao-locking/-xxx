import { computed } from 'vue'
import { useRouter } from 'vue-router'
import {
  isPortalLoggedIn,
  logoutPortal,
  portalSessionLabel,
  type Portal,
} from '@/stores/auth'
import { loginPath } from '@/api/authApi'

export function usePortalAuth(portal: Portal) {
  const router = useRouter()
  const label = computed(() => portalSessionLabel(portal))
  const loggedIn = computed(() => isPortalLoggedIn(portal))

  function logout() {
    logoutPortal(portal)
    router.push(loginPath(portal))
  }

  return { label, loggedIn, logout }
}