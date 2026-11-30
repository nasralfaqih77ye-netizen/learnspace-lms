<script setup>
import { ref, computed, onMounted } from 'vue'

const API = import.meta.env.VITE_API_URL || 'http://localhost:5000'
const API_URL = API
async function csrfToken() { const r=await fetch(API+'/api/csrf-token',{credentials:'include'}); const d=await r.json(); if(!r.ok||!d.csrf_token) throw new Error('Secure request initialization failed.'); return d.csrf_token }

const user = ref(null)
const canManageCourses = computed(() => ['instructor', 'admin'].includes(user.value?.role))

async function loadCurrentUser() {
  try {
    const response = await fetch(`${API_URL}/api/me`, {
      credentials: 'include',
      cache: 'no-store',
    })

    if (!response.ok) {
      user.value = null
      return
    }

    const data = await response.json()
    user.value = data.user ?? null
  } catch (error) {
    console.error('Failed to load current user:', error)
    user.value = null
  }
}

const searchQuery = ref('')
const courses = ref([])
const loading = ref(true)
const error = ref('')
const saving = ref(false)
const successMessage = ref('')
const formError = ref('')

const editingCourseId = ref(null)
const editForm = ref({
  title: '',
  category: 'Development',
  duration: '',
  level: 'Beginner',
})
const editError = ref('')
const editSuccess = ref('')
const updating = ref(false)

const newCourse = ref({
  title: '',
  category: 'Development',
  duration: '',
  level: 'Beginner',
})

const courseIcons = {
  Development: '🌐',
  Programming: '🐍',
  'AI & ML': '🤖',
}

const filteredCourses = computed(() => {
  const query = searchQuery.value.trim().toLowerCase()

  return courses.value.filter((course) => course.title.toLowerCase().includes(query))
})

async function loadCourses() {
  loading.value = true
  error.value = ''

  try {
    const response = await fetch(`${API_URL}/api/courses`)

    if (!response.ok) {
      throw new Error('Failed to load courses')
    }

    courses.value = await response.json()
  } catch (err) {
    console.error(err)
    error.value = 'Could not load courses. Please make sure the backend is running.'
  } finally {
    loading.value = false
  }
}

async function addCourse() {
  successMessage.value = ''
  formError.value = ''

  const courseData = {
    title: newCourse.value.title.trim(),
    category: newCourse.value.category,
    duration: newCourse.value.duration.trim(),
    level: newCourse.value.level,
  }

  if (!courseData.title || !courseData.duration) {
    formError.value = 'Please enter the course title and duration.'
    return
  }

  saving.value = true

  try {
    const response = await fetch(`${API_URL}/api/courses`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', 'X-CSRF-Token': await csrfToken() },
      credentials: 'include',
      body: JSON.stringify(courseData),
    })

    const result = await response.json()

    if (!response.ok) {
      throw new Error(result.error || 'Failed to add course.')
    }

    courses.value.push(result)
    newCourse.value = {
      title: '',
      category: 'Development',
      duration: '',
      level: 'Beginner',
    }
    successMessage.value = 'Course added successfully!'
  } catch (err) {
    console.error(err)
    formError.value = err.message || 'Could not add course. Please try again.'
  } finally {
    saving.value = false
  }
}

function startEditing(course) {
  editingCourseId.value = course.id
  editForm.value = {
    title: course.title,
    category: course.category,
    duration: course.duration,
    level: course.level,
  }
  editError.value = ''
  editSuccess.value = ''
}

function cancelEditing() {
  editingCourseId.value = null
  editError.value = ''
}

async function updateCourse() {
  editError.value = ''
  editSuccess.value = ''

  const courseData = {
    title: editForm.value.title.trim(),
    category: editForm.value.category,
    duration: editForm.value.duration.trim(),
    level: editForm.value.level,
  }

  if (!courseData.title || !courseData.duration) {
    editError.value = 'Please enter the course title and duration.'
    return
  }

  updating.value = true

  try {
    const response = await fetch(`${API_URL}/api/courses/${editingCourseId.value}`, {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json', 'X-CSRF-Token': await csrfToken() },
      credentials: 'include',
      body: JSON.stringify(courseData),
    })

    const result = await response.json()

    if (!response.ok) {
      throw new Error(result.error || 'Failed to update course.')
    }

    const index = courses.value.findIndex((course) => course.id === result.id)

    if (index !== -1) {
      courses.value[index] = result
    }

    editingCourseId.value = null
    editSuccess.value = 'Course updated successfully!'
  } catch (err) {
    console.error(err)
    editError.value = err.message || 'Could not update course.'
  } finally {
    updating.value = false
  }
}

