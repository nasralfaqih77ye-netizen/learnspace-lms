<script setup>
import { computed, onMounted, ref } from 'vue'

const API = import.meta.env.VITE_API_URL || 'http://localhost:5000'
const overview = ref(null)
const users = ref([])
const loading = ref(true)
const saving = ref(false)
const error = ref('')
const notice = ref('')
const search = ref('')
const roleFilter = ref('all')
const statusFilter = ref('all')
const showCreate = ref(false)
const editingId = ref(null)

const blankForm = () => ({ name: '', email: '', password: '', role: 'student' })
const form = ref(blankForm())

const filteredUsers = computed(() => users.value.filter(user => {
  const q = search.value.trim().toLowerCase()
  const matchesSearch = !q || user.name.toLowerCase().includes(q) || user.email.toLowerCase().includes(q)
  const matchesRole = roleFilter.value === 'all' || user.role === roleFilter.value
  const matchesStatus = statusFilter.value === 'all' || (statusFilter.value === 'active' ? user.is_active : !user.is_active)
  return matchesSearch && matchesRole && matchesStatus
}))

async function csrfToken(){
  const response=await fetch(API+'/api/csrf-token',{credentials:'include'})
  const data=await response.json().catch(()=>({}))
  if(!response.ok||!data.csrf_token) throw new Error('Unable to initialize secure request token.')
  return data.csrf_token
}
async function api(path, options = {}) {
  const response = await fetch(`${API}${path}`, {
    credentials: 'include',
    headers: { 'Content-Type': 'application/json', ...(options.headers || {}), ...(['POST','PUT','PATCH','DELETE'].includes((options.method||'GET').toUpperCase()) ? {'X-CSRF-Token': await csrfToken()} : {}) },
    ...options,
  })
  const data = await response.json().catch(() => ({}))
  if (!response.ok) throw new Error(data.error || 'The request could not be completed.')
  return data
}

async function loadDashboard() {
  loading.value = true
  error.value = ''
  try {
    const [summary, people] = await Promise.all([
      api('/api/school-admin/overview'),
      api('/api/school-admin/users'),
    ])
    overview.value = summary
    users.value = people
  } catch (err) {
    error.value = err.message
  } finally {
    loading.value = false
  }
}

function startCreate() {
  editingId.value = null
  form.value = blankForm()
  showCreate.value = true
  error.value = ''
  notice.value = ''
}

function startEdit(person) {
  if (!['student', 'instructor'].includes(person.role)) return
  showCreate.value = false
  editingId.value = person.id
  form.value = { name: person.name, email: person.email, password: '', role: person.role }
  error.value = ''
  notice.value = ''
}

function cancelForm() {
  showCreate.value = false
  editingId.value = null
  form.value = blankForm()
}

async function saveUser() {
  saving.value = true
  error.value = ''
  notice.value = ''
  try {
    if (editingId.value) {
      await api(`/api/school-admin/users/${editingId.value}`, {
        method: 'PUT',
        body: JSON.stringify({ name: form.value.name, email: form.value.email, role: form.value.role }),
      })
      notice.value = 'User details updated successfully.'
    } else {
      await api('/api/school-admin/users', {
        method: 'POST',
        body: JSON.stringify(form.value),
      })
      notice.value = 'New user account created successfully.'
    }
    cancelForm()
    await loadDashboard()
  } catch (err) {
    error.value = err.message
  } finally {
    saving.value = false
  }
}

async function toggleStatus(person) {
  const next = !person.is_active
  const action = next ? 'activate' : 'deactivate'
  if (!window.confirm(`Are you sure you want to ${action} ${person.name}?`)) return
  error.value = ''
  notice.value = ''
  try {
    await api(`/api/school-admin/users/${person.id}/status`, {
      method: 'PATCH',
      body: JSON.stringify({ is_active: next }),
    })
    notice.value = `${person.name} has been ${next ? 'activated' : 'deactivated'}.`
    await loadDashboard()
  } catch (err) {
    error.value = err.message
  }
}

onMounted(loadDashboard)
</script>

