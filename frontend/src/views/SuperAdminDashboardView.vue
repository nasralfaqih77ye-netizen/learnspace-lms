<script setup>
import { computed, onMounted, ref } from 'vue'
import { RouterLink } from 'vue-router'
const API=import.meta.env.VITE_API_URL||'http://localhost:5001'
const loading=ref(true),error=ref(''),schools=ref([])
const summary=computed(()=>({schools:schools.value.length,active:schools.value.filter(s=>s.status==='active').length,suspended:schools.value.filter(s=>s.status==='suspended').length,users:schools.value.reduce((n,s)=>n+Number(s.user_count||0),0),courses:schools.value.reduce((n,s)=>n+Number(s.course_count||0),0)}))
async function load(){loading.value=true;error.value='';try{const r=await fetch(API+'/api/admin/schools',{credentials:'include',cache:'no-store'}),d=await r.json();if(!r.ok)throw new Error(d.error||'Unable to load platform data.');schools.value=d}catch(e){error.value=e.message}finally{loading.value=false}}
onMounted(load)
</script>
<template>
<main class="dashboard">
<header><div><p class="eyebrow">PLATFORM CONTROL CENTER</p><h1>Super Admin Dashboard</h1><p>Monitor schools and their platform footprint.</p></div><button @click="load" :disabled="loading">Refresh</button></header>
<p v-if="error" class="error">{{error}}</p><p v-if="loading">Loading platform statistics...</p>
<template v-else>
<section class="stats">
<article><span>Registered schools</span><strong>{{summary.schools}}</strong></article>
<article><span>Active schools</span><strong>{{summary.active}}</strong></article>
<article><span>Suspended schools</span><strong>{{summary.suspended}}</strong></article>
<article><span>Users across schools</span><strong>{{summary.users}}</strong></article>
<article><span>Courses across schools</span><strong>{{summary.courses}}</strong></article>
</section>
<section class="panel"><div class="heading"><h2>Schools overview</h2><RouterLink to="/admin/schools">Manage schools</RouterLink></div>
<article v-for="s in schools" :key="s.id" class="school"><div><strong>{{s.name}}</strong><small>{{s.email}} · /{{s.slug}}</small></div><div class="metrics"><span>{{s.status}}</span><span>{{s.user_count}} users</span><span>{{s.course_count}} courses</span></div></article>
<p v-if="!schools.length">No schools have been registered.</p></section>
<RouterLink class="action" to="/admin/schools">Open school administration</RouterLink>
</template></main>
</template>
<style scoped>
.dashboard{max-width:1120px;margin:auto;padding:42px 5%;color:#192642}
header,.heading{display:flex;justify-content:space-between;align-items:center;gap:16px}
h1{font-size:32px;margin:6px 0}.eyebrow{font-size:11px;letter-spacing:1.4px;font-weight:800;color:#5265e8}
header p:not(.eyebrow),small{color:#718096;font-size:12px}
.stats{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:14px;margin:25px 0}
.stats article,.panel{border:1px solid #e8ecf4;border-radius:14px;background:white;padding:20px}
.stats span{font-size:12px;color:#718096}.stats strong{display:block;font-size:26px;color:#4355d7;margin-top:8px}
.panel h2{font-size:18px}.heading a,.action{color:#4355d7;font-size:12px;font-weight:700}
.school{display:flex;justify-content:space-between;align-items:center;gap:12px;border-top:1px solid #edf0f5;padding:14px 0}
.school small{display:block;margin-top:5px}.metrics{display:flex;gap:12px;flex-wrap:wrap;color:#718096;font-size:12px;text-transform:capitalize}
.action,button{display:inline-block;border:0;border-radius:8px;background:#edf0ff;padding:11px 15px}
button{color:#4355d7}.error{color:#b42318}
@media(max-width:650px){header,.school{align-items:flex-start;flex-direction:column}}
</style>