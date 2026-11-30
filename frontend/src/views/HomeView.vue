<script setup>
import { RouterLink } from 'vue-router'
</script>

<template>
  <main class="home-page">
    <section class="hero">
      <div class="hero-inner">
        <div class="hero-copy">
          <span class="eyebrow"><span class="eyebrow-dot"></span> LEARN. GROW. ACHIEVE.</span>
          <h1>Make learning<br /><span>your next superpower.</span></h1>
          <p class="hero-description">
            Build practical skills, explore new ideas, and move closer to your goals
            with learning experiences designed around you.
          </p>
          <div class="hero-actions">
            <RouterLink to="/courses" class="primary-button">Explore courses <span>→</span></RouterLink>
            <RouterLink to="/register" class="secondary-button">Create an account</RouterLink>
          </div>
          <div class="hero-trust">
            <span><b>✓</b> Learn at your own pace</span>
            <span><b>✓</b> Build real-world skills</span>
          </div>
        </div>

        <div class="hero-art" aria-label="Learning illustration">
          <div class="art-orbit orbit-one"></div>
          <div class="art-orbit orbit-two"></div>
          <div class="learning-panel">
            <div class="panel-top"><span class="panel-mark">L</span><span>YOUR LEARNING SPACE</span><span class="panel-status">●</span></div>
            <div class="graduate-icon">🎓</div>
            <h2>Your next chapter<br />starts here.</h2>
            <p>Every skill learned is a new opportunity.</p>
            <div class="progress-label"><span>Learning journey</span><strong>Keep going</strong></div>
            <div class="progress-track"><span></span></div>
            <div class="panel-bottom"><span>📘 Knowledge</span><span>🚀 Progress</span></div>
          </div>
          <div class="floating-chip chip-code"><span>💻</span><div><strong>Programming</strong><small>Turn ideas into reality</small></div></div>
          <div class="floating-chip chip-ai"><span>🤖</span><div><strong>Artificial intelligence</strong><small>Explore what's possible</small></div></div>
          <div class="sparkle sparkle-one">✦</div><div class="sparkle sparkle-two">✧</div>
        </div>
      </div>
    </section>

    <section class="features-section">
      <div class="section-heading">
        <span class="eyebrow">THE LEARNSPACE EXPERIENCE</span>
        <h2>A smarter way to move forward</h2>
        <p>Everything you need to turn curiosity into meaningful progress.</p>
      </div>
      <div class="feature-grid">
        <article class="feature-card">
          <div class="feature-icon icon-purple">📚</div>
          <span class="feature-number">01</span>
          <h3>Discover knowledge</h3>
          <p>Explore courses and learning materials across technology and other in-demand fields.</p>
        </article>
        <article class="feature-card">
          <div class="feature-icon icon-blue">⚡</div>
          <span class="feature-number">02</span>
          <h3>Learn by doing</h3>
          <p>Strengthen your understanding with structured lessons, assignments, and quizzes.</p>
        </article>
        <article class="feature-card">
          <div class="feature-icon icon-green">🎯</div>
          <span class="feature-number">03</span>
          <h3>Track your growth</h3>
          <p>Follow your progress, review your grades, and celebrate your achievements.</p>
        </article>
      </div>
      <div class="bottom-cta">
        <div><span class="cta-kicker">YOUR FUTURE IS A WORK IN PROGRESS</span><h2>Take the first step today.</h2><p>Find a course that matches your ambition.</p></div>
        <RouterLink to="/courses" class="primary-button">Browse all courses <span>→</span></RouterLink>
      </div>
    </section>
  </main>
</template>

