<script setup>
import { computed, onMounted, ref } from 'vue'

const API = import.meta.env.VITE_API_URL || 'http://localhost:5000'
const courses = ref([])
const users = ref([])
const loading = ref(true)
const saving = ref(false)
const error = ref('')
const notice = ref('')
const search = ref('')
const statusFilter = ref('all')
const showForm = ref(false)
const editingId = ref(null)
const expandedCourseId = ref(null)
const instructors = ref([])
const enrollments = ref([])
const selectedInstructor = ref('')
const selectedStudent = ref('')
const blankCourse = () => ({ title: '', category: 'Development', duration: '', level: 'Beginner', description: '', status: 'draft' })
const form = ref(blankCourse())

const filteredCourses = computed(() => courses.value.filter(course => {
  const q = search.value.trim().toLowerCase()
  return (!q || course.title.toLowerCase().includes(q) || course.category.toLowerCase().includes(q))
    && (statusFilter.value === 'all' || course.status === statusFilter.value)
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
  if (!response.ok) throw new Error(data.error || 'Request failed.')
  return data
}

async function loadData() {
  loading.value = true
  error.value = ''
  try {
    const [courseRows, userRows] = await Promise.all([
      api('/api/school-admin/courses'),
      api('/api/school-admin/users'),
    ])
    courses.value = courseRows
    users.value = userRows
  } catch (err) {
    error.value = err.message
  } finally {
    loading.value = false
  }
}

function openCreate() {
  editingId.value = null
  form.value = blankCourse()
  showForm.value = true
  error.value = ''
  notice.value = ''
}

function openEdit(course) {
  editingId.value = course.id
  form.value = {
    title: course.title, category: course.category, duration: course.duration,
    level: course.level, description: course.description || '', status: course.status,
  }
  showForm.value = true
  error.value = ''
  notice.value = ''
}

function closeForm() {
  showForm.value = false
  editingId.value = null
  form.value = blankCourse()
}

async function saveCourse() {
  saving.value = true
  error.value = ''
  notice.value = ''
  try {
    const path = editingId.value ? `/api/school-admin/courses/${editingId.value}` : '/api/school-admin/courses'
    await api(path, {
      method: editingId.value ? 'PUT' : 'POST',
      body: JSON.stringify(form.value),
    })
    notice.value = editingId.value ? 'Course updated.' : 'Course created.'
    closeForm()
    await loadData()
  } catch (err) {
    error.value = err.message
  } finally {
    saving.value = false
  }
}

async function archiveCourse(course) {
  if (!window.confirm(`Archive "${course.title}"? It will no longer be available for new enrollment. Existing records are preserved.`)) return
  try {
    await api(`/api/school-admin/courses/${course.id}`, { method: 'DELETE' })
    notice.value = 'Course archived successfully.'
    await loadData()
    if (expandedCourseId.value === course.id) expandedCourseId.value = null
  } catch (err) {
    error.value = err.message
  }
}

async function toggleDetails(course) {
  error.value = ''
  if (expandedCourseId.value === course.id) {
    expandedCourseId.value = null
    return
  }
  expandedCourseId.value = course.id
  selectedInstructor.value = ''
  selectedStudent.value = ''
  try {
    const [assigned, enrolled] = await Promise.all([
      api(`/api/school-admin/courses/${course.id}/instructors`),
      api(`/api/school-admin/courses/${course.id}/enrollments`),
    ])
    instructors.value = assigned
    enrollments.value = enrolled
  } catch (err) {
    error.value = err.message
  }
}

async function assignInstructor(course) {
  if (!selectedInstructor.value) return
  try {
    await api(`/api/school-admin/courses/${course.id}/instructors`, {
      method: 'POST',
      body: JSON.stringify({ instructor_id: Number(selectedInstructor.value) }),
    })
    notice.value = 'Instructor assignment saved.'
    const rows = await api(`/api/school-admin/courses/${course.id}/instructors`)
    instructors.value = rows
    selectedInstructor.value = ''
    await loadData()
  } catch (err) {
    error.value = err.message
  }
}

async function removeInstructor(course, instructor) {
  if (!window.confirm(`Remove ${instructor.name} from this course?`)) return
  try {
    await api(`/api/school-admin/courses/${course.id}/instructors/${instructor.id}`, { method: 'DELETE' })
    instructors.value = instructors.value.filter(item => item.id !== instructor.id)
    notice.value = 'Instructor assignment removed.'
    await loadData()
  } catch (err) {
    error.value = err.message
  }
}

async function enrollStudent(course) {
  if (!selectedStudent.value) return
  try {
    await api(`/api/school-admin/courses/${course.id}/enrollments`, {
      method: 'POST',
      body: JSON.stringify({ student_id: Number(selectedStudent.value) }),
    })
    notice.value = 'Student enrolled successfully.'
    enrollments.value = await api(`/api/school-admin/courses/${course.id}/enrollments`)
    selectedStudent.value = ''
    await loadData()
  } catch (err) {
    error.value = err.message
  }
}

async function changeEnrollmentStatus(enrollment, status) {
  try {
    await api(`/api/school-admin/enrollments/${enrollment.id}`, {
      method: 'PATCH',
      body: JSON.stringify({ status }),
    })
    enrollments.value = enrollments.value.map(item => item.id === enrollment.id ? { ...item, status } : item)
    notice.value = 'Enrollment status updated.'
    await loadData()
  } catch (err) {
    error.value = err.message
  }
}

const availableInstructors = computed(() => users.value.filter(u => u.role === 'instructor' && u.is_active))
const availableStudents = computed(() => users.value.filter(u => u.role === 'student' && u.is_active))

onMounted(loadData)
</script>

<template>
  <main class="courses-page">
    <header class="page-heading">
      <div><p class="eyebrow">ACADEMIC MANAGEMENT</p><h1>Course Management</h1>
      <p>Create courses, assign instructors and manage student enrollment.</p></div>
      <div class="heading-actions">
        <button class="secondary" @click="loadData" :disabled="loading">Refresh</button>
        <button class="primary" @click="openCreate">+ Create course</button>
      </div>
    </header>

    <p v-if="error" class="alert error" role="alert">{{ error }}</p>
    <p v-if="notice" class="alert success" role="status">{{ notice }}</p>

    <form v-if="showForm" class="panel course-form" @submit.prevent="saveCourse">
      <div class="form-heading"><h2>{{ editingId ? 'Edit course' : 'Create a course' }}</h2>
        <button type="button" class="text-button" @click="closeForm">Cancel</button></div>
      <div class="form-grid">
        <label class="wide">Course title<input v-model.trim="form.title" required maxlength="200" placeholder="e.g. Introduction to Python"></label>
        <label>Category<select v-model="form.category" required><option>Development</option><option>Programming</option><option>AI & ML</option></select></label>
        <label>Duration<input v-model.trim="form.duration" required maxlength="50" placeholder="e.g. 8 weeks"></label>
        <label>Level<select v-model="form.level" required><option>Beginner</option><option>Intermediate</option><option>Advanced</option></select></label>
        <label>Status<select v-model="form.status" required><option value="draft">Draft</option><option value="published">Published</option><option value="archived">Archived</option></select></label>
        <label class="wide">Description<textarea v-model.trim="form.description" maxlength="10000" rows="4" placeholder="Describe the course objectives and content..."></textarea></label>
      </div>
      <button class="primary save" type="submit" :disabled="saving">{{ saving ? 'Saving...' : editingId ? 'Save changes' : 'Create course' }}</button>
    </form>

    <section class="panel catalog">
      <div class="catalog-heading"><div><h2>School courses</h2><p class="muted">{{ courses.length }} courses in this school</p></div></div>
      <div class="filters">
        <input v-model="search" type="search" placeholder="Search courses..." aria-label="Search courses">
        <select v-model="statusFilter" aria-label="Filter course status"><option value="all">All statuses</option><option value="draft">Draft</option><option value="published">Published</option><option value="archived">Archived</option></select>
      </div>
      <p v-if="loading" class="empty">Loading courses...</p>
      <p v-else-if="!filteredCourses.length" class="empty">No courses found. Create your first course.</p>
      <div v-else class="course-list">
        <article v-for="course in filteredCourses" :key="course.id" class="course-item">
          <div class="course-main">
            <div class="course-title"><h3>{{ course.title }}</h3><span class="status" :class="course.status">{{ course.status }}</span></div>
            <p>{{ course.category }} · {{ course.level }} · {{ course.duration }}</p>
            <p v-if="course.description" class="description">{{ course.description }}</p>
            <div class="metrics"><span><strong>{{ course.instructors.length }}</strong> instructors</span><span><strong>{{ course.enrollment_count }}</strong> active enrollments</span></div>
          </div>
          <div class="course-actions">
            <a class="action" :href="`/school-admin/courses/${course.id}/content`">Learning content</a>
            <a class="action" :href="`/school-admin/courses/${course.id}/assignments`">Assignments</a>
            <a class="action" :href="`/school-admin/courses/${course.id}/quizzes`">Quizzes</a>
            <a class="action" :href="`/school-admin/courses/${course.id}/grades`">Grades</a>
            <button class="action" @click="toggleDetails(course)">{{ expandedCourseId === course.id ? 'Hide details' : 'Manage people' }}</button>
            <button class="action" :disabled="course.status === 'archived'" @click="openEdit(course)">Edit</button>
            <button v-if="course.status !== 'archived'" class="action danger" @click="archiveCourse(course)">Archive</button>
          </div>

          <div v-if="expandedCourseId === course.id" class="people-panel">
            <section>
              <h4>Assigned instructors</h4>
              <div class="inline-form">
                <select v-model="selectedInstructor"><option value="">Choose an instructor</option><option v-for="teacher in availableInstructors" :key="teacher.id" :value="String(teacher.id)">{{ teacher.name }} · {{ teacher.email }}</option></select>
                <button class="primary small" :disabled="!selectedInstructor || course.status === 'archived'" @click="assignInstructor(course)">Assign</button>
              </div>
              <p v-if="!instructors.length" class="muted">No instructors assigned yet.</p>
              <div v-for="teacher in instructors" :key="teacher.id" class="person-row"><span>{{ teacher.name }} <small>{{ teacher.email }}</small></span><button class="text-danger" @click="removeInstructor(course, teacher)">Remove</button></div>
            </section>
            <section>
              <h4>Student enrollments</h4>
              <div class="inline-form">
                <select v-model="selectedStudent"><option value="">Choose a student</option><option v-for="student in availableStudents" :key="student.id" :value="String(student.id)">{{ student.name }} · {{ student.email }}</option></select>
                <button class="primary small" :disabled="!selectedStudent || course.status === 'archived'" @click="enrollStudent(course)">Enroll</button>
              </div>
              <p v-if="!enrollments.length" class="muted">No students enrolled yet.</p>
              <div v-for="enrollment in enrollments" :key="enrollment.id" class="person-row">
                <span>{{ enrollment.name }} <small>{{ enrollment.email }}</small></span>
                <select :value="enrollment.status" aria-label="Enrollment status" @change="changeEnrollmentStatus(enrollment, $event.target.value)"><option value="enrolled">Enrolled</option><option value="completed">Completed</option><option value="withdrawn">Withdrawn</option></select>
              </div>
            </section>
          </div>
        </article>
      </div>
    </section>
  </main>
</template>

<style scoped>
.courses-page{max-width:1180px;margin:0 auto;padding:44px 5%;color:#17233d}.page-heading,.heading-actions,.form-heading,.catalog-heading{display:flex;justify-content:space-between;align-items:center;gap:18px}.eyebrow{font-size:11px;letter-spacing:1.5px;font-weight:800;color:#5265e8;margin:0 0 8px}.page-heading h1{font-size:32px;margin:0 0 8px}.page-heading p:not(.eyebrow),.muted{color:#718096}.primary,.secondary{border:0;border-radius:8px;padding:11px 16px;font-weight:700;cursor:pointer}.primary{background:#5265e8;color:#fff}.secondary{background:#edf0ff;color:#4055d7}.primary:disabled{opacity:.5}.panel{background:#fff;border:1px solid #e8ecf4;border-radius:14px;padding:23px;margin-top:22px;box-shadow:0 8px 28px #17233d08}.panel h2{font-size:20px;margin:0 0 6px}.course-form{background:#fbfcff}.form-heading h2{margin:0}.text-button{border:0;background:transparent;color:#5265e8;font-weight:700;cursor:pointer}.form-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:15px;margin:20px 0}.form-grid label{font-size:13px;font-weight:650}.form-grid input,.form-grid select,.form-grid textarea,.filters input,.filters select,.inline-form select,.person-row select{box-sizing:border-box;width:100%;padding:11px 12px;border:1px solid #dce2ed;border-radius:8px;background:#fff;font:inherit;margin-top:7px}.form-grid textarea{resize:vertical}.wide{grid-column:1/-1}.save{min-width:170px}.catalog-heading .muted{font-size:13px;margin:0}.filters{display:grid;grid-template-columns:minmax(180px,1fr) 190px;gap:12px;margin:20px 0}.filters input,.filters select{margin:0}.course-item{padding:20px 0;border-top:1px solid #edf0f5;display:grid;grid-template-columns:minmax(0,1fr) auto;gap:15px}.course-title{display:flex;align-items:center;gap:10px;flex-wrap:wrap}.course-title h3{font-size:17px;margin:0}.status{font-size:11px;font-weight:750;padding:5px 9px;border-radius:20px;background:#eef2ff;color:#5265e8}.status.published{background:#ecfdf3;color:#067647}.status.archived{background:#fff0f0;color:#b42318}.course-main>p{font-size:13px;color:#718096;margin:8px 0}.course-main .description{color:#475569;line-height:1.5}.metrics{display:flex;gap:18px;flex-wrap:wrap;color:#718096;font-size:12px;margin-top:12px}.metrics strong{color:#17233d}.course-actions{display:flex;gap:7px;align-items:flex-start;flex-wrap:wrap}.action{border:0;border-radius:7px;padding:8px 10px;background:#edf0ff;color:#4055d7;font-weight:650;font-size:12px;cursor:pointer}.action:disabled{opacity:.5}.action.danger{background:#fff0f0;color:#b42318}.people-panel{grid-column:1/-1;background:#f8f9ff;border:1px solid #e8ecff;border-radius:12px;padding:18px;display:grid;grid-template-columns:1fr 1fr;gap:22px}.people-panel h4{margin:0 0 12px}.inline-form{display:flex;align-items:center;gap:8px;margin-bottom:12px}.inline-form select{margin:0;min-width:0}.small{white-space:nowrap;padding:10px 12px}.person-row{display:flex;justify-content:space-between;align-items:center;gap:10px;padding:10px 0;border-top:1px solid #e6eaf3;font-size:13px}.person-row small{display:block;color:#718096;margin-top:4px}.text-danger{border:0;background:transparent;color:#b42318;cursor:pointer}.person-row select{width:auto;min-width:125px;margin:0;padding:7px}.empty{padding:25px;text-align:center;color:#718096}.alert{padding:12px 15px;border-radius:8px}.error{background:#fff0f0;color:#b42318}.success{background:#ecfdf3;color:#067647}@media(max-width:850px){.course-item{grid-template-columns:1fr}.course-actions{justify-content:flex-start}.people-panel{grid-template-columns:1fr}}@media(max-width:600px){.page-heading,.heading-actions{align-items:flex-start;flex-direction:column}.page-heading h1{font-size:27px}.form-grid,.filters{grid-template-columns:1fr}.wide{grid-column:auto}.panel{padding:17px}.inline-form{align-items:stretch;flex-direction:column}}
</style>