async function deleteCourse(course) {
  const confirmed = window.confirm(`Are you sure you want to delete "${course.title}"?`)

  if (!confirmed) return

  error.value = ''

  try {
    const response = await fetch(`${API_URL}/api/courses/${course.id}`, {
      method: 'DELETE',
      headers: { 'X-CSRF-Token': await csrfToken() },
      credentials: 'include',
    })

    const result = await response.json()

    if (!response.ok) {
      throw new Error(result.error || 'Failed to delete course.')
    }

    courses.value = courses.value.filter((item) => item.id !== course.id)

    if (editingCourseId.value === course.id) {
      editingCourseId.value = null
    }

    editSuccess.value = 'Course deleted successfully!'
    editError.value = ''
  } catch (err) {
    console.error(err)
    error.value = err.message || 'Could not delete course.'
  }
}

onMounted(async () => {
  await loadCurrentUser()
  await loadCourses()
})
</script>

<template>
  <main class="courses-page">
    <header class="page-heading">
      <p class="eyebrow">LEARN SOMETHING NEW</p>
      <h1>Explore Courses</h1>
      <p>Discover courses and build skills for your future.</p>
    </header>

    <section class="add-course-panel" v-if="canManageCourses">
      <h2>Add a New Course</h2>
      <p class="panel-description">Add a course to your LearnSpace catalog.</p>

      <form class="course-form" @submit.prevent="addCourse">
        <label>
          Course title
          <input
            v-model="newCourse.title"
            type="text"
            maxlength="200"
            placeholder="e.g. JavaScript Fundamentals"
            required
          />
        </label>

        <label>
          Category
          <select v-model="newCourse.category" required>
            <option value="Development">Development</option>
            <option value="Programming">Programming</option>
            <option value="AI & ML">AI & ML</option>
          </select>
        </label>

        <label>
          Duration
          <input
            v-model="newCourse.duration"
            type="text"
            maxlength="50"
            placeholder="e.g. 4 weeks"
            required
          />
        </label>

        <label>
          Level
          <select v-model="newCourse.level" required>
            <option value="Beginner">Beginner</option>
            <option value="Intermediate">Intermediate</option>
            <option value="Advanced">Advanced</option>
          </select>
        </label>

        <button class="add-button" type="submit" :disabled="saving">
          {{ saving ? 'Adding course...' : '+ Add Course' }}
        </button>
      </form>

      <p v-if="successMessage" class="success-message" role="status">
        {{ successMessage }}
      </p>
      <p v-if="formError" class="error-message" role="alert">
        {{ formError }}
      </p>
    </section>

    <input
      v-model="searchQuery"
      class="search-input"
      type="search"
      placeholder="Search courses..."
      aria-label="Search courses"
    />

    <p v-if="loading">Loading courses...</p>
    <p v-else-if="error" class="error-message">{{ error }}</p>

    <section v-else class="course-grid">
      <article v-for="course in filteredCourses" :key="course.id" class="course-card">
        <div class="course-icon">
          {{ courseIcons[course.category] || '📚' }}
        </div>

        <div class="course-details">
          <span class="category">{{ course.category }}</span>
          <h2>{{ course.title }}</h2>
          <p>{{ course.level }} · {{ course.duration }}</p>

          <button
            v-if="canManageCourses"
            class="edit-button"
            type="button"
            @click="startEditing(course)"
          >
            Edit Course ✏️
          </button>

          <button
            v-if="canManageCourses"
            class="delete-button"
            type="button"
            @click="deleteCourse(course)"
          >
            Delete Course 🗑️
          </button>

          <form
            v-if="canManageCourses && editingCourseId === course.id"
            class="edit-course-form"
            @submit.prevent="updateCourse"
          >
            <label>
              Course title
              <input v-model="editForm.title" type="text" maxlength="200" required />
            </label>

            <label>
              Category
              <select v-model="editForm.category" required>
                <option value="Development">Development</option>
                <option value="Programming">Programming</option>
                <option value="AI & ML">AI & ML</option>
              </select>
            </label>

            <label>
              Duration
              <input v-model="editForm.duration" type="text" maxlength="50" required />
            </label>

            <label>
              Level
              <select v-model="editForm.level" required>
                <option value="Beginner">Beginner</option>
                <option value="Intermediate">Intermediate</option>
                <option value="Advanced">Advanced</option>
              </select>
            </label>

            <button type="submit" :disabled="updating">
              {{ updating ? 'Saving...' : 'Save Changes' }}
            </button>

            <button type="button" class="cancel-button" @click="cancelEditing">Cancel</button>
          </form>
        </div>
      </article>
    </section>

    <p v-if="editSuccess" class="success-message" role="status">
      {{ editSuccess }}
    </p>
    <p v-if="editError" class="error-message" role="alert">
      {{ editError }}
    </p>

    <p v-if="!loading && !error && filteredCourses.length === 0" class="empty-message">
      No courses found. Try another search.
    </p>
  </main>
