const content = document.querySelector("#page-content");
const notice = document.querySelector("#notice");
const nav = document.querySelector(".navigation");
const userTokenKey = "goodwork.userToken";
const adminTokenKey = "goodwork.adminToken";

let currentPage = "jobs";
let currentSearch = "";

function escapeHtml(value = "") {
  return String(value).replace(/[&<>"']/g, (character) => ({
    "&": "&amp;",
    "<": "&lt;",
    ">": "&gt;",
    '"': "&quot;",
    "'": "&#39;",
  })[character]);
}

function safeHttpUrl(value) {
  try {
    const url = new URL(value);
    return ["http:", "https:"].includes(url.protocol) ? url.href : null;
  } catch {
    return null;
  }
}

function showNotice(message, isError = false) {
  notice.textContent = message;
  notice.classList.toggle("error", isError);
  notice.classList.remove("hidden");
}

function clearNotice() {
  notice.textContent = "";
  notice.classList.add("hidden");
  notice.classList.remove("error");
}

function updateNavigation() {
  const signedIn = Boolean(
    sessionStorage.getItem(userTokenKey) || sessionStorage.getItem(adminTokenKey),
  );
  nav.querySelector('[data-page="login"]').classList.toggle("hidden", signedIn);
  nav.querySelector('[data-page="register"]').classList.toggle("hidden", signedIn);
  nav.querySelector('[data-action="logout"]').classList.toggle("hidden", !signedIn);
}

async function api(path, options = {}, admin = false) {
  const headers = new Headers(options.headers || {});
  const token = sessionStorage.getItem(admin ? adminTokenKey : userTokenKey);
  if (token) headers.set("Authorization", `Bearer ${token}`);
  if (options.body && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }

  const response = await fetch(path, { ...options, headers });
  const body = await response.json().catch(() => ({}));
  if (!response.ok) {
    throw new Error(body.detail || `Request failed (${response.status})`);
  }
  return body;
}

function jobCard(job, showStatus = false) {
  const status = showStatus
    ? `<span class="tag status ${escapeHtml(job.status)}">${escapeHtml(job.status)}</span>`
    : "";
  const employerCue = job.employer_verification_status === "verified"
    ? '<span class="tag risk-safe">Employer verified</span>'
    : job.employer_verification_status === "rejected"
      ? '<span class="tag risk-high">Employer verification rejected</span>'
      : '<span class="tag risk-check">Employer not independently verified</span>';
  const location = job.location ? `<span>${escapeHtml(job.location)}</span>` : "";
  const salary = job.salary ? `<span>${escapeHtml(job.salary)}</span>` : "";
  const risk = Number.isFinite(job.fraud_probability)
    ? `${Math.round(job.fraud_probability * 100)}% model risk`
    : "";

  return `
    <article class="card job-card">
      <div class="job-card-top">
        <div>
          <h3>${escapeHtml(job.title)}</h3>
          <p class="company">${escapeHtml(job.company)}</p>
        </div>
        ${status}
      </div>
      <div class="job-meta">${location}${salary ? `<span>${salary}</span>` : ""}</div>
      <div class="trust-cues">${showStatus ? "" : '<span class="tag status approved">Posting reviewed</span>'}${employerCue}</div>
      <p class="job-description">${escapeHtml(job.description)}</p>
      <div class="card-actions">
        <button class="button small" type="button" data-job-id="${job.id}">View details</button>
        ${risk ? `<span class="tag ${job.is_genuine ? "risk-safe" : "risk-high"}">${risk}</span>` : ""}
      </div>
    </article>`;
}

function pageHeading(eyebrow, title, lead) {
  return `
    <section class="hero">
      <div>
        <p class="eyebrow">${eyebrow}</p>
        <h1>${title}</h1>
        <p class="lead">${lead}</p>
      </div>
      <aside class="hero-note">
        <strong>Trust, built in.</strong>
        <p>New job posts are screened and reviewed before they appear publicly.</p>
      </aside>
    </section>`;
}

