<script setup>
import { onMounted, ref } from 'vue'

const API = import.meta.env.VITE_API_URL || 'http://localhost:5000'
async function csrfToken() { const r=await fetch(API+'/api/csrf-token',{credentials:'include'}); const d=await r.json(); if(!r.ok||!d.csrf_token) throw new Error('Secure request initialization failed.'); return d.csrf_token }
const schools = ref([])
const loading = ref(true)
const saving = ref(false)
const adminSaving = ref(false)
const error = ref('')
const success = ref('')
const form = ref({ name: '', email: '', slug: '' })
const adminForm = ref({ school_id: '', name: '', email: '', password: '' })

async function loadSchools() {
  loading.value = true
  error.value = ''
  try {
    const response = await fetch(`${API}/api/admin/schools`, { credentials: 'include' })
    const data = await response.json()
    if (!response.ok) throw new Error(data.error || 'Could not load schools.')
    schools.value = data
    if (!adminForm.value.school_id && data.length) adminForm.value.school_id = String(data[0].id)
  } catch (err) {
    error.value = err.message
  } finally {
    loading.value = false
  }
}

async function createSchool() {
  saving.value = true
  error.value = ''
  success.value = ''
  try {
    const response = await fetch(`${API}/api/admin/schools`, {
      method: 'POST', credentials: 'include',
      headers: { 'Content-Type': 'application/json', 'X-CSRF-Token': await csrfToken() },
      body: JSON.stringify(form.value),
    })
    const data = await response.json()
    if (!response.ok) throw new Error(data.error || 'Could not create school.')
    success.value = 'School created successfully.'
    form.value = { name: '', email: '', slug: '' }
    await loadSchools()
  } catch (err) {
    error.value = err.message
  } finally {
    saving.value = false
  }
}

async function createSchoolAdmin() {
  adminSaving.value = true
  error.value = ''
  success.value = ''
  try {
    const response = await fetch(`${API}/api/admin/schools/${adminForm.value.school_id}/admins`, {
      method: 'POST', credentials: 'include',
      headers: { 'Content-Type': 'application/json', 'X-CSRF-Token': await csrfToken() },
      body: JSON.stringify({
        name: adminForm.value.name,
        email: adminForm.value.email,
        password: adminForm.value.password,
      }),
    })
    const data = await response.json()
    if (!response.ok) throw new Error(data.error || 'Could not create school administrator.')
    success.value = `School Admin account created for ${data.user.name} (School ID: ${data.user.school_id}).`
    adminForm.value = { ...adminForm.value, name: '', email: '', password: '' }
    await loadSchools()
  } catch (err) {
    error.value = err.message
  } finally {
    adminSaving.value = false
  }
}

async function updateStatus(school, status) {
  error.value = ''
  success.value = ''
  try {
    const response = await fetch(`${API}/api/admin/schools/${school.id}/status`, {
      method: 'PATCH', credentials: 'include',
      headers: { 'Content-Type': 'application/json', 'X-CSRF-Token': await csrfToken() },
      body: JSON.stringify({ status }),
    })
    const data = await response.json()
    if (!response.ok) throw new Error(data.error || 'Could not update school.')
    success.value = `Status updated for ${school.name}.`
    await loadSchools()
  } catch (err) {
    error.value = err.message
  }
}

onMounted(loadSchools)
</script>

