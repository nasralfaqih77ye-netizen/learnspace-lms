<script setup>
import { computed, onMounted, ref } from 'vue'
import { RouterLink } from 'vue-router'

const API = import.meta.env.VITE_API_URL || 'http://localhost:5001'
const loading = ref(true)
const error = ref('')
const courses = ref([])
const progress = ref([])
const grades = ref([])
const certificates = ref([])
const notifications = ref([])
const summary = computed(() => ({
  enrolled: courses.value.length,
  completed: progress.value.filter(p => Number(p.progress_percent) >= 100).length,
  certificates: certificates.value.length,
  unread: notifications.value.filter(n => !n.read_at).length,
}))
async function get(path) {
  const response = await fetch(API + path, { credentials: 'include', cache: 'no-store' })
  const data = await response.json().catch(() => ({}))
  if (!response.ok) throw new Error(data.error || 'Unable to load dashboard data.')
  return data
}
async function load() {
  loading.value = true
  error.value = ''
  try {
    const results = await Promise.allSettled([
      get('/api/student/courses'),
      get('/api/student/progress'),
      get('/api/student/certificates'),
      get('/api/notifications'),
    ])
    const failures = results.filter(r => r.status === 'rejected')
    if (failures.length === results.length) throw failures[0].reason
    courses.value = results[0].status === 'fulfilled' ? results[0].value : []
    progress.value = results[1].status === 'fulfilled' ? results[1].value : []
    certificates.value = results[2].status === 'fulfilled' ? results[2].value : []
    notifications.value = results[3].status === 'fulfilled' ? results[3].value : []
    const gradeResults = await Promise.allSettled(progress.value.map(p => get('/api/student/courses/' + p.course_id + '/grades')))
    grades.value = gradeResults.flatMap(r => r.status === 'fulfilled' ? r.value : [])
  } catch (e) { error.value = e.message } finally { loading.value = false }
}
onMounted(load)
</script>
<template>
<main class="dashboard">
  <header><div><p class="eyebrow">LEARNING OVERVIEW</p><h1>Student Dashboard</h1><p class="muted">Your courses, learning progress and academic results.</p></div><button @click="load" :disabled="loading">Refresh</button></header>
  <p v-if="error" class="error" role="alert">{{ error }}</p>
  <p v-if="loading" class="muted">Loading your learning summaryâ€¦</p>
  <template v-else>
    <section class="stats">
      <article><span>Enrolled courses</span><strong>{{ summary.enrolled }}</strong></article>
      <article><span>Completed courses</span><strong>{{ summary.completed }}</strong></article>
      <article><span>Certificates</span><strong>{{ summary.certificates }}</strong></article>
      <article><span>Unread notifications</span><strong>{{ summary.unread }}</strong></article>
    </section>
    <section class="panel"><div class="section-title"><h2>My learning</h2><RouterLink to="/student/courses">All courses â†’</RouterLink></div>
      <article v-for="course in courses" :key="course.id" class="course"><div><strong>{{ course.title }}</strong><p>{{ course.description || 'Continue your course and complete its lessons.' }}</p></div><RouterLink :to="'/student/courses/'+course.id+'/learn'">Continue</RouterLink></article>
      <p v-if="!courses.length" class="muted">You are not enrolled in any courses yet.</p>
    </section>
    <section class="panel"><div class="section-title"><h2>Progress</h2><RouterLink to="/student/courses">View courses â†’</RouterLink></div>
      <article v-for="p in progress" :key="p.course_id" class="progress"><div><strong>{{ p.course_title }}</strong><span>{{ p.completed_lessons }}/{{ p.total_lessons }} lessons Â· {{ p.progress_percent }}%</span></div><div class="track"><i :style="{width: Math.min(100,Math.max(0,Number(p.progress_percent)||0))+'%'}"></i></div><small>Average grade: {{ p.average_grade }}%</small></article>
      <p v-if="!progress.length" class="muted">Progress will appear when you begin lessons.</p>
    </section>
    <section class="quick-links"><RouterLink to="/student/courses">My Courses</RouterLink><RouterLink to="/student/courses">Assignments & Exams</RouterLink><RouterLink to="/student/certificates">Certificates</RouterLink><RouterLink to="/notifications">Notifications</RouterLink></section>
  </template>
</main>
</template>
<style scoped>
.dashboard{max-width:1120px;margin:auto;padding:42px 5%;color:#192642}header,.section-title{display:flex;justify-content:space-between;align-items:center;gap:15px}h1{font-size:32px;margin:6px 0}.eyebrow{color:#5265e8;font-size:11px;font-weight:800;letter-spacing:1.4px}.muted{color:#718096;font-size:13px}.stats{display:grid;grid-template-columns:repeat(4,1fr);gap:14px;margin:24px 0}.stats article,.panel{border:1px solid #e8ecf4;border-radius:14px;background:white;padding:20px}.stats span,.progress span{display:block;color:#718096;font-size:12px}.stats strong{display:block;font-size:27px;color:#4355d7;margin-top:8px}.panel{margin:18px 0}.panel h2{margin:0;font-size:18px}.section-title a,.course>a,.quick-links a{color:#4355d7;font-size:12px;font-weight:700}.course{display:flex;justify-content:space-between;align-items:center;gap:12px;border-top:1px solid #edf0f5;padding:15px 0}.course p{color:#718096;font-size:12px;margin:5px 0}.progress{padding:14px 0;border-top:1px solid #edf0f5}.progress>div:first-child{display:flex;justify-content:space-between;gap:12px;font-size:13px}.track{height:8px;border-radius:12px;background:#edf0f7;margin:9px 0;overflow:hidden}.track i{display:block;height:100%;background:#586ae8}.progress small{color:#718096}.quick-links{display:flex;gap:10px;flex-wrap:wrap}.quick-links a,button{padding:11px 14px;border:0;border-radius:8px;background:#edf0ff;color:#4355d7}.error{color:#b42318}@media(max-width:700px){.stats{grid-template-columns:repeat(2,1fr)}header,.course{align-items:flex-start;flex-direction:column}}
</style>
