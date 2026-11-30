<script setup>
import { onMounted, ref } from 'vue'
const courses = ref([])
const loading = ref(true)
const error = ref('')
async function load() {
  loading.value = true
  try {
    const response = await fetch((import.meta.env.VITE_API_URL||'http://localhost:5000')+'/api/instructor/courses', { credentials: 'include' })
    const data = await response.json()
    if (!response.ok) throw new Error(data.error || 'Unable to load teaching courses.')
    courses.value = data
  } catch (err) { error.value = err.message } finally { loading.value = false }
}
onMounted(load)
</script>
<template>
  <main class="page">
    <p class="eyebrow">INSTRUCTOR WORKSPACE</p><h1>My Teaching</h1>
    <p class="muted">Courses assigned to your instructor account.</p>
    <p v-if="loading">Loading...</p><p v-else-if="error" class="error">{{ error }}</p>
    <section v-else class="grid">
      <article v-for="course in courses" :key="course.id" class="card">
        <span class="status">{{ course.status }}</span><h2>{{ course.title }}</h2>
        <p>{{ course.description || 'No course description yet.' }}</p>
        <a class="content-link" :href="`/instructor/courses/${course.id}/content`">Manage lessons & curriculum →</a>
        <div class="course-links"><a :href="`/instructor/courses/${course.id}/assignments`">Assignments</a><a :href="`/instructor/courses/${course.id}/quizzes`">Quizzes</a><a :href="`/instructor/courses/${course.id}/grades`">Grades</a></div>
        <small>{{ course.school }} · {{ course.category }} · {{ course.level }} · {{ course.duration }}</small>
      </article>
      <p v-if="!courses.length" class="muted">No courses have been assigned to you yet. Contact your school administrator.</p>
    </section>
  </main>
</template>
<style scoped>
.page{max-width:1100px;margin:auto;padding:45px 5%;color:#17233d}.eyebrow{font-size:11px;letter-spacing:1.5px;color:#5265e8;font-weight:800}.page h1{font-size:32px}.muted,small{color:#718096}.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(250px,1fr));gap:18px;margin-top:25px}.card{background:#fff;border:1px solid #e8ecf4;border-radius:14px;padding:22px}.card h2{font-size:19px}.card p{line-height:1.5;color:#64748b}.status{font-size:11px;padding:5px 9px;border-radius:20px;background:#ecfdf3;color:#067647}.error{color:#b42318}.content-link{display:inline-block;margin:8px 0 14px;color:#4055d7;font-weight:700;font-size:13px}.course-links{display:flex;gap:12px;margin:0 0 14px}.course-links a{color:#5265e8;font-size:12px;font-weight:700}
</style>