<template>
  <main class="dashboard">
    <header class="heading">
      <div>
        <p class="eyebrow">SCHOOL CONTROL PANEL</p>
        <h1>School Dashboard</h1>
        <p v-if="overview">{{ overview.school.name }} · School ID {{ overview.school.id }}</p>
      </div>
      <button class="secondary" @click="loadDashboard" :disabled="loading">Refresh</button>
    </header>

    <p v-if="error" class="alert error" role="alert">{{ error }}</p>
    <p v-if="notice" class="alert success" role="status">{{ notice }}</p>
    <p v-if="loading" class="message">Loading school information...</p>

    <template v-else-if="overview">
      <section class="summary">
        <article><span>School</span><strong>{{ overview.school.name }}</strong></article>
        <article><span>Status</span><strong class="active">{{ overview.school.status }}</strong></article>
        <article><span>Total users</span><strong>{{ users.length }}</strong></article>
        <article><span>Courses</span><strong>{{ overview.courses.length }}</strong></article>
      </section>

      <section class="panel users-panel">
        <div class="section-heading">
          <div><p class="eyebrow">PEOPLE & ACCESS</p><h2>School User Management</h2>
          <p class="muted">Manage student and instructor accounts belonging to this school.</p></div>
          <button class="primary" @click="startCreate">+ Add user</button>
        </div>

        <form v-if="showCreate || editingId" class="user-form" @submit.prevent="saveUser">
          <div class="form-heading">
            <h3>{{ editingId ? 'Edit user details' : 'Create a new school user' }}</h3>
            <button type="button" class="text-button" @click="cancelForm">Cancel</button>
          </div>
          <div class="form-grid">
            <label>Full name<input v-model.trim="form.name" required maxlength="100" placeholder="Enter full name"></label>
            <label>Email address<input v-model.trim="form.email" type="email" required maxlength="255" placeholder="name@school.edu"></label>
            <label>Role
              <select v-model="form.role" required>
                <option value="student">Student</option>
                <option value="instructor">Instructor</option>
              </select>
            </label>
            <label v-if="!editingId">Temporary password
              <input v-model="form.password" type="password" required minlength="12" autocomplete="new-password" placeholder="At least 12 characters">
            </label>
          </div>
          <p v-if="!editingId" class="hint">The user can sign in with this email and password. Passwords are securely hashed before storage.</p>
          <button class="primary save-button" type="submit" :disabled="saving">{{ saving ? 'Saving...' : editingId ? 'Save changes' : 'Create account' }}</button>
        </form>

        <div class="filters">
          <input v-model="search" type="search" placeholder="Search by name or email..." aria-label="Search users">
          <select v-model="roleFilter" aria-label="Filter by role">
            <option value="all">All roles</option><option value="student">Students</option><option value="instructor">Instructors</option><option value="school_admin">School admins</option>
          </select>
          <select v-model="statusFilter" aria-label="Filter by status">
            <option value="all">All statuses</option><option value="active">Active</option><option value="inactive">Inactive</option>
          </select>
        </div>

        <div class="table-wrap">
          <table>
            <thead><tr><th>User</th><th>Role</th><th>Status</th><th>Actions</th></tr></thead>
            <tbody>
              <tr v-for="person in filteredUsers" :key="person.id">
                <td><strong>{{ person.name }}</strong><small>{{ person.email }}</small></td>
                <td><span class="role" :class="person.role">{{ person.role.replace('_', ' ') }}</span></td>
                <td><span class="status" :class="person.is_active ? 'enabled' : 'disabled'">{{ person.is_active ? 'Active' : 'Inactive' }}</span></td>
                <td>
                  <div v-if="['student', 'instructor'].includes(person.role)" class="actions">
                    <button class="action-edit" @click="startEdit(person)">Edit</button>
                    <button :class="person.is_active ? 'action-disable' : 'action-enable'" @click="toggleStatus(person)">{{ person.is_active ? 'Deactivate' : 'Activate' }}</button>
                  </div>
                  <span v-else class="muted">Protected account</span>
                </td>
              </tr>
              <tr v-if="!filteredUsers.length"><td colspan="4" class="empty">No users match your filters.</td></tr>
            </tbody>
          </table>
        </div>
        <p class="table-note">School Admin accounts are protected. Only student and instructor accounts can be edited or deactivated here.</p>
      </section>

      <section class="panel">
        <h2>Courses in your school</h2>
        <p v-if="!overview.courses.length" class="muted">No courses have been assigned to this school yet.</p>
        <div v-for="course in overview.courses" :key="course.id" class="course-row">
          <div><strong>{{ course.title }}</strong><small>{{ course.category }} · {{ course.level }} · {{ course.duration }}</small></div>
        </div>
      </section>
    </template>
  </main>
