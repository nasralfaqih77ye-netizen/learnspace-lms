<script setup>
import { onMounted, ref } from 'vue'
const catalog = ref([])
const enrolled = ref([])
const loading = ref(true)
const error = ref('')
const notice = ref('')
const API=import.meta.env.VITE_API_URL||'http://localhost:5000'
async function csrfToken(){
  const response=await fetch(API+'/api/csrf-token',{credentials:'include'})
  const data=await response.json().catch(()=>({}))
  if(!response.ok||!data.csrf_token) throw new Error('Unable to initialize secure request token.')
  return data.csrf_token
}
async function api(path, options = {}) {
  const response = await fetch(`${API}${path}`, { credentials:'include', headers:{'Content-Type':'application/json', ...(['POST','PUT','PATCH','DELETE'].includes((options.method||'GET').toUpperCase()) ? {'X-CSRF-Token': await csrfToken()} : {})}, ...options })
  const data = await response.json().catch(()=>({}))
  if (!response.ok) throw new Error(data.error || 'Request failed.')
  return data
}
async function load() {
  loading.value = true
  error.value = ''
  try {
    const [available, mine] = await Promise.all([api('/api/student/catalog'), api('/api/student/courses')])
    catalog.value = available
    enrolled.value = mine
  } catch(err) { error.value = err.message } finally { loading.value = false }
}
async function enroll(course) {
  error.value = ''
  notice.value = ''
  try {
    await api('/api/student/enrollments', { method:'POST', body:JSON.stringify({course_id:course.id}) })
    notice.value = 'You have successfully enrolled in this course.'
    await load()
  } catch(err) { error.value = err.message }
}
onMounted(load)
</script>
<template>
  <main class="page">
    <p class="eyebrow">STUDENT LEARNING SPACE</p><h1>My Learning</h1>
    <p class="muted">Explore published courses from your school and manage your learning.</p>
    <p v-if="error" class="alert error">{{ error }}</p><p v-if="notice" class="alert success">{{ notice }}</p>
    <p v-if="loading">Loading courses...</p>
    <template v-else>
      <section><h2>My enrolled courses</h2><div class="grid">
        <article v-for="course in enrolled" :key="course.id" class="card"><span class="status">{{ course.enrollment_status }}</span><h3>{{ course.title }}</h3><p>{{ course.description || 'No description available.' }}</p><a class="learn-link" :href="`/student/courses/${course.id}/learn`">Open course & start learning →</a><div class="course-tools"><a :href="`/student/courses/${course.id}/assignments`">Assignments</a><a :href="`/student/courses/${course.id}/quizzes`">Quizzes</a><a :href="`/student/courses/${course.id}/grades`">Grades</a></div><small>{{ course.school }} · {{ course.category }} · {{ course.level }} · {{ course.duration }}</small></article>
        <p v-if="!enrolled.length" class="muted">You are not enrolled in any courses yet.</p>
      </div></section>
      <section class="available"><h2>Published courses</h2><div class="grid">
        <article v-for="course in catalog" :key="course.id" class="card"><h3>{{ course.title }}</h3><p>{{ course.description || 'No description available.' }}</p><small>{{ course.category }} · {{ course.level }} · {{ course.duration }}</small><button :disabled="course.is_enrolled" @click="enroll(course)">{{ course.is_enrolled ? 'Already enrolled' : 'Enroll now' }}</button></article>
        <p v-if="!catalog.length" class="muted">There are no published courses available at your school yet.</p>
      </div></section>
    </template>
  </main>
</template>
<style scoped>
.page{max-width:1100px;margin:auto;padding:45px 5%;color:#17233d}.eyebrow{font-size:11px;letter-spacing:1.5px;color:#5265e8;font-weight:800}.page h1{font-size:32px}.page h2{margin-top:30px}.muted,small{color:#718096}.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(250px,1fr));gap:18px;margin-top:18px}.card{background:#fff;border:1px solid #e8ecf4;border-radius:14px;padding:22px}.card h3{margin:12px 0}.card p{line-height:1.5;color:#64748b}.card small{display:block}.status{font-size:11px;padding:5px 9px;border-radius:20px;background:#ecfdf3;color:#067647}.card button{display:block;margin-top:18px;padding:10px 14px;border:0;border-radius:8px;background:#5265e8;color:#fff;font-weight:700;cursor:pointer}.card button:disabled{background:#e5e7eb;color:#64748b}.learn-link{display:inline-block;margin:8px 0 14px;color:#4055d7;font-weight:700;font-size:13px}.course-tools{display:flex;gap:12px;flex-wrap:wrap;margin-bottom:12px}.course-tools a{font-size:12px;color:#5265e8;font-weight:700}.available{margin-top:36px}.alert{padding:12px 15px;border-radius:8px}.error{background:#fff0f0;color:#b42318}.success{background:#ecfdf3;color:#067647}
</style>
