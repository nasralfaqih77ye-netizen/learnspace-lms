<script setup>
import { ref, onMounted } from 'vue'
import { RouterLink, RouterView, useRouter } from 'vue-router'

const router = useRouter()
const API = import.meta.env.VITE_API_URL || 'http://localhost:5000'
const user = ref(null)
const loggingOut = ref(false)

async function checkSession() {
  try {
    const response = await fetch(API+'/api/me', {
      method: 'GET',
      credentials: 'include',
    })

    if (!response.ok) {
      user.value = null
      localStorage.removeItem('lmsUser')
      return
    }

    const data = await response.json()
    user.value = data.user ?? null
  } catch (error) {
    console.error('Could not check login session:', error)
    user.value = null
  }
}

async function handleLoginSuccess() {
  await checkSession()
}

async function logout() {
  if (loggingOut.value) return

  loggingOut.value = true

  try {
    const tokenResponse = await fetch(API+'/api/csrf-token', { credentials: 'include' })
    const tokenData = await tokenResponse.json()
    if (!tokenResponse.ok || !tokenData.csrf_token) throw new Error('Secure logout initialization failed')
    const response = await fetch(API+'/api/logout', {
      method: 'POST', credentials: 'include',
      headers: { 'X-CSRF-Token': tokenData.csrf_token },
    })

    if (!response.ok) {
      throw new Error('Logout failed')
    }

    user.value = null
    localStorage.removeItem('lmsUser')

    await router.push('/login')
  } catch (error) {
    console.error('Could not log out:', error)
    alert('Unable to log out. Please try again.')
  } finally {
    loggingOut.value = false
  }
}

onMounted(() => {
  checkSession()
})
</script>

<template>
  <div class="app">
    <header class="navbar">
      <RouterLink class="brand" to="/">
        <span class="brand-icon">L</span>
        LearnSpace
      </RouterLink>

      <nav>
        <RouterLink to="/" exact-active-class="active">Home</RouterLink>
        <RouterLink to="/courses" active-class="active">Courses</RouterLink>
        <RouterLink to="/about" active-class="active">About</RouterLink>
        <RouterLink v-if="user?.role === 'super_admin'" to="/admin" active-class="active">Admin Dashboard</RouterLink>
        <RouterLink v-if="user?.role === 'super_admin'" to="/admin/schools" active-class="active">Manage Schools</RouterLink>
        <RouterLink v-if="user?.role === 'school_admin'" to="/school-admin" active-class="active">School Dashboard</RouterLink>
        <RouterLink v-if="user?.role === 'school_admin'" to="/school-admin/courses" active-class="active">Manage Courses</RouterLink>
        <RouterLink v-if="user?.role === 'instructor'" to="/instructor" active-class="active">Instructor Dashboard</RouterLink>
        <RouterLink v-if="user?.role === 'instructor'" to="/instructor/courses" active-class="active">My Teaching</RouterLink>
        <RouterLink v-if="user?.role === 'student'" to="/student" active-class="active">Student Dashboard</RouterLink>
        <RouterLink v-if="user?.role === 'student'" to="/student/courses" active-class="active">My Learning</RouterLink>
        <RouterLink v-if="user" to="/notifications" active-class="active">Notifications</RouterLink>
        <RouterLink v-if="user?.role === 'student'" to="/student/certificates" active-class="active">Certificates</RouterLink>
        <RouterLink v-if="user?.role === 'school_admin'" to="/school-admin/analytics" active-class="active">Analytics</RouterLink>
        <RouterLink v-if="user?.role === 'school_admin'" to="/school-admin/audit-logs" active-class="active">Audit Logs</RouterLink>
      </nav>

      <div class="account-actions">
        <span v-if="user" class="welcome-user"> Hi, {{ user.name }} </span>

        <button
          v-if="user"
          class="login-button"
          type="button"
          :disabled="loggingOut"
          @click="logout"
        >
          {{ loggingOut ? 'Logging out...' : 'Logout' }}
        </button>

        <RouterLink v-else class="login-button" to="/login"> Sign In </RouterLink>
      </div>
    </header>

    <main class="page-content">
      <RouterView @login-success="handleLoginSuccess" />
    </main>

    <footer>© 2026 LearnSpace · Online Learning Platform</footer>
  </div>
</template>

<style>
* {
  box-sizing: border-box;
}

html,
body,
#app {
  width: 100%;
  min-height: 100%;
  margin: 0;
}

body {
  min-width: 320px;
  font-family: Inter, 'Segoe UI', Arial, sans-serif;
}

.app {
  width: 100%;
  min-height: 100vh;
  display: flex;
  flex-direction: column;
}

.page-content {
  flex: 1;
}

a {
  color: inherit;
  text-decoration: none;
}

.navbar {
  min-height: 78px;
  padding: 0 7%;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 24px;
  background: white;
  border-bottom: 1px solid #edf0f5;
}

.brand {
  display: flex;
  align-items: center;
  gap: 10px;
  color: #17233d;
  font-size: 21px;
  font-weight: 800;
  white-space: nowrap;
}

.brand-icon {
  display: grid;
  place-items: center;
  width: 36px;
  height: 36px;
  color: white;
  background: #5265e8;
  border-radius: 11px;
}

.navbar nav {
  display: flex;
  align-items: center;
  justify-content: center;
  flex: 1;
  min-width: 0;
  gap: clamp(12px, 1.7vw, 25px);
  color: #69758b;
  font-size: 13px;
  white-space: nowrap;
}

.navbar nav a.active,
.navbar nav a:hover {
  color: #5265e8;
}

.account-actions {
  display: flex;
  align-items: center;
  justify-content: flex-end;
  gap: 12px;
}

.welcome-user {
  color: #334155;
  font-size: 14px;
  font-weight: 600;
}

.login-button {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  white-space: nowrap;
  flex-shrink: 0;
  padding: 12px 19px;
  border: 0;
  border-radius: 9px;
  background: #edf0ff;
  color: #4055d7;
  font-weight: 650;
  cursor: pointer;
  font-family: inherit;
  font-size: 14px;
}

.login-button:disabled {
  opacity: 0.6;
  cursor: wait;
}

footer {
  padding: 25px;
  background: #f7f8fc;
  color: #718096;
  font-size: 12px;
  text-align: center;
}

@media (max-width: 900px) {
  .navbar {
    padding-left: 4%;
    padding-right: 4%;
    gap: 14px;
  }
  .navbar nav {
    gap: 13px;
    font-size: 12px;
  }
  .welcome-user {
    max-width: 145px;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }
}

@media (max-width: 650px) {
  .navbar {
    min-height: auto;
    padding: 13px 16px 10px;
    flex-wrap: wrap;
    row-gap: 12px;
  }
  .brand { font-size: 19px; }
  .account-actions { margin-left: auto; }
  .welcome-user {
    max-width: 105px;
    font-size: 11px;
  }
  .login-button { padding: 10px 13px; font-size: 12px; }
  .navbar nav {
    order: 3;
    flex: 0 0 100%;
    width: 100%;
    justify-content: flex-start;
    gap: 22px;
    padding: 3px 0 7px;
    overflow-x: auto;
    overscroll-behavior-x: contain;
    scrollbar-width: none;
  }
  .navbar nav::-webkit-scrollbar { display: none; }
}
</style>