async function renderJobs() {
  content.innerHTML = `
    ${pageHeading("A better way to work", "Find work worth your time.", "Explore employer-submitted opportunities reviewed by our team before publication.")}
    <div class="section-heading">
      <div><h2>Reviewed opportunities</h2><p>Only admin-approved postings are shown. Employer verification is labeled separately.</p></div>
    </div>
    <form class="toolbar" data-form="search">
      <input name="search" type="search" maxlength="100" placeholder="Search title, company, location..." value="${escapeHtml(currentSearch)}" aria-label="Search jobs">
      <button class="button primary" type="submit">Search jobs</button>
    </form>
    <div id="jobs-list" class="job-grid"><p class="empty">Loading verified opportunities...</p></div>`;

  try {
    const query = new URLSearchParams({ limit: "50" });
    if (currentSearch) query.set("search", currentSearch);
    const jobs = await api(`/jobs?${query}`);
    const list = document.querySelector("#jobs-list");
    list.innerHTML = jobs.length
      ? jobs.map((job) => jobCard(job)).join("")
      : '<p class="card empty">No approved jobs match this search yet.</p>';
  } catch (error) {
    document.querySelector("#jobs-list").innerHTML =
      `<p class="card empty">${escapeHtml(error.message)}</p>`;
  }
}

function renderAbout() {
  content.innerHTML = `
    ${pageHeading("About GoodWork", "A clearer path from job post to review.", "GoodWork is a local demo for employer-submitted job listings and human review.")}
    <div class="about-grid">
      <section class="card about-card">
        <p class="eyebrow">What we do</p>
        <h2>Employer-submitted listings</h2>
        <p>Employers provide their company website, application link, and job details. GoodWork does not import jobs from external boards.</p>
      </section>
      <section class="card about-card">
        <p class="eyebrow">Model screening</p>
        <h2>A risk estimate, not proof</h2>
        <p>The classifier estimates fraud risk from the submitted job text. Its score is advisory: it does not prove a listing is fraudulent or legitimate, and it never decides whether a job is published.</p>
      </section>
      <section class="card about-card">
        <p class="eyebrow">Two separate checks</p>
        <h2>Employer verification and job approval</h2>
        <p>An admin can manually record whether an employer's public website was checked. Separately, an admin reviews each job post before approving it for public listings. Employer verification alone does not publish a job.</p>
      </section>
      <section class="card about-card">
        <p class="eyebrow">What to expect</p>
        <h2>Reviewed does not mean risk-free</h2>
        <p>Only approved listings from employers not marked as rejected appear publicly. Reviews and verification cannot guarantee that every listing is legitimate; always check the employer and application link before sharing personal information.</p>
      </section>
    </div>`;
}

function renderAuthForm(kind) {
  const isAdmin = kind === "admin";
  const isRegister = kind === "register";
  const title = isAdmin ? "Admin sign in" : isRegister ? "Create your account" : "Welcome back";
  const lead = isAdmin
    ? "Use the admin account provisioned by your site operator."
    : isRegister
      ? "Create an account to submit opportunities and follow their review status."
      : "Sign in to submit a job or check your submissions.";

  content.innerHTML = `
    ${pageHeading("GoodWork account", title, lead)}
    <form class="card form-card" data-form="${kind}">
      <h2>${isAdmin ? "Review access" : isRegister ? "Your details" : "Sign in"}</h2>
      <p class="form-intro">${isAdmin ? "Admin access is created locally by an operator; it cannot be self-registered." : "Your credentials are protected and are never shown in job listings."}</p>
      <div class="form-grid">
        ${isRegister ? '<div class="field full"><label for="name">Name</label><input id="name" name="name" required minlength="2" maxlength="100" autocomplete="name"></div>' : ""}
        <div class="field full">
          <label for="${isAdmin ? "username" : "email"}">${isAdmin ? "Username" : "Email"}</label>
          <input id="${isAdmin ? "username" : "email"}" name="${isAdmin ? "username" : "email"}" required ${isAdmin ? 'maxlength="100" autocomplete="username"' : 'type="email" maxlength="150" autocomplete="email"'}>
        </div>
        <div class="field full">
          <label for="password">Password</label>
          <input id="password" name="password" type="password" required minlength="${isRegister ? "8" : "1"}" maxlength="72" autocomplete="${isRegister ? "new-password" : "current-password"}">
        </div>
      </div>
      <div class="form-footer"><button class="button primary" type="submit">${isAdmin ? "Sign in to review" : isRegister ? "Create account" : "Sign in"}</button></div>
    </form>`;
}

