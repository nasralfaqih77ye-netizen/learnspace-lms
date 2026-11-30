
import { createRouter, createWebHistory } from 'vue-router'

import HomeView from '../views/HomeView.vue'
import CoursesView from '../views/CoursesView.vue'
import LoginView from '../views/LoginView.vue'
import RegisterView from '../views/RegisterView.vue'
import AdminSchoolsView from '../views/AdminSchoolsView.vue'
import SchoolAdminDashboardView from '../views/SchoolAdminDashboardView.vue'
import SchoolCoursesView from '../views/SchoolCoursesView.vue'
import InstructorCoursesView from '../views/InstructorCoursesView.vue'
import StudentCoursesView from '../views/StudentCoursesView.vue'
import LearningContentView from '../views/LearningContentView.vue'
import AcademicWorkflowsView from '../views/AcademicWorkflowsView.vue'
import StudentDashboardView from '../views/StudentDashboardView.vue'
import InstructorDashboardView from '../views/InstructorDashboardView.vue'
import SuperAdminDashboardView from '../views/SuperAdminDashboardView.vue'

const API_URL = import.meta.env.VITE_API_URL || 'http://localhost:5001'

const router = createRouter({
  history: createWebHistory(import.meta.env.BASE_URL),

  routes: [
    {
      path: '/',
      name: 'home',
      component: HomeView,
    },
    {
      path: '/courses',
      name: 'courses',
      component: CoursesView,
      meta: { requiresAuth: true },
    },
    {
      path: '/about',
      name: 'about',
      component: () => import('../views/AboutView.vue'),
    },
    {
      path: '/login',
      name: 'login',
      component: LoginView,
      meta: { guestOnly: true },
    },
    {
      path: '/register',
      name: 'register',
      component: RegisterView,
      meta: { guestOnly: true },
    },
    {
      path: '/admin',
      name: 'super-admin-dashboard',
      component: SuperAdminDashboardView,
      meta: { requiresAuth: true, requiredRole: 'super_admin' },
    },
    {
      path: '/admin/schools',
      name: 'admin-schools',
      component: AdminSchoolsView,
      meta: { requiresAuth: true, requiredRole: 'super_admin' },
    },
    {
      path: '/school-admin',
      name: 'school-admin-dashboard',
      component: SchoolAdminDashboardView,
      meta: { requiresAuth: true, requiredRole: 'school_admin' },
    },
    {
      path: '/school-admin/courses',
      name: 'school-admin-courses',
      component: SchoolCoursesView,
      meta: { requiresAuth: true, requiredRole: 'school_admin' },
    },
    {
      path: '/instructor',
      name: 'instructor-dashboard',
      component: InstructorDashboardView,
      meta: { requiresAuth: true, requiredRole: 'instructor' },
    },
    {
      path: '/student',
      name: 'student-dashboard',
      component: StudentDashboardView,
      meta: { requiresAuth: true, requiredRole: 'student' },
    },
    {
      path: '/instructor/courses',
      name: 'instructor-courses',
      component: InstructorCoursesView,
      meta: { requiresAuth: true, requiredRole: 'instructor' },
    },
    {
      path: '/student/courses',
      name: 'student-courses',
      component: StudentCoursesView,
      meta: { requiresAuth: true, requiredRole: 'student' },
    },
    {
      path: '/school-admin/courses/:courseId/content',
      name: 'school-course-content',
      component: LearningContentView,
      meta: { requiresAuth: true, requiredRole: 'school_admin' },
    },
    {
      path: '/instructor/courses/:courseId/content',
      name: 'instructor-course-content',
      component: LearningContentView,
      meta: { requiresAuth: true, requiredRole: 'instructor' },
    },
    {
      path: '/student/courses/:courseId/learn',
      name: 'student-course-learning',
      component: LearningContentView,
      meta: { requiresAuth: true, requiredRole: 'student' },
    },

    { path: '/school-admin/courses/:courseId/assignments', name: 'school-course-assignments', component: AcademicWorkflowsView, meta: { requiresAuth: true, requiredRole: 'school_admin', workflow: 'assignments' } },
    { path: '/instructor/courses/:courseId/assignments', name: 'instructor-course-assignments', component: AcademicWorkflowsView, meta: { requiresAuth: true, requiredRole: 'instructor', workflow: 'assignments' } },
    { path: '/student/courses/:courseId/assignments', name: 'student-course-assignments', component: AcademicWorkflowsView, meta: { requiresAuth: true, requiredRole: 'student', workflow: 'assignments' } },
    { path: '/school-admin/courses/:courseId/quizzes', name: 'school-course-quizzes', component: AcademicWorkflowsView, meta: { requiresAuth: true, requiredRole: 'school_admin', workflow: 'quizzes' } },
    { path: '/instructor/courses/:courseId/quizzes', name: 'instructor-course-quizzes', component: AcademicWorkflowsView, meta: { requiresAuth: true, requiredRole: 'instructor', workflow: 'quizzes' } },
    { path: '/student/courses/:courseId/quizzes', name: 'student-course-quizzes', component: AcademicWorkflowsView, meta: { requiresAuth: true, requiredRole: 'student', workflow: 'quizzes' } },
    { path: '/school-admin/courses/:courseId/grades', name: 'school-course-grades', component: AcademicWorkflowsView, meta: { requiresAuth: true, requiredRole: 'school_admin', workflow: 'grades' } },
    { path: '/instructor/courses/:courseId/grades', name: 'instructor-course-grades', component: AcademicWorkflowsView, meta: { requiresAuth: true, requiredRole: 'instructor', workflow: 'grades' } },
    { path: '/student/courses/:courseId/grades', name: 'student-course-grades', component: AcademicWorkflowsView, meta: { requiresAuth: true, requiredRole: 'student', workflow: 'grades' } },
    { path: '/student/certificates', name: 'student-certificates', component: AcademicWorkflowsView, meta: { requiresAuth: true, requiredRole: 'student', workflow: 'certificates' } },
    { path: '/notifications', name: 'notifications', component: AcademicWorkflowsView, meta: { requiresAuth: true, workflow: 'notifications' } },
    { path: '/school-admin/analytics', name: 'school-analytics', component: AcademicWorkflowsView, meta: { requiresAuth: true, requiredRole: 'school_admin', workflow: 'analytics' } },
    { path: '/school-admin/audit-logs', name: 'school-audit-logs', component: AcademicWorkflowsView, meta: { requiresAuth: true, requiredRole: 'school_admin', workflow: 'audit' } },
  ],
})


router.beforeEach(async (to) => {
  let currentUser = null

  try {
    const response = await fetch(`${API_URL}/api/me`, {
      method: 'GET',
      credentials: 'include',
      cache: 'no-store',
    })
    if (response.ok) {
      const data = await response.json()
      currentUser = data.user ?? null
    }
  } catch (error) {
    console.error('Session check failed:', error)
  }

  if (to.meta.requiresAuth && !currentUser) {
    return {
      name: 'login',
      query: { redirect: to.fullPath },
    }
  }

  if (to.meta.requiredRole && currentUser?.role !== to.meta.requiredRole) {
    return { name: 'home' }
  }

  if (to.meta.guestOnly && currentUser) {
    return { name: 'home' }
  }

  if (to.name === 'home' && currentUser) {
    const dashboard = { super_admin: 'super-admin-dashboard', school_admin: 'school-admin-dashboard', instructor: 'instructor-dashboard', student: 'student-dashboard' }
    if (dashboard[currentUser.role]) return { name: dashboard[currentUser.role] }
  }

  return true
})


export default router
