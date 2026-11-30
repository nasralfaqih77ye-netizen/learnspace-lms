<script setup>
import { ref } from 'vue'
import { useRouter, RouterLink } from 'vue-router'

const router = useRouter()
const name = ref('')
const email = ref('')
const password = ref('')
const errorMessage = ref('')
const loading = ref(false)

async function register() {
  errorMessage.value = ''
  loading.value = true

  try {
    const response = await fetch((import.meta.env.VITE_API_URL||'http://localhost:5000')+'/api/register', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        name: name.value,
        email: email.value,
        password: password.value,
      }),
    })

    const data = await response.json()

    if (!response.ok) {
      errorMessage.value = data.error || 'Registration failed.'
      return
    }

    router.push('/login')
  } catch {
    errorMessage.value = 'Cannot connect to the server.'
  } finally {
    loading.value = false
  }
}
</script>

<template>
  <main class="auth-page">
    <form class="auth-card" @submit.prevent="register">
      <h1>Create Account</h1>
      <p>Join LearnSpace LMS and start learning.</p>

      <label for="name">Full Name</label>
      <input
        id="name"
        v-model.trim="name"
        type="text"
        placeholder="Enter your full name"
        autocomplete="name"
        maxlength="100"
        required
      />

      <label for="email">Email</label>
      <input
        id="email"
        v-model.trim="email"
        type="email"
        placeholder="Enter your email address"
        autocomplete="email"
        required
      />

      <label for="password">Password</label>
      <input
        id="password"
        v-model="password"
        type="password"
        placeholder="Create a password (minimum 8 characters)"
        autocomplete="new-password"
        minlength="8"
        required
      />

      <p v-if="errorMessage" class="error">{{ errorMessage }}</p>

      <button type="submit" :disabled="loading">
        {{ loading ? 'Creating account...' : 'Register' }}
      </button>

      <p class="switch-link">
        Already registered?
        <RouterLink to="/login">Login</RouterLink>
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
  margin-bottom: 8px;
  color: #172554;
}
.auth-card > p {
  color: #64748b;
}
label {
  display: block;
  margin-top: 18px;
  margin-bottom: 6px;
}
input {
  box-sizing: border-box;
  width: 100%;
  padding: 12px;
  border: 1px solid #cbd5e1;
  border-radius: 8px;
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
  cursor: pointer;
}
button:disabled {
  opacity: 0.6;
  cursor: wait;
}
.error {
  color: #dc2626;
}
.switch-link {
  margin-top: 20px;
  text-align: center;
}
a {
  color: #2563eb;
}

<style scoped>
/* Your existing CSS remains here */

input::placeholder {
  color: #94a3b8;
  opacity: 1;
}
</style>
