<script setup>
import { computed, onMounted, ref } from 'vue'
import { useRoute } from 'vue-router'

const API = import.meta.env.VITE_API_URL || 'http://localhost:5000'
const route = useRoute()
const courseId = Number(route.params.courseId)
const learnerMode = computed(() => route.path.startsWith('/student/'))
const course = ref(null)
const sections = ref([])
const progress = ref({ total_lessons: 0, completed_lessons: 0 })
const loading = ref(true)
const saving = ref(false)
const error = ref('')
const notice = ref('')
const activeLessonId = ref(null)
const sectionForm = ref({ title: '', description: '', sort_order: 0, is_published: false })
const lessonForm = ref(blankLesson())
const editingSectionId = ref(null)
const editingLessonId = ref(null)
const showSectionForm = ref(false)
const showLessonForm = ref(false)

function blankLesson() {
  return { title: '', lesson_type: 'text', content: '', video_url: '', resource_url: '', duration_minutes: 0, sort_order: 0, status: 'draft' }
}
async function csrfToken(){
  const response=await fetch(API+'/api/csrf-token',{credentials:'include'})
  const data=await response.json().catch(()=>({}))
  if(!response.ok||!data.csrf_token) throw new Error('Unable to initialize secure request token.')
  return data.csrf_token
}
async function api(path, options = {}) {
  const response = await fetch(API + path, {
    credentials: 'include',
    headers: { 'Content-Type': 'application/json', ...(options.headers || {}), ...(['POST','PUT','PATCH','DELETE'].includes((options.method||'GET').toUpperCase()) ? {'X-CSRF-Token': await csrfToken()} : {}) },
    ...options,
  })
  const data = await response.json().catch(() => ({}))
  if (!response.ok) throw new Error(data.error || 'Request failed.')
  return data
}
async function load() {
  loading.value = true
  error.value = ''
  try {
    const data = learnerMode.value
      ? await api(`/api/student/courses/${courseId}/content`)
      : await api(`/api/content/courses/${courseId}/outline`)
    course.value = data.course
    sections.value = data.sections || []
    if (data.progress) progress.value = data.progress
    if (!activeLessonId.value) {
      const first = sections.value.flatMap(s => s.lessons).find(l => learnerMode.value || l.status === 'published')
      activeLessonId.value = first?.id ?? null
    }
  } catch (err) {
    error.value = err.message
  } finally {
    loading.value = false
  }
}
const allLessons = computed(() => sections.value.flatMap(section => section.lessons.map(lesson => ({ ...lesson, sectionTitle: section.title }))))
const activeLesson = computed(() => allLessons.value.find(lesson => lesson.id === activeLessonId.value) || null)
const progressPercent = computed(() => progress.value.total_lessons ? Math.round(progress.value.completed_lessons / progress.value.total_lessons * 100) : 0)