<template>
  <section class="admin-page">
    <header class="page-heading">
      <div><p class="eyebrow">PLATFORM CONTROL</p><h1>Schools Management</h1>
      <p>Create schools and manage their platform access.</p></div>
      <button class="refresh" @click="loadSchools" :disabled="loading">Refresh</button>
    </header>

    <p v-if="error" class="notice error">{{ error }}</p>
    <p v-if="success" class="notice success">{{ success }}</p>

    <div class="admin-grid">
      <form class="panel create-panel" @submit.prevent="createSchool">
        <h2>Create a school</h2>
        <label>School name<input v-model.trim="form.name" required maxlength="150" placeholder="e.g. LearnSpace Academy"></label>
        <label>Contact email<input v-model.trim="form.email" type="email" required maxlength="255" placeholder="admin@school.edu"></label>
        <label>School slug<input v-model.trim="form.slug" required maxlength="180" pattern="[A-Za-z0-9-]+" placeholder="learnspace-academy"></label>
        <small>Slug is the school's unique platform identifier.</small>
        <button class="primary" type="submit" :disabled="saving">{{ saving ? 'Creating...' : 'Create school' }}</button>
      </form>

      <section class="panel schools-panel">
        <div class="panel-heading"><h2>Registered schools</h2><span>{{ schools.length }} total</span></div>
        <p v-if="loading" class="empty">Loading schools...</p>
        <p v-else-if="!schools.length" class="empty">No schools created yet.</p>
        <div v-else class="school-list">
          <article v-for="school in schools" :key="school.id" class="school-row">
            <div class="school-info">
              <strong>{{ school.name }}</strong><span>{{ school.email }} · /{{ school.slug }}</span>
              <small>{{ school.user_count }} users · {{ school.course_count }} courses</small>
            </div>
            <div class="school-actions">
              <span class="status" :class="school.status">{{ school.status }}</span>
              <button v-if="school.status !== 'active'" @click="updateStatus(school, 'active')">Activate</button>
              <button v-if="school.status !== 'suspended'" class="muted" @click="updateStatus(school, 'suspended')">Suspend</button>
              <button v-if="school.status === 'suspended'" class="muted" @click="updateStatus(school, 'rejected')">Reject</button>
            </div>
          </article>
        </div>
      </section>
    </div>

    <form v-if="schools.length" class="panel admin-form" @submit.prevent="createSchoolAdmin">
      <h2>Create a School Admin account</h2>
      <p class="form-help">The account will be linked to the selected school and receive the school_admin role.</p>
      <label>School
        <select v-model="adminForm.school_id" required>
          <option v-for="school in schools" :key="school.id" :value="String(school.id)" :disabled="school.status !== 'active'">
            {{ school.name }} ({{ school.status }})
          </option>
        </select>
      </label>
      <div class="admin-fields">
        <label>Administrator name<input v-model.trim="adminForm.name" required maxlength="100" placeholder="Full name"></label>
        <label>Email<input v-model.trim="adminForm.email" type="email" required maxlength="255" placeholder="manager@school.edu"></label>
        <label>Temporary password<input v-model="adminForm.password" type="password" required minlength="12" autocomplete="new-password" placeholder="At least 12 characters"></label>
      </div>
      <button class="primary admin-submit" type="submit" :disabled="adminSaving || !adminForm.school_id">
        {{ adminSaving ? 'Creating account...' : 'Create School Admin' }}
      </button>
    </form>
  </section>
</template>

<style scoped>
.admin-page{max-width:1250px;margin:0 auto;padding:48px 6%;color:#17233d}.page-heading,.panel-heading{display:flex;align-items:center;justify-content:space-between;gap:20px}.eyebrow{color:#5265e8;font-size:11px;font-weight:800;letter-spacing:1.5px}.page-heading h1{font-size:32px;margin:8px 0}.page-heading p{color:#718096}.panel{background:white;border:1px solid #e8ecf4;border-radius:16px;padding:24px;box-shadow:0 8px 28px #17233d08}.admin-grid{display:grid;grid-template-columns:minmax(260px,.8fr) minmax(0,1.5fr);gap:22px;margin-top:28px}.panel h2{font-size:18px;margin:0 0 22px}.create-panel label,.admin-form label{display:block;font-size:13px;font-weight:650;margin:16px 0}.create-panel input,.admin-form input,.admin-form select{box-sizing:border-box;display:block;width:100%;padding:12px;margin-top:7px;border:1px solid #dce2ed;border-radius:8px;font:inherit;background:white}.create-panel small{color:#718096}.primary,.refresh{border:0;border-radius:8px;padding:12px 17px;background:#5265e8;color:white;font-weight:700;cursor:pointer}.primary{width:100%;margin-top:20px}.primary:disabled,.refresh:disabled{opacity:.6}.panel-heading span,.empty,.form-help{color:#718096;font-size:13px}.school-row{display:flex;justify-content:space-between;align-items:center;gap:15px;padding:18px 0;border-top:1px solid #edf0f5}.school-info{display:grid;gap:5px;min-width:0}.school-info span,.school-info small{font-size:12px;color:#718096;overflow-wrap:anywhere}.school-actions{display:flex;align-items:center;justify-content:flex-end;gap:7px;flex-wrap:wrap}.school-actions button{border:0;border-radius:7px;padding:7px 10px;background:#5265e8;color:white;cursor:pointer}.school-actions button.muted{background:#edf0f5;color:#475569}.status{font-size:11px;font-weight:700;padding:5px 8px;border-radius:20px;background:#eef2ff;color:#5265e8}.status.suspended,.status.rejected{background:#fff0f0;color:#b42318}.notice{padding:12px 15px;border-radius:8px}.notice.error{background:#fff0f0;color:#b42318}.notice.success{background:#ecfdf3;color:#067647}.refresh{background:#edf0ff;color:#4055d7}.admin-form{margin-top:24px}.admin-form h2{margin-bottom:6px}.form-help{margin:0 0 14px}.admin-fields{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:16px}.admin-submit{max-width:320px}@media(max-width:850px){.admin-grid,.admin-fields{grid-template-columns:1fr}.page-heading{align-items:flex-start}}@media(max-width:560px){.school-row{align-items:flex-start;flex-direction:column}.school-actions{justify-content:flex-start}.page-heading h1{font-size:26px}}
</style>