function renderSubmitForm() {
  if (!sessionStorage.getItem(userTokenKey)) {
    content.innerHTML = `
      ${pageHeading("Share an opportunity", "Post a job for review.", "Sign in as a job poster to submit a listing. Every submission stays private until an admin approves it.")}
      <div class="card form-card"><h2>Sign in required</h2><p class="form-intro">Create an account or sign in before submitting a job.</p>
        <div class="card-actions"><button class="button primary" data-page="login">Sign in</button><button class="button" data-page="register">Create account</button></div>
      </div>`;
    return;
  }

  content.innerHTML = `
    ${pageHeading("Share an opportunity", "Post a job for review.", "Our classifier provides an initial risk score. An admin reviews every listing before public publication.")}
    <form class="card form-card" data-form="job">
      <h2>Job details</h2>
      <p class="form-intro">The risk score is advisory. Your job will remain pending until an admin approves it.</p>
      <div class="form-grid">
        <div class="field"><label for="job-title">Job title</label><input id="job-title" name="title" required minlength="2" maxlength="200"></div>
        <div class="field"><label for="company">Company</label><input id="company" name="company" required minlength="2" maxlength="200"></div>
        <div class="field"><label for="location">Location</label><input id="location" name="location" maxlength="200" placeholder="Remote, city, or region"></div>
        <div class="field"><label for="salary">Salary</label><input id="salary" name="salary" maxlength="100" placeholder="Optional"></div>
        <div class="field full"><label for="company-website">Company website</label><input id="company-website" name="company_website" type="url" required maxlength="500" placeholder="https://company.example"><span class="helper">Provide the official company website. We do not request identity documents.</span></div>
        <div class="field full"><label for="company-profile">Company profile</label><textarea id="company-profile" name="company_profile" maxlength="50000"></textarea></div>
        <div class="field full"><label for="description">Description</label><textarea id="description" name="description" required minlength="10" maxlength="100000"></textarea></div>
        <div class="field full"><label for="requirements">Requirements</label><textarea id="requirements" name="requirements" maxlength="50000"></textarea></div>
        <div class="field full"><label for="apply-link">Official application link</label><input id="apply-link" name="apply_link" type="url" required maxlength="500" placeholder="https://company.example/careers/apply"><span class="helper">Applicants will be directed to this employer-provided link.</span></div>
      </div>
      <div class="form-footer"><button class="button primary" type="submit">Score and submit for review</button></div>
    </form>`;
}

async function renderMyJobs() {
  if (!sessionStorage.getItem(userTokenKey)) {
    content.innerHTML = `
      ${pageHeading("Your activity", "Track your submissions.", "Sign in to see the review status and initial risk score for your job posts.")}
      <div class="card form-card"><button class="button primary" data-page="login">Sign in</button></div>`;
    return;
  }

  content.innerHTML = `
    ${pageHeading("Your activity", "Track your submissions.", "Every new post stays pending until an admin reviews it.")}
    <div id="my-jobs-list" class="job-grid"><p class="empty">Loading your submissions...</p></div>`;
  try {
    const jobs = await api("/user/jobs");
    document.querySelector("#my-jobs-list").innerHTML = jobs.length
      ? jobs.map((job) => jobCard(job, true)).join("")
      : '<p class="card empty">You have not submitted any jobs yet.</p>';
  } catch (error) {
    document.querySelector("#my-jobs-list").innerHTML =
      `<p class="card empty">${escapeHtml(error.message)}</p>`;
  }
}