function openNewSection() {
  editingSectionId.value = null
  sectionForm.value = { title: '', description: '', sort_order: sections.value.length, is_published: false }
  showSectionForm.value = true
}
function editSection(section) {
  editingSectionId.value = section.id
  sectionForm.value = { title: section.title, description: section.description, sort_order: section.sort_order, is_published: section.is_published }
  showSectionForm.value = true
}
async function saveSection() {
  saving.value = true; error.value = ''; notice.value = ''
  try {
    const path = editingSectionId.value ? `/api/content/sections/${editingSectionId.value}` : `/api/content/courses/${courseId}/sections`
    await api(path, { method: editingSectionId.value ? 'PUT' : 'POST', body: JSON.stringify(sectionForm.value) })
    showSectionForm.value = false; notice.value = 'Section saved successfully.'; await load()
  } catch (err) { error.value = err.message } finally { saving.value = false }
}
async function deleteSection(section) {
  if (!window.confirm(`Delete "${section.title}" and all lessons inside it? This cannot be undone.`)) return
  try { await api(`/api/content/sections/${section.id}`, { method: 'DELETE' }); notice.value = 'Section deleted.'; await load() }
  catch (err) { error.value = err.message }
}
function openNewLesson(section) {
  editingLessonId.value = null
  lessonForm.value = { ...blankLesson(), sort_order: section.lessons.length }
  activeLessonId.value = section.lessons[0]?.id ?? activeLessonId.value
  showLessonForm.value = true
  lessonForm.value.section_id = section.id
}
function editLesson(lesson) {
  editingLessonId.value = lesson.id
  lessonForm.value = { title: lesson.title, lesson_type: lesson.lesson_type, content: lesson.content, video_url: lesson.video_url, resource_url: lesson.resource_url, duration_minutes: lesson.duration_minutes, sort_order: lesson.sort_order, status: lesson.status }
  showLessonForm.value = true
}
async function saveLesson() {
  saving.value = true; error.value = ''; notice.value = ''
  try {
    const sectionId = lessonForm.value.section_id
    const payload = { ...lessonForm.value }; delete payload.section_id
    const path = editingLessonId.value ? `/api/content/lessons/${editingLessonId.value}` : `/api/content/sections/${sectionId}/lessons`
    const saved = await api(path, { method: editingLessonId.value ? 'PUT' : 'POST', body: JSON.stringify(payload) })
    activeLessonId.value = saved.id
    showLessonForm.value = false; notice.value = 'Lesson saved successfully.'; await load()
  } catch (err) { error.value = err.message } finally { saving.value = false }
}
async function deleteLesson(lesson) {
  if (!window.confirm(`Delete lesson "${lesson.title}"? Learner progress for this lesson will also be removed.`)) return
  try { await api(`/api/content/lessons/${lesson.id}`, { method: 'DELETE' }); activeLessonId.value = null; notice.value = 'Lesson deleted.'; await load() }
  catch (err) { error.value = err.message }
}
async function markComplete() {
  if (!activeLesson.value) return
  try {
    await api(`/api/student/lessons/${activeLesson.value.id}/complete`, { method: 'POST', body: '{}' })
    notice.value = 'Lesson marked as completed.'
    await load()
  } catch (err) { error.value = err.message }
}
function safeVideoUrl(url) {
  if (!url) return ''
  try {
    const parsed = new URL(url)
    if (parsed.protocol !== 'https:' && parsed.protocol !== 'http:') return ''
    if (parsed.hostname === 'youtu.be') return `https://www.youtube-nocookie.com/embed/${parsed.pathname.slice(1)}`
    if (parsed.hostname.endsWith('youtube.com') && parsed.pathname === '/watch') return `https://www.youtube-nocookie.com/embed/${parsed.searchParams.get('v') || ''}`
    if (parsed.hostname.endsWith('youtube.com') && parsed.pathname.startsWith('/embed/')) return url
    if (parsed.hostname.endsWith('vimeo.com')) return `https://player.vimeo.com/video/${parsed.pathname.split('/').filter(Boolean).pop()}`
    return url
  } catch { return '' }
}
onMounted(load)
</script>

