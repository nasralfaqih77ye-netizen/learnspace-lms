<script setup>
import { ref } from 'vue'
import { useRouter, RouterLink } from 'vue-router'

const router = useRouter()
const API = import.meta.env.VITE_API_URL || 'http://localhost:5000'

const email = ref('')
const password = ref('')
const errorMessage = ref('')
const loading = ref(false)

const emit = defineEmits(['login-success'])

async function login() {
  errorMessage.value = ''
  loading.value = true

  try {
    const tokenResponse = await fetch(API+'/api/csrf-token', { credentials: 'include' })
    const tokenData = await tokenResponse.json()
    if (!tokenResponse.ok || !tokenData.csrf_token) throw new Error('Unable to initialize secure login.')
    const response = await fetch(API+'/api/login', {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        'X-CSRF-Token': tokenData.csrf_token,
      },
      credentials: 'include',
      body: JSON.stringify({
        email: email.value,
        password: password.value,
      }),
    })

    const data = await response.json()

    if (!response.ok) {
      errorMessage.value = data.error || 'Login failed.'
      return
    }

    // Save user information for frontend convenience.
    localStorage.setItem('lmsUser', JSON.stringify(data.user))

    const redirectPath = router.currentRoute.value.query.redirect

    const destination =
      typeof redirectPath === 'string' && redirectPath.startsWith('/') ? redirectPath : '/'

    // Update the parent component's user state.
    emit('login-success')

    // Navigate to the destination.
    await router.replace(destination)
  } catch (error) {
    console.error('Login error:', error)
    errorMessage.value = 'Cannot connect to the server. Please try again.'
  } finally {
    loading.value = false
  }
}
</script>

<template>
  <main class="auth-page">
    <form class="auth-card" @submit.prevent="login">
      <h1>Welcome Back</h1>
      <p class="subtitle">Sign in to continue learning.</p>

      <label for="email">Email</label>
      <input
        id="email"
        v-model.trim="email"
        type="email"
        autocomplete="email"
        placeholder="Enter your email"
        required
      />

      <label for="password">Password</label>
      <input
        id="password"
        v-model="password"
        type="password"
        autocomplete="current-password"
        placeholder="Enter your password"
        required
      />

      <p v-if="errorMessage" class="error" role="alert">
        {{ errorMessage }}
      </p>

      <button type="submit" :disabled="loading">
        {{ loading ? 'Signing in...' : 'Login' }}
      </button>

      <p class="switch-link">
        Don't have an account?
        <RouterLink to="/register">Register</RouterLink>
      </p>
    </form>
  </main>
</template>

<style scoped>
.auth-page {
  min-height: 80vh;
  display: grid;
  place-items: center;
  padding: 24px;
  background: #f4f7fb;
}

.auth-card {
  width: 100%;
  max-width: 420px;
  padding: 32px;
  border-radius: 16px;
  background: white;
  box-shadow: 0 8px 30px #00000012;
}

h1 {
  margin: 0 0 8px;
  color: #172554;
  font-size: 28px;
  font-weight: 500;
}

.subtitle {
  margin: 0 0 22px;
  color: #64748b;
  font-size: 14px;
}

label {
  display: block;
  margin-top: 18px;
  margin-bottom: 6px;
  color: #64748b;
  font-size: 14px;
}

input {
  box-sizing: border-box;
  width: 100%;
  padding: 12px;
  border: 1px solid #cbd5e1;
  border-radius: 8px;
  background: white;
  color: #172554;
  font: inherit;
  outline: none;
}

input:focus {
  border-color: #5265e8;
  box-shadow: 0 0 0 3px #5265e81a;
}

button {
  width: 100%;
  margin-top: 22px;
  padding: 12px;
  border: 0;
  border-radius: 8px;
  background: #2563eb;
  color: white;
  font-weight: bold;
  font-size: 14px;
  cursor: pointer;
}

button:hover:not(:disabled) {
  background: #1d4ed8;
}

button:disabled {
  opacity: 0.6;
  cursor: wait;
}

.error {
  margin-top: 14px;
  color: #dc2626;
  font-size: 14px;
}

.switch-link {
  margin-top: 20px;
  color: #64748b;
  font-size: 14px;
  text-align: center;
}

a {
  color: #2563eb;
  text-decoration: none;
}

a:hover {
  text-decoration: underline;
}
</style>