async function showJobDetails(jobId) {
  content.innerHTML = '<p class="card empty">Loading job details...</p>';
  try {
    const job = await api(`/jobs/${jobId}`);
    const safeApplyLink = job.apply_link ? safeHttpUrl(job.apply_link) : null;
    const applyLink = safeApplyLink
      ? `<a class="button primary" href="${escapeHtml(safeApplyLink)}" target="_blank" rel="noopener noreferrer">Apply on company site</a>`
      : "";
    const safeCompanyWebsite = job.company_website ? safeHttpUrl(job.company_website) : null;
    const employerCue = job.employer_verification_status === "verified"
      ? '<span class="tag risk-safe">Employer verified</span>'
      : job.employer_verification_status === "rejected"
        ? '<span class="tag risk-high">Employer verification rejected</span>'
        : '<span class="tag risk-check">Employer not independently verified</span>';
    content.innerHTML = `
      <button class="button small" data-page="jobs">← Back to jobs</button>
      <article class="card form-card" style="margin-top:1rem">
        <p class="eyebrow">Team-reviewed posting</p><h1 style="font-size:clamp(2rem,5vw,3.2rem)">${escapeHtml(job.title)}</h1>
        <p class="company">${escapeHtml(job.company)}</p>
        <div class="trust-cues"><span class="tag status approved">Posting reviewed</span>${employerCue}</div>
        ${safeCompanyWebsite ? `<p class="helper">Company website: <a href="${escapeHtml(safeCompanyWebsite)}" target="_blank" rel="noopener noreferrer">${escapeHtml(job.company_domain || new URL(safeCompanyWebsite).hostname)}</a></p>` : ""}
        <div class="job-meta">${job.location ? `<span>${escapeHtml(job.location)}</span>` : ""}${job.salary ? `<span>${escapeHtml(job.salary)}</span>` : ""}</div>
        ${job.company_profile ? `<h2>About the company</h2><p class="detail-copy">${escapeHtml(job.company_profile)}</p>` : ""}
        <h2>Role description</h2><p class="detail-copy">${escapeHtml(job.description)}</p>
        ${job.requirements ? `<h2>Requirements</h2><p class="detail-copy">${escapeHtml(job.requirements)}</p>` : ""}
        <div class="form-footer">${applyLink}</div>
      </article>`;
  } catch (error) {
    content.innerHTML = `<p class="card empty">${escapeHtml(error.message)}</p><button class="button" data-page="jobs">Back to jobs</button>`;
  }
}