<template>
  <main class="learning-page">
    <header class="page-header">
      <div><p class="eyebrow">{{ learnerMode ? 'STUDENT LEARNING SPACE' : 'COURSE CURRICULUM BUILDER' }}</p>
        <h1>{{ course?.title || 'Learning Content & Lessons' }}</h1>
        <p class="muted">{{ learnerMode ? 'Follow the course outline and track your learning progress.' : 'Organize your course into sections and build structured lessons.' }}</p>
      </div>
      <button v-if="!learnerMode" class="primary" @click="openNewSection">+ Add section</button>
    </header>

    <div v-if="error" class="alert error">{{ error }}</div>
    <div v-if="notice" class="alert success">{{ notice }}</div>
    <p v-if="loading" class="empty">Loading course content...</p>
    <template v-else-if="course">
      <section v-if="learnerMode" class="progress-card">
        <div class="progress-top"><strong>Course progress</strong><strong>{{ progressPercent }}%</strong></div>
        <div class="track"><span :style="{ width: progressPercent + '%' }"></span></div>
        <small>{{ progress.completed_lessons }} of {{ progress.total_lessons }} lessons completed</small>
      </section>

      <div class="workspace">
        <aside class="outline panel">
          <div class="outline-heading"><h2>Course outline</h2><span>{{ sections.length }} sections</span></div>
          <p v-if="!sections.length" class="empty">No sections yet.</p>
          <section v-for="(section, index) in sections" :key="section.id" class="section-block">
            <div class="section-title">
              <div><small>SECTION {{ index + 1 }}</small><h3>{{ section.title }}</h3></div>
              <span v-if="!learnerMode" class="state" :class="{ live: section.is_published }">{{ section.is_published ? 'Published' : 'Draft' }}</span>
            </div>
            <p v-if="section.description" class="section-description">{{ section.description }}</p>
            <div v-if="!learnerMode" class="section-actions">
              <button @click="editSection(section)">Edit section</button>
              <button @click="openNewLesson(section)">+ Add lesson</button>
              <button class="danger-text" @click="deleteSection(section)">Delete</button>
            </div>
            <button v-for="lesson in section.lessons" :key="lesson.id" class="lesson-link" :class="{ selected: activeLessonId === lesson.id }" @click="activeLessonId = lesson.id">
              <span class="lesson-icon">{{ lesson.lesson_type === 'video' ? '▶' : lesson.lesson_type === 'resource' ? '↗' : '▤' }}</span>
              <span class="lesson-label"><strong>{{ lesson.title }}</strong><small>{{ lesson.duration_minutes ? lesson.duration_minutes + ' min' : lesson.lesson_type }} <template v-if="!learnerMode">· {{ lesson.status }}</template></small></span>
              <span v-if="learnerMode && lesson.is_completed" class="completed">✓</span>
            </button>
            <p v-if="!section.lessons.length" class="no-lessons">No lessons in this section yet.</p>
          </section>
        </aside>

        <section class="lesson-panel panel">
          <template v-if="activeLesson">
            <div class="lesson-heading">
              <div><p class="eyebrow">{{ activeLesson.sectionTitle }} · {{ activeLesson.lesson_type.toUpperCase() }}</p><h2>{{ activeLesson.title }}</h2></div>
              <span v-if="!learnerMode" class="state" :class="{ live: activeLesson.status === 'published' }">{{ activeLesson.status }}</span>
              <span v-else-if="activeLesson.is_completed" class="state live">Completed</span>
            </div>
            <div v-if="activeLesson.video_url" class="video-frame">
              <iframe v-if="safeVideoUrl(activeLesson.video_url)" :src="safeVideoUrl(activeLesson.video_url)" title="Lesson video" allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture; web-share" allowfullscreen referrerpolicy="strict-origin-when-cross-origin"></iframe>
              <a v-else :href="activeLesson.video_url" target="_blank" rel="noopener noreferrer">Open lesson video ↗</a>
            </div>
            <article v-if="activeLesson.content" class="lesson-content">{{ activeLesson.content }}</article>
            <a v-if="activeLesson.resource_url" class="resource-link" :href="activeLesson.resource_url" target="_blank" rel="noopener noreferrer">Open lesson resource ↗</a>
            <p v-if="!activeLesson.content && !activeLesson.video_url && !activeLesson.resource_url" class="empty">This lesson does not have content yet.</p>
            <div class="lesson-footer">
              <span>{{ activeLesson.duration_minutes || 0 }} minutes</span>
              <div v-if="learnerMode"><button class="primary" :disabled="activeLesson.is_completed" @click="markComplete">{{ activeLesson.is_completed ? '✓ Completed' : 'Mark as complete' }}</button></div>
              <div v-else><button class="secondary" @click="editLesson(activeLesson)">Edit lesson</button><button class="danger-button" @click="deleteLesson(activeLesson)">Delete lesson</button></div>
            </div>
          </template>
          <div v-else class="empty-state"><div class="empty-symbol">▤</div><h2>{{ learnerMode ? 'Choose a lesson to begin' : 'Build your course curriculum' }}</h2><p>{{ learnerMode ? 'Select a lesson from the outline to start learning.' : 'Create a section, then add text lessons, videos, or downloadable resources.' }}</p><button v-if="!learnerMode" class="primary" @click="openNewSection">Create first section</button></div>
        </section>
      </div>
    </template>

    <div v-if="showSectionForm" class="modal-backdrop" @click.self="showSectionForm = false">
      <form class="editor-modal" @submit.prevent="saveSection">
        <div class="modal-heading"><h2>{{ editingSectionId ? 'Edit section' : 'New section' }}</h2><button type="button" @click="showSectionForm = false">×</button></div>
        <label>Section title<input v-model="sectionForm.title" maxlength="180" required placeholder="e.g. Introduction to Python"></label>
        <label>Description<textarea v-model="sectionForm.description" rows="3" maxlength="10000" placeholder="What will students learn in this section?"></textarea></label>
        <div class="form-row"><label>Display order<input v-model.number="sectionForm.sort_order" type="number" min="0"></label><label class="check-label"><input v-model="sectionForm.is_published" type="checkbox"> Published to students</label></div>
        <div class="modal-actions"><button type="button" class="secondary" @click="showSectionForm = false">Cancel</button><button class="primary" :disabled="saving">{{ saving ? 'Saving...' : 'Save section' }}</button></div>
      </form>
    </div>

    <div v-if="showLessonForm" class="modal-backdrop" @click.self="showLessonForm = false">
      <form class="editor-modal wide-modal" @submit.prevent="saveLesson">
        <div class="modal-heading"><h2>{{ editingLessonId ? 'Edit lesson' : 'Create lesson' }}</h2><button type="button" @click="showLessonForm = false">×</button></div>
        <label>Lesson title<input v-model="lessonForm.title" maxlength="200" required placeholder="e.g. Variables and data types"></label>
        <div class="form-row"><label>Lesson type<select v-model="lessonForm.lesson_type"><option value="text">Text lesson</option><option value="video">Video lesson</option><option value="resource">Resource</option><option value="mixed">Mixed content</option></select></label><label>Duration (minutes)<input v-model.number="lessonForm.duration_minutes" type="number" min="0" max="1440"></label></div>
        <label v-if="['text','mixed'].includes(lessonForm.lesson_type)">Lesson content<textarea v-model="lessonForm.content" rows="8" maxlength="200000" placeholder="Write the lesson explanation and learning material..."></textarea></label>
        <label v-if="['video','mixed'].includes(lessonForm.lesson_type)">Video URL<input v-model="lessonForm.video_url" type="url" placeholder="https://www.youtube.com/watch?v=..."></label>
        <label v-if="['resource','mixed'].includes(lessonForm.lesson_type)">Resource URL<input v-model="lessonForm.resource_url" type="url" placeholder="https://..."></label>
        <div class="form-row"><label>Display order<input v-model.number="lessonForm.sort_order" type="number" min="0"></label><label>Publication<select v-model="lessonForm.status"><option value="draft">Draft</option><option value="published">Published</option></select></label></div>
        <p class="hint">Students can only see lessons inside published sections when the lesson itself is published.</p>
        <div class="modal-actions"><button type="button" class="secondary" @click="showLessonForm = false">Cancel</button><button class="primary" :disabled="saving">{{ saving ? 'Saving...' : 'Save lesson' }}</button></div>
      </form>
    </div>
  </main>