</template>

<style scoped>
.dashboard{max-width:1180px;margin:0 auto;padding:44px 5%;color:#17233d}.heading,.section-heading,.form-heading{display:flex;justify-content:space-between;align-items:center;gap:20px}.eyebrow{font-size:11px;letter-spacing:1.5px;font-weight:800;color:#5265e8;margin:0 0 8px}.heading h1{font-size:32px;margin:0 0 8px}.heading p:not(.eyebrow),.muted,.hint{color:#718096}.secondary,.primary{border:0;border-radius:8px;padding:11px 17px;font-weight:700;cursor:pointer}.secondary{background:#edf0ff;color:#4055d7}.primary{background:#5265e8;color:#fff}.primary:disabled{opacity:.6}.summary{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:16px;margin:26px 0}.summary article,.panel{background:#fff;border:1px solid #e8ecf4;border-radius:14px;padding:22px;box-shadow:0 8px 28px #17233d08}.summary article{display:grid;gap:10px;min-width:0}.summary article span,.table-wrap small,.course-row small{font-size:12px;color:#718096}.summary article strong{font-size:18px;overflow-wrap:anywhere}.active,.status.enabled{color:#067647}.panel{margin-top:20px}.panel h2{font-size:20px;margin:0 0 8px}.section-heading{align-items:flex-start}.section-heading .muted{margin:0;font-size:13px}.user-form{background:#f8f9ff;border:1px solid #e5e9ff;border-radius:12px;padding:18px;margin:22px 0}.form-heading h3{margin:0;font-size:16px}.text-button{border:0;background:transparent;color:#5265e8;cursor:pointer;font-weight:700}.form-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:14px;margin-top:12px}.form-grid label{font-size:13px;font-weight:650}.form-grid input,.form-grid select,.filters input,.filters select{box-sizing:border-box;width:100%;padding:11px 12px;border:1px solid #dce2ed;border-radius:8px;background:#fff;font:inherit;margin-top:7px}.hint,.table-note{font-size:12px;color:#718096}.save-button{min-width:180px;margin-top:8px}.filters{display:grid;grid-template-columns:minmax(180px,1fr) 170px 150px;gap:10px;margin:22px 0 14px}.filters input,.filters select{margin:0}.table-wrap{overflow-x:auto}table{width:100%;border-collapse:collapse;text-align:left;min-width:650px}th,td{padding:14px 12px;border-bottom:1px solid #edf0f5;font-size:13px}th{font-size:11px;text-transform:uppercase;letter-spacing:.6px;color:#718096}td:first-child strong,td:first-child small{display:block}td:first-child small{margin-top:5px}.role,.status{display:inline-block;padding:5px 9px;border-radius:20px;font-size:11px;font-weight:700;background:#eef2ff;color:#5265e8}.role.school_admin{background:#f3e8ff;color:#7e22ce}.status.disabled{background:#fff0f0;color:#b42318}.actions{display:flex;gap:7px;flex-wrap:wrap}.actions button{border:0;border-radius:7px;padding:7px 10px;font-size:12px;font-weight:650;cursor:pointer}.action-edit{background:#edf0ff;color:#4055d7}.action-disable{background:#fff0f0;color:#b42318}.action-enable{background:#ecfdf3;color:#067647}.empty{text-align:center;color:#718096;padding:26px}.table-note{margin:14px 0 0}.course-row{padding:14px 0;border-top:1px solid #edf0f5}.course-row div{display:grid;gap:5px}.message,.alert{padding:13px 15px;border-radius:8px}.error{background:#fff0f0;color:#b42318}.success{background:#ecfdf3;color:#067647}@media(max-width:760px){.summary{grid-template-columns:repeat(2,minmax(0,1fr))}.form-grid,.filters{grid-template-columns:1fr}.section-heading{flex-direction:column}.heading h1{font-size:27px}}@media(max-width:430px){.summary{grid-template-columns:1fr}.dashboard{padding:30px 4%}}
</style>