<style scoped>
.home-page{--ink:#17233d;--muted:#68758d;--primary:#5365e8;--line:#e7ebf5;width:100%;overflow:hidden;color:var(--ink);background:#fff}
.hero{position:relative;background:linear-gradient(115deg,#f5f7ff 0%,#f8f9ff 54%,#f0f3ff 100%);border-bottom:1px solid #edf0fa}
.hero-inner{width:min(1240px,88%);min-height:570px;margin:auto;display:grid;grid-template-columns:1.02fr .98fr;align-items:center;gap:44px;padding:70px 0 76px}
.hero-copy{max-width:590px;position:relative;z-index:2}
.eyebrow{display:inline-flex;align-items:center;gap:9px;color:#5365e8;font-size:11px;font-weight:800;letter-spacing:1.6px}
.eyebrow-dot{width:7px;height:7px;border-radius:50%;background:#5365e8;box-shadow:0 0 0 4px #5365e81a}
.hero h1{margin:23px 0 18px;font-size:clamp(43px,5.2vw,66px);font-weight:780;line-height:1.09;letter-spacing:-2.8px;color:#192642}
.hero h1 span{color:var(--primary)}
.hero-description{max-width:510px;margin:0;color:var(--muted);font-size:16px;line-height:1.85}
.hero-actions{display:flex;align-items:center;gap:13px;flex-wrap:wrap;margin-top:30px}
.primary-button,.secondary-button{min-height:48px;padding:0 21px;border-radius:10px;display:inline-flex;align-items:center;justify-content:center;gap:13px;font-size:13px;font-weight:750;transition:transform .2s,box-shadow .2s,background .2s}
.primary-button{color:#fff;background:var(--primary);box-shadow:0 8px 18px #5365e82b}
.primary-button:hover{background:#4355d4;transform:translateY(-2px);box-shadow:0 12px 24px #5365e83b}
.primary-button span{font-size:18px;line-height:1}
.secondary-button{color:#3548c7;background:#fff;border:1px solid #dfe4f4}
.secondary-button:hover{transform:translateY(-2px);border-color:#bfc8f5}
.hero-trust{display:flex;flex-wrap:wrap;gap:22px;margin-top:25px;color:#738098;font-size:12px}
.hero-trust b{color:#19a66a;margin-right:5px}
.hero-art{position:relative;min-height:400px;display:grid;place-items:center}
.learning-panel{position:relative;z-index:1;width:min(350px,75%);padding:24px 27px 22px;border:1px solid #e5e9f7;border-radius:25px;background:#fff;box-shadow:0 28px 75px #34436b16;text-align:center}
.panel-top{display:flex;align-items:center;gap:9px;color:#8792a8;font-size:9px;font-weight:800;letter-spacing:1.2px}
.panel-mark{display:grid;place-items:center;width:25px;height:25px;border-radius:8px;background:#5365e8;color:#fff;font-size:13px}
.panel-status{margin-left:auto;color:#22b77a;font-size:12px}
.graduate-icon{display:grid;place-items:center;width:90px;height:90px;margin:25px auto 16px;border-radius:25px;background:linear-gradient(145deg,#eff1ff,#e7eaff);font-size:48px}
.learning-panel h2{margin:0;color:#1c2945;font-size:24px;line-height:1.3;letter-spacing:-.7px}
.learning-panel>p{margin:10px 0 24px;color:#7b879d;font-size:12px}
.progress-label{display:flex;justify-content:space-between;color:#69758e;font-size:10px}
.progress-label strong{color:#5365e8}
.progress-track{height:7px;margin-top:9px;border-radius:20px;background:#edf0fa;overflow:hidden}
.progress-track span{display:block;width:68%;height:100%;border-radius:20px;background:linear-gradient(90deg,#5365e8,#8b96ff)}
.panel-bottom{display:flex;justify-content:space-between;margin-top:22px;padding-top:16px;border-top:1px solid #eff1f7;color:#69758e;font-size:10px;font-weight:650}
.art-orbit{position:absolute;border:1px solid #dfe4ff;border-radius:50%;transform:rotate(-22deg)}
.orbit-one{width:440px;height:290px}.orbit-two{width:365px;height:390px;transform:rotate(35deg)}
.floating-chip{position:absolute;z-index:2;display:flex;align-items:center;gap:11px;padding:13px 16px;border:1px solid #e7eaf4;border-radius:13px;background:#fff;box-shadow:0 12px 32px #34436b12}
.floating-chip>span{font-size:24px}.floating-chip strong,.floating-chip small{display:block;text-align:left}.floating-chip strong{font-size:11px;color:#26334f}.floating-chip small{margin-top:4px;font-size:9px;color:#8590a5}
.chip-code{top:44px;left:-5px}.chip-ai{right:-4px;bottom:43px}
.sparkle{position:absolute;color:#8895ff;font-size:27px}.sparkle-one{top:56px;right:70px}.sparkle-two{bottom:62px;left:30px;font-size:20px}
.features-section{width:min(1240px,88%);margin:0 auto;padding:76px 0 82px}
.section-heading{text-align:center;margin:0 auto 37px}
.section-heading h2{margin:13px 0 10px;color:#1c2945;font-size:clamp(27px,3vw,37px);letter-spacing:-1.1px}
.section-heading p{margin:0;color:#7a869b;font-size:14px}
.feature-grid{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:20px}
.feature-card{position:relative;min-height:220px;padding:26px 25px;border:1px solid var(--line);border-radius:17px;background:#fff;transition:transform .2s,border-color .2s,box-shadow .2s}
.feature-card:hover{transform:translateY(-4px);border-color:#d4daf8;box-shadow:0 18px 38px #34436b0c}
.feature-icon{display:grid;place-items:center;width:47px;height:47px;border-radius:13px;font-size:23px}
.icon-purple{background:#f0efff}.icon-blue{background:#edf5ff}.icon-green{background:#eaf9f2}
.feature-number{position:absolute;top:30px;right:25px;color:#c2c9d8;font-size:11px;font-weight:800;letter-spacing:1px}
.feature-card h3{margin:19px 0 9px;color:#24314d;font-size:17px;letter-spacing:-.3px}
.feature-card p{margin:0;color:#78849a;font-size:13px;line-height:1.75}
.bottom-cta{display:flex;align-items:center;justify-content:space-between;gap:25px;margin-top:42px;padding:30px 34px;border:1px solid #e6eaff;border-radius:18px;background:linear-gradient(110deg,#f5f6ff,#f8f9ff)}
.cta-kicker{color:#5365e8;font-size:9px;font-weight:800;letter-spacing:1.3px}
.bottom-cta h2{margin:8px 0 5px;color:#1e2b47;font-size:22px;letter-spacing:-.5px}
.bottom-cta p{margin:0;color:#7b879b;font-size:12px}
@media(max-width:900px){.hero-inner{width:90%;grid-template-columns:1fr 1fr;gap:18px}.hero h1{font-size:clamp(39px,5.5vw,54px)}.hero-art{transform:scale(.9)}.features-section{width:90%}}
@media(max-width:680px){.hero-inner{grid-template-columns:1fr;gap:10px;padding:54px 0 38px}.hero-copy{max-width:100%}.hero h1{font-size:clamp(40px,10vw,54px);letter-spacing:-1.8px}.hero-description{font-size:14px}.hero-art{min-height:350px;transform:none}.learning-panel{width:min(330px,78%)}.orbit-one{width:340px;height:250px}.orbit-two{width:290px;height:330px}.chip-code{left:0;top:25px}.chip-ai{right:0;bottom:20px}.features-section{padding:55px 0}.feature-grid{grid-template-columns:1fr;gap:13px}.feature-card{min-height:0;padding:23px}.bottom-cta{align-items:flex-start;flex-direction:column;padding:25px}.hero-trust{gap:12px}}
@media(max-width:390px){.hero-inner,.features-section{width:calc(100% - 36px)}.hero-actions{align-items:stretch;flex-direction:column}.hero-actions a{width:100%}.hero-art{min-height:315px}.floating-chip{padding:10px}.floating-chip strong{font-size:10px}.floating-chip small{font-size:8px}}
</style>