</template>

<style scoped>
.courses-page {
  max-width: 1100px;
  margin: 0 auto;
  padding: 64px 24px;
  color: #17233d;
}

.page-heading {
  margin-bottom: 28px;
}

.eyebrow,
.category {
  color: #5265e8;
  font-size: 12px;
  font-weight: 700;
}

.page-heading h1 {
  margin: 12px 0;
  font-size: clamp(32px, 5vw, 48px);
}

.page-heading > p:last-child,
.course-details > p,
.panel-description {
  color: #718096;
  line-height: 1.6;
}

.add-course-panel {
  width: 100%;
  max-width: 900px;
  margin: 28px 0;
  padding: 24px;
  border: 1px solid #e5e9f2;
  border-radius: 16px;
  background: #f8f9ff;
}

.add-course-panel h2 {
  margin-top: 0;
}

.course-form {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 18px;
  margin-top: 20px;
}

.course-form label,
.edit-course-form label {
  display: grid;
  gap: 8px;
  font-size: 14px;
  font-weight: 600;
}

.course-form input,
.course-form select,
.edit-course-form input,
.edit-course-form select {
  width: 100%;
  box-sizing: border-box;
  padding: 12px;
  border: 1px solid #dce2ee;
  border-radius: 9px;
  background: white;
  font: inherit;
}

.add-button {
  justify-self: start;
  padding: 12px 18px;
  border: 0;
  border-radius: 9px;
  background: #5265e8;
  color: white;
  font: inherit;
  cursor: pointer;
}

.add-button:disabled,
.edit-course-form button:disabled {
  opacity: 0.65;
  cursor: wait;
}

.search-input {
  width: 100%;
  max-width: 600px;
  box-sizing: border-box;
  padding: 14px;
  border: 1px solid #dce2ee;
  border-radius: 10px;
  font: inherit;
}

.course-grid {
  display: grid;
  width: 100%;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 24px;
  margin-top: 32px;
  align-items: start;
}

.course-card {
  overflow: hidden;
  border: 1px solid #e5e9f2;
  border-radius: 16px;
  background: white;
}

.course-icon {
  display: grid;
  place-items: center;
  min-height: 150px;
  background: #edf0ff;
  font-size: 60px;
}

.course-details {
  padding: 22px;
}

.course-details h2 {
  font-size: 20px;
  line-height: 1.4;
}

.edit-button,
.edit-course-form button {
  padding: 11px 15px;
  border: 0;
  border-radius: 8px;
  background: #5265e8;
  color: white;
  font: inherit;
  cursor: pointer;
}

.edit-course-form {
  display: grid;
  gap: 12px;
  margin-top: 16px;
}

.edit-course-form input,
.edit-course-form select {
  padding: 10px;
}

.edit-course-form .cancel-button {
  background: #64748b;
}

.empty-message,
.error-message {
  margin-top: 20px;
  color: #b42318;
}

.success-message {
  margin-top: 16px;
  color: #18794e;
}

@media (max-width: 520px) {
  .courses-page {
    display: block;
    width: 100%;
    max-width: none;
    margin: 0;
    padding: 48px clamp(24px, 4vw, 64px);
    color: #17233d;
    background: #ffffff;
    min-height: 80vh;
  }

  .course-form {
    grid-template-columns: 1fr;
  }
}

.delete-button {
  margin-top: 10px;
  padding: 11px 15px;
  border: 0;
  border-radius: 8px;
  background: #dc3545;
  color: white;
  font: inherit;
  cursor: pointer;
}

.delete-button:hover {
  background: #b02a37;
}

@media (max-width: 1000px) {
  .course-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}

@media (max-width: 600px) {
  .courses-page {
    padding: 32px 16px;
  }

  .course-grid {
    grid-template-columns: 1fr;
  }
}
</style>