async function renderAdminJobs(status = "pending") {
  if (!sessionStorage.getItem(adminTokenKey)) {
    renderAuthForm("admin");
    return;
  }

  content.innerHTML = `
    ${pageHeading("Moderation", "Review job submissions.", "Only admins can change a posting's status. Approved jobs become visible to the public.")}
    <div class="section-heading">
      <div><h2>Review queue</h2><p>Choose a status to inspect reviewed listings.</p></div>
      <label class="field">Status
        <select id="admin-status">
          ${["pending", "approved", "rejected"].map((item) => `<option value="${item}" ${item === status ? "selected" : ""}>${item[0].toUpperCase()}${item.slice(1)}</option>`).join("")}
        </select>
      </label>
    </div>
    <div id="admin-jobs-list" class="job-grid"><p class="empty">Loading submissions...</p></div>`;
  try {
    const jobs = await api(`/admin/jobs?status=${encodeURIComponent(status)}`, {}, true);
    document.querySelector("#admin-jobs-list").innerHTML = jobs.length
      ? jobs.map((job) => `
        <article class="card">
          <div class="job-card-top"><div><h3>${escapeHtml(job.title)}</h3><p class="company">${escapeHtml(job.company)}</p></div><span class="tag status ${escapeHtml(job.status)}">${escapeHtml(job.status)}</span></div>
          <div class="job-meta">${job.location ? `<span>${escapeHtml(job.location)}</span>` : ""}${job.salary ? `<span>${escapeHtml(job.salary)}</span>` : ""}</div>
          <div class="trust-cues"><span class="tag">Employer: ${escapeHtml(job.employer_verification_status)}</span>${job.company_domain ? `<span class="tag">${escapeHtml(job.company_domain)}</span>` : ""}</div>
          ${job.company_website ? `<p class="helper">Website: <a href="${escapeHtml(safeHttpUrl(job.company_website) || "#")}" target="_blank" rel="noopener noreferrer">${escapeHtml(job.company_website)}</a></p>` : ""}
          ${job.apply_link ? `<p class="helper">Application link: <a href="${escapeHtml(safeHttpUrl(job.apply_link) || "#")}" target="_blank" rel="noopener noreferrer">${escapeHtml(job.apply_link)}</a></p>` : ""}
          <p class="job-description">${escapeHtml(job.description)}</p>
          <p class="helper">Classifier risk: ${Math.round(job.fraud_probability * 100)}% · ${job.is_genuine ? "lower risk" : "flagged as potentially fraudulent"}</p>
          ${job.review_note ? `<p class="helper">Review note: ${escapeHtml(job.review_note)}</p>` : ""}
          ${job.employer_verification_note ? `<p class="helper">Verification evidence (private): ${escapeHtml(job.employer_verification_note)}</p>` : ""}
          <div class="verification-controls">
            <label class="field">Verification evidence note<textarea class="review-note" maxlength="2000" placeholder="Record the public source checked, e.g. company website linked from an official company profile. Do not enter identity documents." aria-label="Verification evidence for ${escapeHtml(job.title)}" data-verification-note="${job.id}">${escapeHtml(job.employer_verification_note || "")}</textarea></label>
            <div class="card-actions"><button class="button primary small" data-verify-id="${job.id}" data-verification-status="verified">Verify employer</button><button class="button danger small" data-verify-id="${job.id}" data-verification-status="rejected">Reject employer</button>${job.employer_verification_status !== "pending" ? `<button class="button small" data-verify-id="${job.id}" data-verification-status="pending">Clear verification</button>` : ""}</div>
          </div>
          ${job.status === "pending" ? `<textarea class="review-note" maxlength="1000" placeholder="Optional job review note for the submitter" aria-label="Job review note for ${escapeHtml(job.title)}" data-review-note="${job.id}"></textarea>
            <div class="card-actions"><button class="button primary small" data-review-id="${job.id}" data-decision="approved" ${job.employer_verification_status === "rejected" ? "disabled" : ""}>Approve posting</button><button class="button danger small" data-review-id="${job.id}" data-decision="rejected">Reject posting</button></div>` : ""}
        </article>`).join("")
      : '<p class="card empty">There are no submissions in this queue.</p>';
  } catch (error) {
    document.querySelector("#admin-jobs-list").innerHTML =
      `<p class="card empty">${escapeHtml(error.message)}</p>`;
  }
}

async function renderPage(page = currentPage) {
  currentPage = page;
  clearNotice();
  nav.querySelectorAll("[data-page]").forEach((button) => {
    button.classList.toggle("active", button.dataset.page === page);
  });
  updateNavigation();

  if (page === "jobs") return renderJobs();
  if (page === "about") return renderAbout();
  if (page === "register" || page === "login" || page === "admin-login") {
    return renderAuthForm(page === "admin-login" ? "admin" : page);
  }
  if (page === "submit") return renderSubmitForm();
  if (page === "my-jobs") return renderMyJobs();
  if (page === "admin") return renderAdminJobs();
}

nav.addEventListener("click", async (event) => {
  const pageButton = event.target.closest("[data-page]");
  if (pageButton) {
    event.preventDefault();
    await renderPage(pageButton.dataset.page);
    return;
  }
  if (event.target.closest('[data-action="logout"]')) {
    sessionStorage.removeItem(userTokenKey);
    sessionStorage.removeItem(adminTokenKey);
    updateNavigation();
    showNotice("You have been signed out.");
    await renderPage("jobs");
  }
});

content.addEventListener("click", async (event) => {
  const pageButton = event.target.closest("[data-page]");
  if (pageButton) {
    await renderPage(pageButton.dataset.page);
    return;
  }
  const jobButton = event.target.closest("[data-job-id]");
  if (jobButton) {
    await showJobDetails(jobButton.dataset.jobId);
    return;
  }
  const reviewButton = event.target.closest("[data-review-id]");
  if (reviewButton) {
    reviewButton.disabled = true;
    try {
      const note = document.querySelector(`[data-review-note="${reviewButton.dataset.reviewId}"]`)?.value || null;
      await api(
        `/admin/jobs/${reviewButton.dataset.reviewId}/review`,
        {
          method: "POST",
          body: JSON.stringify({ status: reviewButton.dataset.decision, review_note: note }),
        },
        true,
      );
      showNotice(`Job ${reviewButton.dataset.decision}.`);
      await renderAdminJobs(document.querySelector("#admin-status")?.value || "pending");
    } catch (error) {
      reviewButton.disabled = false;
      showNotice(error.message, true);
    }
  }
  const verificationButton = event.target.closest("[data-verify-id]");
  if (verificationButton) {
    verificationButton.disabled = true;
    try {
      const evidence = document.querySelector(`[data-verification-note="${verificationButton.dataset.verifyId}"]`)?.value || null;
      await api(
        `/admin/jobs/${verificationButton.dataset.verifyId}/employer-verification`,
        {
          method: "POST",
          body: JSON.stringify({
            status: verificationButton.dataset.verificationStatus,
            evidence_note: evidence,
          }),
        },
        true,
      );
      showNotice(`Employer marked ${verificationButton.dataset.verificationStatus}.`);
      await renderAdminJobs(document.querySelector("#admin-status")?.value || "pending");
    } catch (error) {
      verificationButton.disabled = false;
      showNotice(error.message, true);
    }
  }
});

content.addEventListener("change", async (event) => {
  if (event.target.id === "admin-status") await renderAdminJobs(event.target.value);
});

content.addEventListener("submit", async (event) => {
  event.preventDefault();
  const form = event.target;
  const values = Object.fromEntries(new FormData(form).entries());

  try {
    if (form.dataset.form === "search") {
      currentSearch = String(values.search || "").trim();
      await renderJobs();
      return;
    }
    if (form.dataset.form === "register") {
      await api("/user/register", { method: "POST", body: JSON.stringify(values) });
      await renderPage("login");
      showNotice("Account created. Sign in to submit a job.");
      return;
    }
    if (form.dataset.form === "login") {
      const result = await api("/user/login", { method: "POST", body: JSON.stringify(values) });
      sessionStorage.setItem(userTokenKey, result.access_token);
      updateNavigation();
      await renderPage("jobs");
      showNotice(`Welcome back, ${result.name}.`);
      return;
    }
    if (form.dataset.form === "admin") {
      const result = await api("/admin/login", { method: "POST", body: JSON.stringify(values) });
      sessionStorage.setItem(adminTokenKey, result.access_token);
      updateNavigation();
      await renderAdminJobs();
      showNotice("Admin sign-in successful.");
      return;
    }
    if (form.dataset.form === "job") {
      values.apply_link = String(values.apply_link || "").trim() || null;
      const job = await api("/jobs", { method: "POST", body: JSON.stringify(values) });
      const risk = Math.round(job.fraud_probability * 100);
      content.innerHTML = `
        ${pageHeading("Submission received", "Your job is in review.", "It is not public yet. An admin will review the posting before it appears in search.")}
        <section class="card form-card">
          <p class="eyebrow">Initial screening</p><h2>${escapeHtml(job.title)}</h2>
          <div class="risk-panel"><div><p class="helper">Classifier fraud-risk estimate</p><strong>${risk}%</strong></div><span class="tag ${job.is_genuine ? "risk-safe" : "risk-high"}">${job.is_genuine ? "Lower model risk" : "Flagged for careful review"}</span></div>
          <p class="helper">This score is advisory. All submissions remain pending until reviewed by an admin.</p>
          <div class="card-actions"><button class="button primary" data-page="my-jobs">Track my submission</button><button class="button" data-page="jobs">Browse verified jobs</button></div>
        </section>`;
      showNotice("Job submitted for admin review.");
    }
  } catch (error) {
    showNotice(error.message, true);
  }
});

renderPage("jobs");