</template>

<style scoped>
.learning-page{max-width:1400px;margin:auto;padding:38px 4%;color:#17233d}.page-header{display:flex;align-items:center;justify-content:space-between;gap:20px;margin-bottom:24px}.eyebrow{font-size:11px;font-weight:800;letter-spacing:1.5px;color:#5265e8;margin:0 0 8px}.page-header h1{font-size:30px;margin:0 0 8px}.muted,.outline-heading span,.section-title small,.lesson-link small,.lesson-footer,.hint{color:#718096}.panel,.progress-card{background:#fff;border:1px solid #e8ecf4;border-radius:14px;box-shadow:0 8px 28px #17233d08}.progress-card{padding:18px 22px;margin-bottom:20px}.progress-top{display:flex;justify-content:space-between}.track{height:9px;background:#edf0f5;border-radius:10px;overflow:hidden;margin:12px 0 8px}.track span{display:block;height:100%;background:#5265e8;border-radius:10px}.workspace{display:grid;grid-template-columns:minmax(280px,370px) minmax(0,1fr);gap:20px;align-items:start}.outline{padding:20px}.outline-heading,.section-title,.lesson-heading,.lesson-footer,.modal-heading,.modal-actions{display:flex;justify-content:space-between;align-items:center;gap:12px}.outline-heading h2{font-size:18px;margin:0}.section-block{border-top:1px solid #edf0f5;margin-top:18px;padding-top:16px}.section-title h3{font-size:15px;margin:5px 0}.section-title small{font-size:10px;font-weight:800;letter-spacing:1px}.state{font-size:10px;font-weight:800;padding:5px 8px;border-radius:20px;background:#fff5e8;color:#9a6700;white-space:nowrap}.state.live{background:#ecfdf3;color:#067647}.section-description{font-size:12px;line-height:1.5;color:#64748b}.section-actions{display:flex;gap:7px;flex-wrap:wrap;margin:10px 0}.section-actions button,.secondary,.danger-button{border:0;border-radius:7px;padding:8px 10px;background:#edf0ff;color:#4055d7;font-weight:650;font-size:12px;cursor:pointer}.section-actions .danger-text{background:transparent;color:#b42318}.lesson-link{width:100%;display:flex;align-items:center;gap:10px;text-align:left;padding:11px 9px;border:0;border-radius:8px;background:transparent;cursor:pointer;color:#334155}.lesson-link:hover,.lesson-link.selected{background:#eef1ff;color:#4055d7}.lesson-icon{width:28px;height:28px;display:grid;place-items:center;border-radius:8px;background:#f0f2f7}.lesson-label{display:flex;flex-direction:column;gap:4px;min-width:0}.lesson-label strong{font-size:12px}.lesson-link small{font-size:10px}.completed{margin-left:auto;color:#067647;font-weight:900}.no-lessons,.empty{font-size:12px;color:#94a3b8;padding:10px}.lesson-panel{padding:26px;min-height:430px}.lesson-heading{align-items:flex-start;margin-bottom:22px}.lesson-heading h2{font-size:24px;margin:0}.video-frame{position:relative;width:100%;aspect-ratio:16/9;background:#111827;border-radius:12px;overflow:hidden;margin-bottom:22px}.video-frame iframe{width:100%;height:100%;border:0}.video-frame a{color:white;display:grid;place-items:center;height:100%}.lesson-content{white-space:pre-wrap;line-height:1.85;color:#334155;font-size:15px;overflow-wrap:anywhere}.resource-link{display:inline-block;margin-top:18px;color:#4055d7;font-weight:700}.lesson-footer{border-top:1px solid #edf0f5;padding-top:18px;margin-top:26px}.lesson-footer>div{display:flex;gap:8px}.primary{border:0;border-radius:8px;padding:11px 16px;background:#5265e8;color:#fff;font-weight:700;cursor:pointer}.primary:disabled{opacity:.55;cursor:not-allowed}.danger-button{background:#fff0f0;color:#b42318}.empty-state{min-height:380px;display:flex;flex-direction:column;align-items:center;justify-content:center;text-align:center;color:#718096}.empty-state h2{color:#17233d}.empty-symbol{font-size:38px;color:#5265e8}.alert{padding:12px 15px;border-radius:8px;margin:12px 0}.error{background:#fff0f0;color:#b42318}.success{background:#ecfdf3;color:#067647}.modal-backdrop{position:fixed;inset:0;z-index:1000;background:#0f172a88;display:grid;place-items:center;padding:18px}.editor-modal{width:min(560px,100%);max-height:90vh;overflow:auto;background:#fff;border-radius:16px;padding:24px;box-shadow:0 24px 80px #0003}.wide-modal{width:min(720px,100%)}.modal-heading{margin-bottom:18px}.modal-heading h2{margin:0;font-size:20px}.modal-heading>button{border:0;background:transparent;font-size:26px;cursor:pointer;color:#64748b}.editor-modal label{display:flex;flex-direction:column;gap:7px;font-size:13px;font-weight:700;margin:13px 0}.editor-modal input,.editor-modal select,.editor-modal textarea{width:100%;border:1px solid #dce2ed;border-radius:8px;padding:11px;font:inherit;font-weight:400;box-sizing:border-box}.editor-modal textarea{resize:vertical;line-height:1.6}.form-row{display:grid;grid-template-columns:1fr 1fr;gap:14px;align-items:end}.editor-modal .check-label{flex-direction:row;align-items:center;gap:8px}.check-label input{width:auto}.modal-actions{justify-content:flex-end;margin-top:20px}.hint{font-size:11px;line-height:1.5}@media(max-width:850px){.workspace{grid-template-columns:1fr}.page-header{align-items:flex-start;flex-direction:column}.lesson-panel{min-height:300px}}@media(max-width:560px){.learning-page{padding:25px 4%}.lesson-panel{padding:18px}.form-row{grid-template-columns:1fr}.lesson-heading h2{font-size:20px}}
</style>
